"""오늘날씨 로컬 서버.

- index.html을 서빙하고
- /api/weather?lat=..&lon=.. 요청을 받아 .env의 OPENWEATHER_API_KEY로
  OpenWeather(현재 날씨 · 5일 예보 · 대기질)를 대신 호출해 한 번에 돌려준다.
- API 키는 서버 안에만 있고 브라우저로는 절대 보내지 않는다.

실행: python3 server.py  →  http://localhost:8000
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", "8000"))
OWM = "https://api.openweathermap.org/data/2.5"
# 정적 파일은 이 확장자만 서빙 (.env, server.py 등은 막는다)
STATIC_EXT = {".html", ".css", ".js", ".png", ".jpg", ".jpeg", ".svg", ".ico", ".webp"}


def load_env(path):
    env = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return env


def api_key():
    # 요청마다 다시 읽어서, 키를 바꿔도 서버 재시작이 필요 없게 한다
    return os.environ.get("OPENWEATHER_API_KEY") or load_env(os.path.join(ROOT, ".env")).get("OPENWEATHER_API_KEY", "")


class UpstreamError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def owm_get(endpoint, params, key):
    q = urllib.parse.urlencode({**params, "appid": key})
    try:
        with urllib.request.urlopen(f"{OWM}/{endpoint}?{q}", timeout=10) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e).get("message", "")
        except Exception:
            msg = ""
        raise UpstreamError(e.code, msg or f"OpenWeather 오류 {e.code}")
    except (urllib.error.URLError, TimeoutError) as e:
        raise UpstreamError(502, f"OpenWeather에 연결하지 못했어요 ({e})")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def send_json(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path == "/api/weather":
            return self.handle_weather(urllib.parse.parse_qs(url.query))
        if self.blocked(url.path):
            return self.send_error(404)
        return super().do_GET()

    def do_HEAD(self):
        if self.blocked(urllib.parse.urlparse(self.path).path):
            return self.send_error(404)
        return super().do_HEAD()

    @staticmethod
    def blocked(path):
        path = urllib.parse.unquote(path)
        if path == "/":
            return False
        if any(part.startswith(".") for part in path.split("/") if part):
            return True
        return os.path.splitext(path)[1].lower() not in STATIC_EXT

    def handle_weather(self, qs):
        key = api_key()
        if not key:
            return self.send_json(500, {"error": ".env에 OPENWEATHER_API_KEY가 없어요"})
        try:
            lat = float(qs["lat"][0])
            lon = float(qs["lon"][0])
        except (KeyError, ValueError, IndexError):
            return self.send_json(400, {"error": "lat, lon이 필요해요"})

        params = {"lat": lat, "lon": lon, "units": "metric", "lang": "kr"}
        try:
            with ThreadPoolExecutor(3) as pool:
                cur = pool.submit(owm_get, "weather", params, key)
                fc = pool.submit(owm_get, "forecast", params, key)
                air = pool.submit(owm_get, "air_pollution", {"lat": lat, "lon": lon}, key)
                current, forecast = cur.result(), fc.result()
                try:
                    air_data = air.result()
                except UpstreamError:
                    air_data = None  # 대기질은 없어도 나머지는 보여 준다
        except UpstreamError as e:
            msg = "API 키가 아직 활성화되지 않았거나 올바르지 않아요" if e.status == 401 else str(e)
            return self.send_json(e.status if e.status < 600 else 502, {"error": msg})

        self.send_json(200, {"current": current, "forecast": forecast, "air": air_data})

    def log_message(self, fmt, *args):
        # appid가 로그에 남지 않도록 쿼리 없이 경로만 기록
        sys.stderr.write("%s %s\n" % (self.command, urllib.parse.urlparse(self.path).path))


if __name__ == "__main__":
    if not api_key():
        print("⚠️  .env에 OPENWEATHER_API_KEY가 없어요. 앱은 데모 데이터로 동작해요.")
    print(f"오늘날씨 서버: http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
