import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
import queries


class AppTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample.db"
        db = sqlite3.connect(self.path)
        db.executescript("""
            CREATE TABLE product(product_name TEXT, product_price INTEGER);
            INSERT INTO product VALUES ('Keyboard', 43);
            CREATE TABLE mock_data(email TEXT, country TEXT);
        """)
        db.close()
        self.enterContext(patch.object(main, "DB", self.path))
        self.enterContext(patch.object(main, "SECURE", True))
        self.enterContext(patch.dict(main.os.environ, {"GEMINI_API_KEY": "test"}))
        main.limits.clear()
        self.client = self.enterContext(TestClient(main.app, base_url="https://testserver"))
        self.client.headers["X-Text2SQL"] = "1"
        self.credentials = dict(email="demo@example.org", password="test-only-long-password")

    def test_session(self):
        c = self.client
        self.assertEqual(c.post("/api/query", json={"question": "products"}).status_code, 401)
        signup = c.post("/api/signup", json=dict(name="Demo", **self.credentials))
        self.assertEqual(signup.status_code, 201)
        self.assertIn("HttpOnly", signup.headers["set-cookie"])
        self.assertIn("Secure", signup.headers["set-cookie"])
        cookie = c.cookies.get(main.COOKIE)
        self.assertEqual(c.get("/api/session").json()["user"]["name"], "Demo")
        with patch.object(queries, "generate", return_value="SELECT product_name FROM product"):
            result = c.post("/api/query", json={"question": "List products"})
            self.assertEqual(result.json()["results"], [{"product_name": "Keyboard"}])
        c.post("/api/logout", json={})
        self.assertIsNone(c.get("/api/session", headers={"Cookie": f"{main.COOKIE}={cookie}"}).json()["user"])
        self.assertEqual(c.post("/api/login", json=self.credentials).status_code, 200)
        self.assertEqual(c.post("/api/signup", json=dict(name="Demo", **self.credentials)).status_code, 409)

    @patch.object(main, "GOOGLE_CLIENT_ID", "")
    def test_google_disabled(self):
        self.assertIsNone(self.client.get("/api/session").json()["googleClientId"])
        self.assertEqual(self.client.post("/api/google/challenge", json={}).status_code, 503)

    @patch.object(main, "GOOGLE_CLIENT_ID", "test.apps.googleusercontent.com")
    @patch.object(main.id_token, "verify_oauth2_token")
    def test_google_session(self, verify):
        c = self.client
        token = {"credential": "test-id-token"}
        self.assertEqual(c.post("/api/google", json=token).status_code, 401)
        claims = dict(sub="stable-id", name="Demo", email="demo@example.org", email_verified=True)
        for attempt in range(2):
            nonce = c.post("/api/google/challenge", json={}).json()["nonce"]
            verify.return_value = dict(claims, nonce=nonce)
            response = c.post("/api/google", json=token)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(verify.call_args.args[2], main.GOOGLE_CLIENT_ID)
            self.assertEqual(c.get("/api/session").json()["user"]["id"], 1)
            self.assertEqual(c.post("/api/google", json=token).status_code, 401)
            c.post("/api/logout", json={})
        self.assertEqual(c.post("/api/login", json=self.credentials).status_code, 401)

    @patch.object(main, "GOOGLE_CLIENT_ID", "test.apps.googleusercontent.com")
    @patch.object(main.id_token, "verify_oauth2_token")
    def test_google_rejections(self, verify):
        c = self.client
        c.post("/api/signup", json=dict(name="Demo", **self.credentials))
        c.post("/api/logout", json={})
        nonce = c.post("/api/google/challenge", json={}).json()["nonce"]
        claims = dict(sub="different-id", email="demo@example.org", email_verified=True, nonce=nonce)
        verify.side_effect = ValueError("invalid token")
        self.assertEqual(c.post("/api/google", json={"credential": "bad"}).status_code, 401)
        verify.side_effect = None
        for changes, status in [({"nonce": "wrong"}, 401), ({"email_verified": False}, 401), ({}, 409)]:
            verify.return_value = {**claims, **changes}
            self.assertEqual(c.post("/api/google", json={"credential": "test"}).status_code, status)
            self.assertIsNone(c.get("/api/session").json()["user"])

    def test_permissions(self):
        for sql in ["SELECT * FROM users", "SELECT count(*) FROM sessions",
                    "SELECT email FROM mock_data", "DELETE FROM product",
                    "SELECT * FROM sqlite_master", "SELECT 1; SELECT 2"]:
            with self.subTest(sql=sql), self.assertRaises((ValueError, sqlite3.Error)):
                queries.execute(self.path, sql)
        self.assertEqual(queries.execute(self.path, "SELECT count(*) AS n FROM product")["results"], [{"n": 1}])

    def test_validation(self):
        c = self.client
        self.assertEqual(c.post("/api/signup", json=dict(name="Demo", email="invalid", password="short")).status_code, 422)
        del c.headers["X-Text2SQL"]
        self.assertEqual(c.post("/api/login", json=self.credentials).status_code, 403)

    def test_limits(self):
        with sqlite3.connect(self.path) as db:
            db.executemany("INSERT INTO product VALUES (?, ?)", [("test", 1)] * 105)
        db.close()
        result = queries.execute(self.path, "SELECT * FROM product")
        self.assertTrue(result["truncated"])
        self.assertEqual(result["row_count"], 100)
