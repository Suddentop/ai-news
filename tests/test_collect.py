import sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import collect as c, group, translate

RSS = '''<?xml version="1.0"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>t</title>
<item><title>A &amp;lt;b&amp;gt;chip&amp;lt;/b&amp;gt; law</title><link>http://a.com/1</link><pubDate>2026-12-25 07:00:00</pubDate></item>
<item><title>bad</title><link>javascript:alert(1)</link><pubDate>Thu, 24 Dec 2026 22:32:42 +0000</pubDate></item>
<item><title>no date</title><link>https://a.com/3</link></item></channel></rss>'''.encode()
ATOM = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><title type="html"><![CDATA[Robot AI]]></title>
<link rel="alternate" href="https://b.com/1"/><published>2026-12-24T10:00:00-05:00</published></entry></feed>'''

class T(unittest.TestCase):
    def test_todo(self):
        import json, tempfile
        now = datetime.now(timezone.utc); t = int(now.timestamp())
        X = lambda i, u, **k: {"id": i, "url": u, "cat": "news", "ts": t - 60, "title": i, "src": "s", **k}
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "notes.json").write_text(json.dumps({"items": [{"url": "https://www.a.com/1/", "points": ["p"]}]}))
            got = c.todo([X("a", "https://a.com/1"), X("b", "https://a.com/2"), X("g", "https://a.com/3"), X("h", "https://a.com/1", of="g"),
                          X("p", "https://a.com/4", cat="paper"), X("o", "https://a.com/5", ts=t - 99 * 3600)], now, Path(d))
        self.assertEqual([x["id"] for x in got], ["b"])

    def test_ai_topic_filter(self):
        for ok in ("Open models had a moment this year", "Accelerating Reinforcement Learning Weight Refit",
                   "Keep Distributed Training Running", "Advancing Kubernetes for Agents at Scale", "Vibe coders take on Strava", "오픈AI, AI 도입"):
            self.assertTrue(c.AI.search(ok), ok)
        for no in ("Border agents and surveillance video", "Drone swarm talks like dolphins",
                   "What's new for game developers"):
            self.assertFalse(c.AI.search(no), no)

    def test_rss(self):
        r = c.parse_feed(RSS, {"name": "n", "cat": "tech"})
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
    def test_topic(self):
        f = {"name": "n", "cat": "news", "exclude": r"^\[AI 이슈트렌드\]"}
        mk = lambda t, d="": f"<rss><channel><item><title>{t}</title><description>{d}</description><link>https://a.com/{abs(hash(t))}</link><pubDate>2026-12-25 07:00:00</pubDate></item></channel></rss>".encode()
        n = lambda *a: len(c.parse_feed(mk(*a), f))
        self.assertEqual([n("[AI 이슈트렌드] 탄핵"), n("국경 사망 조사"), n("AI가 바꾼 병원"), n("메타 안경 금지", "인공지능 안경")], [0, 0, 1, 1])
    def test_excerpt(self):
        self.assertEqual(c.excerpt("arXiv:2612.1v1 Announce Type: new Abstract: We present a fairly long useful thing.", "T"), "We present a fairly long useful thing.")
        self.assertLessEqual(len(c.excerpt("word " * 200, "T")), 161)
    def test_group(self):
        X = [{"id": i, "src": s, "ts": 0, "cat": "news", "title": t} for i, s, t in (("a", "A", "x"), ("b", "B", "가"), ("c", "C", "y"), ("d", "A", "z"))]
        g = group.cluster(X, [[1, 0], [.9, .436], [.436, .9], [1, 0]])
        self.assertEqual(len(g), 1)
        self.assertEqual({x["id"] for x in g[0]} - {"a", "b", "d"}, set())
        self.assertTrue(all(len({x["src"] for x in k}) == len(k) for k in g))
        self.assertEqual(group.pick(X)["id"], "b")
    def test_translate_checks(self):
        g = lambda a, b: translate.good(a, translate.tidy(b))
        self.assertEqual(g("Nvidia ships 3 chips", "엔비디아, 칩 3 개 출하"), "엔비디아, 칩 3개 출하")
        self.assertIsNone(g("Nvidia ships 3 chips", "엔비디아, 칩 4개 출하"))
        self.assertIsNone(g("Jensen Huang speaks at event", "제이슨 황, 행사 연설"))
        self.assertIsNone(g("Nvidia ships chips", "엔비디아 芯片 출하"))
if __name__ == "__main__": unittest.main()
