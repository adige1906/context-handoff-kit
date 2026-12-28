"""Synthetic fixtures only. Construct recognisable prefixes at runtime."""

import unittest

from handoff_kit.privacy import scan


class PrivacyTests(unittest.TestCase):
    def test_secret_markers(self):
        fake = "X" * 24
        for prefix in (
            "sk-", "sk-proj-", "ghp_", "github_pat_", "glpat-", "AKIA", "ASIA",
            "AIza", "sk_live_", "rk_test_", "xoxb-", "npm_", "hf_",
        ):
            with self.subTest(prefix=prefix):
                self.assertIn("API token", scan("value " + prefix + fake))
        self.assertIn("API token", scan("eyJ" + fake + "." + fake + "." + fake))
        self.assertIn("authorization", scan("Bearer " + fake))
        self.assertIn("authorization", scan("Bearer token-example"))
        for key in ("", "OPENSSH ", "RSA ", "ENCRYPTED "):
            with self.subTest(key=key):
                self.assertIn("private key", scan("-----BEGIN " + key + "PRIVATE KEY-----"))

    def test_assignment_syntaxes(self):
        for pattern in (
            "api_key = {}", '  "client_secret": "{}"', "'password': '{}'",
            "DB_PASSWD={}", "dbPassword={}", "SECRET_KEY={}", "apiToken={}",
            'secret=" {}"', "access_key_id={}",
            "AccountKey={};", "Server=demo;Pwd={}", "$env:API_KEY = '{}'",
            "Authorization: Basic {}", "Authorization: Bearer {}",
            "tool --token {}", "--api-key={}", "?access_token={}&demo=1",
            "api_\u200bkey={}", "ＰＡＳＳＷＯＲＤ={}",
        ):
            with self.subTest(pattern=pattern):
                self.assertIn("credential assignment", scan(pattern.format("demo")))
        self.assertIn("URL credentials", scan("postgresql://user:" + "demo@local/db"))

    def test_signed_url_parameters(self):
        base = "https://files.example.invalid/object"
        for query in (
            "?X-Amz-Signature=" + "a" * 64,
            "?download=1&x-goog-signature=" + "b" * 64,
            "?sv=demo&sig=" + "X" * 12 + "%2B%2F%3D",
            "?Signature=" + "Y" * 24 + "~_-=#fragment",
        ):
            with self.subTest(parameter=query.rsplit("&", 1)[-1].partition("=")[0]):
                self.assertEqual(scan(base + query), ["URL credentials"])
        for query in ("?sig=", "?sig=short", "?signature=required", "?designature=" + "a" * 64):
            self.assertEqual(scan(base + query), [])
        self.assertEqual(scan("signature=" + "a" * 64), [])

    def test_personal_information(self):
        for sample, expected in (
            ("dev+test@example.invalid", "email"),
            ("+1 (202) 555-0100", "phone"),
            ("+90 (000) 000 00 00", "phone"),
            ("000-00-0000", "personal identifier"),
            ("0000 0000 0000 0000", "payment card"),
            ("0" * 16, "payment card"),
            (r"C:\Users\demo\code", "user path"),
            (r"C:\\Users\\demo\\code", "user path"),
            ("/home/demo/code", "user path"),
            ("/Users/demo/code", "user path"),
        ):
            with self.subTest(category=expected):
                self.assertIn(expected, scan(sample))

    def test_only_sorted_categories_are_returned(self):
        text = "dev@example.invalid /home/demo/repo dev@example.invalid"
        self.assertEqual(scan(text), ["email", "user path"])

    def test_ordinary_project_text(self):
        for text in (
            "2026-01-10 12:32:35 UTC, 14 passed. 2026-01-11T12:00:00Z",
            "Use basic authentication. Never log bearer tokens, password or API keys.",
            "python -m unittest discover -s tests",
            "docs/home/page.md task-orchestration/task-processing.md",
            "hash " + "a" * 20 + "1234567890123456" + "b" * 28,
            "https://example.invalid/project/1 @scope/module",
            "70,85,95 | 20000 / 24000 | v0.1.0 | 127.0.0.1",
            "Karar 3. Görevleri sırala ve src/main.py dosyasını incele.",
        ):
            with self.subTest(text=text):
                self.assertEqual(scan(text), [])
