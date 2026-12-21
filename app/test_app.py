import hashlib
import unittest

from app import MAX_TEXT_LENGTH, SECURITY_HEADERS, app


class AppTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_index(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["service"], "devsecops-pipeline")

    def test_healthz(self):
        self.assertEqual(self.client.get("/healthz").get_json(), {"status": "ok"})

    def test_hash(self):
        resp = self.client.get("/api/hash?text=hello")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["digest"], hashlib.sha256(b"hello").hexdigest())

    def test_hash_requires_text(self):
        self.assertEqual(self.client.get("/api/hash").status_code, 400)

    def test_hash_rejects_long_input(self):
        resp = self.client.get("/api/hash", query_string={"text": "a" * (MAX_TEXT_LENGTH + 1)})
        self.assertEqual(resp.status_code, 413)

    def test_unknown_route_is_json_404(self):
        resp = self.client.get("/nope")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json(), {"error": "not found"})

    def test_security_headers_on_every_response(self):
        for path in ("/", "/healthz", "/api/hash", "/nope"):
            resp = self.client.get(path)
            for header, value in SECURITY_HEADERS.items():
                self.assertEqual(resp.headers.get(header), value, f"{header} on {path}")


if __name__ == "__main__":
    unittest.main()
