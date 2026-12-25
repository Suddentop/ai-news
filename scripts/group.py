"""여러 출처가 다룬 같은 사건을 하나로 묶는다. 한국어와 영어 제목을 함께 비교하는 bge-m3 모델을 GitHub 안에서 돌린다."""
import os, re
from llm import post, server

LIMIT = 0.70        # 이보다 낮추면 다른 소식이 섞인다(2026-12-25 시험). 놓치는 쪽이 잘못 묶는 쪽보다 낫다.
SPAN = 72 * 3600
PORT = 8093


def pick(xs):
    """대표 소식: 한국어 제목, 기업 공식 글, 먼저 나온 글 순."""
    return min(xs, key=lambda x: (not re.search("[가-힣]", x["title"]), x["cat"] != "official", x["ts"]))


def cluster(xs, vec):
    """묶음 안의 모든 쌍이 기준을 넘을 때만 합친다. 같은 출처끼리는 묶지 않는다."""
    n = len(xs)
    sim = lambda i, j: sum(a * b for a, b in zip(vec[i], vec[j]))
    pairs = sorted(((sim(i, j), i, j) for i in range(n) for j in range(i)
                    if xs[i]["src"] != xs[j]["src"] and abs(xs[i]["ts"] - xs[j]["ts"]) < SPAN), reverse=True)
    ok = {(i, j) for s, i, j in pairs if s >= LIMIT}
    home = {i: [i] for i in range(n)}
    for s, i, j in pairs:
        if s < LIMIT:
            break
        a, b = home[i], home[j]
        if a is not b and all((max(p, q), min(p, q)) in ok for p in a for q in b):
            a.extend(b)
            for q in b:
                home[q] = a
    return [[xs[i] for i in g] for g in {id(g): g for g in home.values()}.values() if len(g) > 1]


def run(items):
    model = os.environ.get("EMBED_MODEL")
    if not model:
        print("묶기: 모델이 없어 건너뜀"); return
    xs = [x for x in items if x["cat"] != "paper"]
    with server(model, PORT, "--embedding", "--pooling", "cls", "-ub", "2048", "-b", "2048", "-c", "8192"):
        vec = []
        for i in range(0, len(xs), 32):
            vec += [d["embedding"] for d in sorted(post(PORT, "/v1/embeddings", {"input": [x["title"] for x in xs[i:i + 32]]})["data"], key=lambda d: d["index"])]
    groups = cluster(xs, vec)
    for g in groups:
        top = pick(g)
        for x in g:
            if x is not top:
                x["of"] = top["id"]
        print("묶음:", " | ".join(f"{x['src']}: {x['title'][:60]}" for x in g))
    print(f"묶음 {len(groups)}개")
