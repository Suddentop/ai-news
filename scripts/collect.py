"""매시간 RSS와 공개 API에서 AI 소식의 제목·출처·시각·링크만 모아 site/data/live.json을 만든다.

표준 라이브러리만 쓴다. 출처 하나가 실패해도 나머지는 계속 처리하고,
직전에 게시된 live.json을 합쳐서 일시적인 장애 때 소식이 사라지지 않게 한다.
"""
import gzip, hashlib, html, io, json, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import group
import translate

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site/data/live.json"
SITE = "https://suddentop.github.io/ai-news/"
KST = timezone(timedelta(hours=9))
MAX_BYTES = 8_000_000
KEEP = {"official": 7 * 24, "tech": 7 * 24, "news": 48, "paper": 72, "sns": 48}  # 시간
PER_CAT = 60
HN = "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=50"

AI = re.compile(r"\b(AI|A\.I\.|AGI|LLMs?|GPT\S*|ChatGPT|Claude|Gemini|Gemma|Llama|Qwen|DeepSeek|Mistral|Grok|OpenAI|Anthropic|DeepMind|"
                r"machine learning|deep learning|neural|transformers?|diffusion|inference|(coding|autonomous|software|browser|for) agents?|agentic|copilot|codex|robot\w*|humanoids?|"
                r"nemotron|(reasoning|open|foundation|frontier|language) models?|open.?weights?|reinforcement learning|distributed training|vibe.?cod\w*|cuda|nvidia|superintelligence|data cent(er|re)s?|chatbots?)\b|"
                r"인공지능|에이전트|챗봇|로봇|휴머노이드|자율주행|반도체|엔비디아|딥러닝|머신러닝|클로드|제미나이|챗GPT", re.I | re.A)
FIELDS = [
    ("보안·안전", r"secur|vulnerab|hack|malware|cyber|safety|alignment|jailbreak|guardrail|attack|red.?team|보안|해킹|취약점|안전|공격"),
    ("로봇·자율주행", r"robot|humanoid|autonomous (driv|vehicle)|self.?driving|embodied|drone|로봇|휴머노이드|자율주행"),
    ("반도체·인프라", r"\bchips?\b|\bgpus?\b|semiconductor|data ?cent|\btpu|\bcuda|supercomput|hbm|반도체|데이터센터|\b칩|메모리"),
    ("정책·규제", r"regulat|\blaws?\b|lawsuit|court|senate|congress|policy|copyright|\bbans?\b|governor|규제|법안|소송|정책|정부|저작권"),
    ("과학·의료", r"protein|drug|medical|medicine|clinical|health|biolog|chemi|physics|genom|climate|weather|mathemat|의료|신약|과학|수학"),
    ("영상·3D·멀티모달", r"video|image|vision|multimodal|\b3d\b|audio|speech|voice|music|영상|이미지|음성|멀티모달"),
    ("산업·투자", r"raises|funding|acqui|billion|million|\bipo\b|valuation|invest|startup|revenue|투자|인수|상장|매출|스타트업"),
    ("개발 도구", r"\bapi\b|\bsdk\b|coding|codex|\bcode\b|developer|github|open.?source|framework|library|코딩|개발자|오픈소스"),
]
FIELDS = [(n, re.compile(p, re.I)) for n, p in FIELDS]


DROPPED = {}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": f"ai-news-board/1.0 (+{SITE})"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("응답이 너무 큼")
    if data[:2] == b"\x1f\x8b":  # 요청하지 않아도 gzip으로 보내는 출처가 있다
        data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("응답이 너무 큼")
    return data


def clean(s, n=300):
    s = html.unescape(re.sub(r"<[^>]+>", "", html.unescape(s or "")))
    return re.sub(r"\s+", " ", s).strip()[:n]


def when(s):
    """RFC 822, ISO 8601, 시간대가 없는 한국 매체 형식을 읽는다. 못 읽으면 None."""
    s = (s or "").strip()
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=KST)
    except ValueError:
        pass
    try:
        d = parsedate_to_datetime(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError, IndexError):
        return None


def field_of(title):
    return next((n for n, p in FIELDS if p.search(title)), "LLM·에이전트")


def excerpt(s, title):
    """출처가 RSS로 내놓은 소개글의 앞부분만 짧게 쓴다. 본문을 옮겨 싣지 않기 위해 160자로 자른다."""
    s = re.sub(r"^arXiv:\S+\s+Announce Type:.*?Abstract:\s*", "", clean(s, 900))
    if len(s) < 25 or s.startswith(title):
        return ""
    return s if len(s) <= 160 else s[:160].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


def item(cat, src, title, url, t, summ="", desc=""):
    title, url = clean(title), (url or "").strip()
    if url.startswith("http://"):
        url = "https://" + url[7:]
    if not title or not url.startswith("https://") or t is None:
        return None
    return {"id": "live-" + hashlib.sha1(url.encode()).hexdigest()[:12], "cat": cat, "field": field_of(title),
            "title": title, "sum": summ, "src": src, "url": url, "ts": int(t.timestamp()), "ex": excerpt(desc, title)}


def parse_feed(data, feed):
    if b"<!ENTITY" in data:
        raise ValueError("엔티티 선언이 있는 XML은 읽지 않음")
    out = []
    for e in ET.fromstring(data).iter():
        if e.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        v = {}
        for c in e:
            k = c.tag.rsplit("}", 1)[-1]
            if k == "link" and c.get("href"):
                if c.get("rel", "alternate") == "alternate":
                    v["link"] = c.get("href")
            elif k not in v:
                v[k] = "".join(c.itertext())
        t = when(v.get("pubDate") or v.get("published") or v.get("updated") or v.get("date"))
        x = item(feed["cat"], feed["name"], v.get("title"), v.get("link"), t,
                 desc=v.get("description") or v.get("summary") or "")
        if not x:
            continue
        if re.search(feed.get("exclude", "(?!)"), x["title"]):
            DROPPED[x["id"]] = f"{x['src']}: {x['title'][:80]}"; continue
        # ai_only는 제목에, 뉴스는 제목이나 소개글에 AI 관련 낱말이 있어야 한다.
        text = x["title"] + ("" if feed.get("ai_only") else " " + clean(v.get("description") or v.get("summary") or "", 3000))
        if (feed.get("ai_only") or feed["cat"] == "news") and not AI.search(text):
            DROPPED[x["id"]] = f"{x['src']}: {x['title'][:80]}"; continue
        out.append(x)
    return out[:feed.get("max", 60)]


def parse_hn(data):
    out = []
    for h in json.loads(data)["hits"]:
        if AI.search(h.get("title") or ""):
            out.append(item("sns", "Hacker News", h["title"], f"https://news.ycombinator.com/item?id={h['objectID']}",
                            datetime.fromtimestamp(h["created_at_i"], timezone.utc),
                            f"{h.get('points') or 0}점, 댓글 {h.get('num_comments') or 0}개"))
    return [x for x in out if x]


def merge(new, old, now):
    """새 항목이 먼저이고 옛 항목은 빈 곳만 채운다. 오래됐거나 미래 시각인 것과 중복은 뺀다."""
    seen, titles, by = set(), set(), {}
    for x in new + old:
        age = now.timestamp() - x["ts"]
        key = re.sub(r"\W+", "", x["title"]).lower()
        if x["cat"] not in KEEP or not -3600 < age < KEEP[x["cat"]] * 3600 or x["id"] in seen or (x["cat"], key) in titles:
            continue
        seen.add(x["id"]); titles.add((x["cat"], key))
        by.setdefault(x["cat"], []).append(x)
    return [x for c in KEEP for x in sorted(by.get(c, []), key=lambda x: -x["ts"])[:PER_CAT]]


def key(url):
    """주소를 견줄 때 쓰는 모양. site/index.html의 key와 같아야 한다."""
    return re.sub(r"/$", "", re.sub(r"#.*$", "", re.sub(r"^https://(www\.)?", "", url)))


def todo(items, now, data=OUT.parent):
    """한글 요점이 아직 없는 최근 뉴스·공식 발표·신기술 글을 최신순으로 고른다."""
    done = set()
    for f in data.glob("*.json"):
        if f.name not in ("live.json", "index.json"):
            done |= {key(x["url"]) for x in json.loads(f.read_text("utf-8"))["items"] if x.get("points")}
    has = {x.get("of") or x["id"] for x in items if key(x["url"]) in done}
    return sorted((x for x in items if not x.get("of") and x["id"] not in has and x["cat"] in ("news", "official", "tech")
                   and now.timestamp() - x["ts"] < 36 * 3600), key=lambda x: -x["ts"])


def main():
    now, new, failed = datetime.now(timezone.utc), [], []
    feeds = json.loads((ROOT / "scripts/feeds.json").read_text("utf-8"))
    jobs = [(f["name"], f["url"], lambda d, f=f: parse_feed(d, f)) for f in feeds] + [("Hacker News", HN, parse_hn)]
    for name, url, parse in jobs:
        try:
            got = parse(fetch(url))
            print(f"{name}: {len(got)}건")
            new += got
        except Exception as e:
            print(f"::warning::{name} 수집 실패: {type(e).__name__} {e}")
            failed.append(name)
    try:
        old = json.loads(fetch(SITE + "data/live.json"))["items"]
    except Exception as e:
        print(f"이전 자료 없음: {type(e).__name__}")
        old = []
    if not new and not old:
        sys.exit("모든 출처에서 수집하지 못해 게시를 멈춥니다.")
    known = {x["id"]: x["ko"] for x in old if x.get("ko")}
    old = [x for x in old if x["id"] not in DROPPED]  # 이번에 제외한 글은 이전 자료에서도 뺀다
    items = merge(new, old, now)
    for x in items:
        x.pop("of", None)
        if x["id"] in known:
            x["ko"] = known[x["id"]]
    for step in (lambda: translate.run(items), lambda: group.run(items)):
        try:
            step()
        except Exception as e:  # 번역이나 묶기가 실패해도 소식은 게시한다.
            print(f"::warning::{type(e).__name__} {e}")
    OUT.write_text(json.dumps({"updated": int(now.timestamp()), "sources": len(jobs), "failed": failed, "items": items},
                              ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"주제에서 벗어나 제외 {len(DROPPED)}건", *DROPPED.values(), sep="\n  제외: ")
    for x in todo(items, now)[:40]:  # 요점을 쓰는 예약 작업이 이 줄을 읽는다
        print("요점대기 " + json.dumps({k: x[k] for k in ("cat", "src", "ts", "title", "url")}, ensure_ascii=False))
    print(f"저장 {len(items)}건, 실패 출처 {len(failed)}개")


if __name__ == "__main__":
    main()
