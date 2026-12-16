#!/usr/bin/env python3
"""prompts.json 을 읽어 fal.ai 의 Nano Banana 모델로 PNG 를 만든다.

사용법:
    python3 generate_images.py <images/prompts.json> [--force]

- FAL_KEY 가 필요하다. 환경 변수에 없으면 프로젝트의 .env 파일에서 찾는다
  (prompts.json 폴더와 현재 폴더에서 위로 올라가며 처음 만나는 .env).
  키가 없으면 프롬프트만 출력하고 끝낸다.
- 모델은 FAL_IMAGE_MODEL 로 바꿀 수 있다 (기본: fal-ai/nano-banana, 장당 약 $0.04).
  예: FAL_IMAGE_MODEL=fal-ai/nano-banana-2 (장당 약 $0.08)
- 이미 있는 파일은 건너뛴다. 다시 만들려면 --force.
- 외부 패키지 없이 표준 라이브러리만 쓴다.
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

MODEL = os.environ.get("FAL_IMAGE_MODEL", "fal-ai/nano-banana")
URL = f"https://fal.run/{MODEL}"


def find_key(start_dirs):
    key = os.environ.get("FAL_KEY")
    if key:
        return key.strip()
    seen = set()
    for start in start_dirs:
        for d in [start, *start.parents]:
            env = d / ".env"
            if env in seen:
                continue
            seen.add(env)
            if not env.is_file():
                continue
            for line in env.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith("export "):
                    line = line[len("export "):]
                if line.startswith("FAL_KEY="):
                    value = line.split("=", 1)[1].strip().strip('"').strip("'")
                    if value:
                        return value
    return None


def download(url: str) -> bytes:
    if url.startswith("data:"):
        return base64.b64decode(url.split(",", 1)[1])
    with urllib.request.urlopen(url, timeout=120) as resp:
        return resp.read()


def generate(prompt: str, key: str) -> bytes:
    body = {
        "prompt": prompt,
        "num_images": 1,
        "aspect_ratio": "4:3",
        "output_format": "png",
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Key {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        raise RuntimeError(f"HTTP {e.code}: {detail}") from None
    images = data.get("images") or []
    if not images or not images[0].get("url"):
        raise RuntimeError("응답에 이미지가 없습니다: " + json.dumps(data)[:300])
    return download(images[0]["url"])


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    if not args:
        print(__doc__)
        return 1

    prompts_path = Path(args[0]).resolve()
    base = prompts_path.parent
    items = json.loads(prompts_path.read_text(encoding="utf-8"))

    key = find_key([base, Path.cwd()])
    if not key:
        print("FAL_KEY 가 없어 이미지를 만들지 않았습니다.")
        print("프로젝트의 .env 에 FAL_KEY=... 를 넣거나,")
        print("아래 프롬프트를 Nano Banana 에 직접 붙여넣고 결과를 해당 경로에 저장하세요.\n")
        for it in items:
            print(f"[{(base / it['file']).resolve()}]\n{it['prompt']}\n")
        return 2

    print(f"모델: {MODEL}")
    failed = 0
    for it in items:
        out = (base / it["file"]).resolve()
        if out.exists() and not force:
            print(f"건너뜀 (이미 있음): {out}")
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            out.write_bytes(generate(it["prompt"], key))
            print(f"생성: {out}")
        except (urllib.error.URLError, RuntimeError, KeyError, ValueError) as e:
            failed += 1
            print(f"실패: {out} — {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
