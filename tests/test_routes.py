import os
import unittest

from fastapi.testclient import TestClient


class RoutesTests(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("APP_ENV", "development")
        os.environ.setdefault("NOVITA_API_KEY", "")
        from app.main import app
        self.client = TestClient(app)

    def test_health(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("ok", data)
        self.assertIn("jobs_dir", data)


if __name__ == '__main__':
    unittest.main()
