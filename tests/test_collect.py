import sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import collect as c

RSS = '''<?xml version="1.0"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>t</title>
<item><title>A &amp;lt;b&amp;gt;chip&amp;lt;/b&amp;gt; law</title><link>http://a.com/1</link><pubDate>2026-12-25 07:00:00</pubDate></item>
<item><title>bad</title><link>javascript:alert(1)</link><pubDate>Thu, 24 Dec 2026 22:32:42 +0000</pubDate></item>
<item><title>no date</title><link>https://a.com/3</link></item></channel></rss>'''.encode()
ATOM = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><title type="html"><![CDATA[Robot AI]]></title>
<link rel="alternate" href="https://b.com/1"/><published>2026-12-24T10:00:00-05:00</published></entry></feed>'''

class T(unittest.TestCase):
    def test_rss(self):
        r = c.parse_feed(RSS, {"name": "n", "cat": "news"})
        self.assertEqual([x["url"] for x in r], ["https://a.com/1"])
        self.assertEqual(r[0]["title"], "A chip law")
        self.assertEqual(r[0]["ts"], int(datetime(2026, 12, 24, 22, tzinfo=timezone.utc).timestamp()))
    def test_atom(self):
        r = c.parse_feed(ATOM, {"name": "n", "cat": "news", "ai_only": True})
        self.assertEqual((r[0]["url"], r[0]["field"]), ("https://b.com/1", "로봇·자율주행"))
    def test_entity_refused(self):
        with self.assertRaises(ValueError):
            c.parse_feed(b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', {"name": "n", "cat": "news"})
    def test_hn(self):
        r = c.parse_hn(b'{"hits":[{"title":"New LLM","objectID":"1","created_at_i":5,"points":3,"num_comments":null},{"title":"Shellvetica","objectID":"2","created_at_i":5}]}')
        self.assertEqual([x["sum"] for x in r], ["3점, 댓글 0개"])
    def test_merge(self):
        now = datetime.now(timezone.utc)
        a = c.item("news", "s", "One", "https://a.com/1", now)
        old = c.item("news", "s", "Old", "https://a.com/2", now - timedelta(days=9))
        fut = c.item("news", "s", "Future", "https://a.com/3", now + timedelta(days=1))
        keep = c.item("news", "s", "Kept", "https://a.com/4", now - timedelta(hours=5))
        self.assertEqual([x["title"] for x in c.merge([a, old, fut], [a, keep], now)], ["One", "Kept"])
if __name__ == "__main__": unittest.main()
