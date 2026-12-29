"""The real SDK talking to a local stand-in for the API: checks the request and the parsing."""
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from jobassist import score

try:
    import anthropic  # noqa: F401
except ImportError:
    anthropic = None

JOB = {"title": "Intern", "company": "x", "location": "Remote", "description": "Python"}


@unittest.skipIf(anthropic is None, "anthropic not installed")
class ScoringTest(unittest.TestCase):
    def call(self, stop_reason, text):
        seen = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.update(json.loads(self.rfile.read(int(self.headers["content-length"]))))
                body = json.dumps({"id": "msg_1", "type": "message", "role": "assistant", "model": "m",
                                   "content": [{"type": "text", "text": text}] if text else [],
                                   "stop_reason": stop_reason,
                                   "usage": {"input_tokens": 1, "output_tokens": 1}}).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        env = {"ANTHROPIC_API_KEY": "test-not-a-key",
               "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}"}
        with mock.patch.dict(os.environ, env):
            return score.claude_score(JOB, "Python projects", "claude-opus-5-6"), seen

    def test_request_and_parsing(self):
        answer = json.dumps({"score": 130, "verdict": "good", "gaps": ["Docker", "AWS"], "cover_note": "Hi"})
        fit, sent = self.call("end_turn", answer)
        self.assertEqual(fit, {"score": 100, "verdict": "good", "gaps": "Docker, AWS", "cover_note": "Hi"})
        self.assertEqual(sent["model"], "claude-opus-5-6")
        self.assertEqual(sent["output_config"]["format"]["type"], "json_schema")

    def test_refusal_is_unscorable(self):
        with self.assertRaises(score.Unscorable):
            self.call("refusal", "")


if __name__ == "__main__":
    unittest.main()
