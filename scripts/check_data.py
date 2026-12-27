"""브리핑 JSON의 형식을 확인한다. 하나라도 틀리면 게시를 멈춘다."""
import json, re, sys
from pathlib import Path
D = Path(__file__).resolve().parent.parent / "site/data"
CATS = {"use", "news", "official", "tech", "paper", "sns"}
bad = []
dates = json.loads((D / "index.json").read_text("utf-8"))["dates"]
if not dates or len(set(dates)) != len(dates): bad.append("index.json: 날짜가 비었거나 겹침")
for d in dates:
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", d) or not (D / f"{d}.json").is_file():
        bad.append(f"{d}: 파일 없음"); continue
    e = json.loads((D / f"{d}.json").read_text("utf-8"))
    ids = [x["id"] for x in e["items"]]
    if len(set(ids)) != len(ids): bad.append(f"{d}: id 중복")
    bad += [f"{d}: {k} 없음" for k in ("window", "headline", "lead", "note", "picks") if not e.get(k)]
    bad += [f"{d}: picks의 {p['id']}가 목록에 없음" for p in e.get("picks", []) if p["id"] not in ids]
    for x in e["items"]:
        if x["cat"] not in CATS or not x["url"].startswith("https://") or not all(x.get(k) for k in ("field", "when", "title", "sum", "src", "level")):
            bad.append(f"{x['id']}: 항목 오류")
        if not isinstance(x.get('points', []), list) or not all(isinstance(p, str) and p for p in x.get('points', [])) or not isinstance(x.get('why', ''), str):
            bad.append(f"{x['id']}: points나 why 형식 오류")
n = json.loads((D / "notes.json").read_text("utf-8"))["items"]
if len({x["url"] for x in n}) != len(n): bad.append("notes.json: 주소가 겹침")
for x in n:
    if not (x["url"].startswith("https://") and isinstance(x.get("at"), str) and re.fullmatch(r"\d{4}-\d\d-\d\d", x["at"])
            and all(isinstance(x.get(k), str) and x[k] for k in ("sum", "why")) and isinstance(x.get("ko", ""), str)
            and isinstance(x.get("points"), list) and 3 <= len(x["points"]) <= 5 and all(isinstance(p, str) and p for p in x["points"])):
        bad.append(f"notes.json: {x['url']} 형식 오류")
if bad: sys.exit("\n".join(bad))
print(f"정상: {len(dates)}일치")
