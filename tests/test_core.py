"""Tests that run without network, without real email and without extra packages."""
import email
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from coldcrm.agent.graph import check_draft
from coldcrm.config import Settings
from coldcrm.mailer import Mailer, SendBlocked
from coldcrm.web import allowed_by_robots, html_to_text, same_site_links


class MailerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.s = Settings(from_name="Test", from_email="me@example.com", postal_address="1 Test St",
                          outbox_dir=self.tmp, daily_send_cap=2)

    def test_dry_run_writes_outbox_with_footer(self):
        p = Mailer(self.s).send("lead@example.org", "Hi", "Hello there")
        msg = email.message_from_bytes(Path(p).read_bytes())
        self.assertEqual(msg["To"], "lead@example.org")
        self.assertIn("List-Unsubscribe", msg)
        self.assertIn("1 Test St", msg.get_payload())

    def test_suppressed_and_cap(self):
        m = Mailer(self.s, suppressed={"no@example.org"})
        with self.assertRaises(SendBlocked):
            m.send("No@Example.org", "Hi", "x")
        m.send("a@example.org", "Hi", "x")
        m.send("b@example.org", "Hi", "x")
        with self.assertRaises(SendBlocked):
            m.send("c@example.org", "Hi", "x")

    def test_send_disabled_by_default(self):
        self.assertFalse(Settings.from_env({}).send_enabled)
        self.assertNotIn("secret", repr(Settings(smtp_password="secret")))


class WebTests(unittest.TestCase):
    def test_html_to_text(self):
        d = html_to_text("<html><head><title>Acme</title><script>x=1</script></head>"
                         "<body><h1>We build</h1><p>solar  roofs</p><a href='/about'>About</a></body></html>")
        self.assertEqual(d["title"], "Acme")
        self.assertIn("solar roofs", d["text"])
        self.assertNotIn("x=1", d["text"])

    def test_same_site_links(self):
        out = same_site_links("https://acme.com/", ["/about", "https://other.com/about", "/cart", "/blog#top"])
        self.assertEqual(out, ["https://acme.com/about", "https://acme.com/blog"])

    def test_robots(self):
        self.assertFalse(allowed_by_robots("https://acme.com/x", "User-agent: *\nDisallow: /"))
        self.assertTrue(allowed_by_robots("https://acme.com/x", None))


class ReviewTests(unittest.TestCase):
    def test_check_draft(self):
        self.assertEqual(check_draft("Quick idea for Acme", "Saw your solar roofs. Short note.", ["solar"]), [])
        bad = check_draft("", "Act now [Name] http://x.com " + "w " * 200, [])
        self.assertTrue(any("too long" in i for i in bad))
        self.assertTrue(any("spam" in i for i in bad))
        self.assertTrue(any("placeholder" in i for i in bad))
        self.assertTrue(any("link" in i for i in bad))


if __name__ == "__main__":
    unittest.main()
