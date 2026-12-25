"""llama.cpp 서버를 잠깐 띄워 쓰는 도구. 모델은 GitHub 실행 환경 안에서만 돌고 외부 API는 쓰지 않는다."""
import json, os, subprocess, time, urllib.request
from contextlib import contextmanager


def post(port, path, body, timeout=300):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


@contextmanager
def server(model, port, *args):
    exe = os.environ.get("LLAMA_SERVER", "llama-server")
    p = subprocess.Popen([exe, "-m", model, "--host", "127.0.0.1", "--port", str(port), "-t", str(os.cpu_count()), *args],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(240):
            if p.poll() is not None:
                raise RuntimeError("모델 서버가 시작하지 못함")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except OSError:
                time.sleep(1)
        else:
            raise RuntimeError("모델 서버 준비 시간 초과")
        yield
    finally:
        p.terminate()
        p.wait(20)
