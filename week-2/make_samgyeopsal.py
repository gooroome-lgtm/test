"""삼겹살 구이 이미지(SVG) 생성기 — 표준 라이브러리만 사용.

비율: 1600x1100. 무쇠 불판 위에 노릇하게 구워진 삼겹살 3줄 + 마늘 몇 조각.
SVG 필터(feTurbulence, feDisplacementMap, feSpecularLighting)로
고기 결, 지방의 반투명감, 기름 광택을 흉내 낸다.
"""
import math
import random

random.seed(7)
W, H = 1600, 1100


def wavy(x0, x1, y, amp, freq, phase, steps=60):
    """x0→x1 방향 물결선 좌표 목록."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        yy = (y + amp * math.sin(t * freq * math.tau + phase)
              + amp * 0.45 * math.sin(t * freq * 2.7 * math.tau + phase * 1.9))
        pts.append((x, yy))
    return pts


def band_path(x0, x1, top, bot):
    """위 물결선(top)과 아래 물결선(bot) 사이를 채우는 path."""
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in top)
    d += " L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in reversed(bot)) + " Z"
    return d


def slice_outline(cx, cy, w, h, rot):
    """살짝 울퉁불퉁한 둥근 직사각형 외곽선."""
    pts = []
    n = 90
    for i in range(n):
        a = i / n * math.tau
        # 슈퍼타원 모양 → 직사각형에 가까운 둥근 형태
        ca, sa = math.cos(a), math.sin(a)
        p = 0.22
        x = math.copysign(abs(ca) ** p, ca) * w / 2
        y = math.copysign(abs(sa) ** p, sa) * h / 2
        jitter = 1 + random.uniform(-0.012, 0.012)
        x *= jitter
        y *= 1 + random.uniform(-0.03, 0.03)
        r = math.radians(rot)
        pts.append((cx + x * math.cos(r) - y * math.sin(r),
                    cy + x * math.sin(r) + y * math.cos(r)))
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"


def meat_slice(idx, cx, cy, w, h, rot):
    """삼겹살 한 줄: 껍질쪽 지방 / 살 / 지방 / 살 / 지방 층."""
    sid = f"s{idx}"
    x0, x1 = cx - w / 2 - 20, cx + w / 2 + 20
    top = cy - h / 2
    # 층 두께 비율 (위→아래). 짝수 인덱스=지방, 홀수=살
    ratios = [0.13, 0.20, 0.13, 0.26, 0.10, 0.18]
    ratios = [r * random.uniform(0.85, 1.15) for r in ratios]
    s = sum(ratios)
    ratios = [r / s for r in ratios]

    lines = [wavy(x0, x1, top - 30, 0, 1, 0)]
    acc = top
    for r in ratios[:-1]:
        acc += r * h
        lines.append(wavy(x0, x1, acc, h * 0.035, random.uniform(1.2, 2.4),
                          random.uniform(0, math.tau)))
    lines.append(wavy(x0, x1, top + h + 30, 0, 1, 0))

    layers = []
    for i in range(len(ratios)):
        fill = f"url(#fat{idx})" if i % 2 == 0 else f"url(#lean{idx})"
        filt = 'filter="url(#fatTex)"' if i % 2 == 0 else 'filter="url(#leanTex)"'
        layers.append(f'<path d="{band_path(x0, x1, lines[i], lines[i+1])}" fill="{fill}" {filt}/>')

    # 석쇠 자국 (불판 무늬와 맞춘 대각선 그을음)
    marks = []
    for k in range(-4, 5):
        mx = cx + k * 140 + random.uniform(-6, 6)
        marks.append(
            f'<rect x="{mx-17:.1f}" y="{top-40:.1f}" width="30" height="{h+80:.1f}" rx="10" '
            f'transform="rotate(-8 {mx:.1f} {cy:.1f})" fill="#2a1205" opacity="{random.uniform(0.45, 0.6):.2f}" '
            f'filter="url(#charMark)"/>')

    outline = slice_outline(cx, cy, w, h, 0)
    return f'''
  <g transform="rotate({rot} {cx} {cy})">
    <!-- 그림자 -->
    <path d="{outline}" fill="#000" opacity="0.55" transform="translate(10 16)" filter="url(#shadowBlur)"/>
    <path d="{outline}" fill="#4a210b" transform="translate(0 12)"/>
    <path d="{outline}" fill="#6b3214" transform="translate(0 6)"/>
    <clipPath id="clip{sid}"><path d="{outline}"/></clipPath>
    <g clip-path="url(#clip{sid})" filter="url(#organicEdge)">
      {''.join(layers)}
      <g style="mix-blend-mode:multiply">{''.join(marks)}</g>
      <!-- 가장자리 바삭하게 탄 부분 -->
      <path d="{outline}" fill="none" stroke="#5a2a0c" stroke-width="26" opacity="0.55" filter="url(#edgeBlur)"/>
      <path d="{outline}" fill="none" stroke="#2b1204" stroke-width="7" opacity="0.6" filter="url(#markBlur)"/>
      <path d="{outline}" fill="none" stroke="#ffe2b0" stroke-width="5" opacity="0.35" transform="translate(0 4)" filter="url(#markBlur)"/>
      <!-- 기름 광택 -->
      <rect x="{cx-w/2}" y="{top}" width="{w}" height="{h}" fill="#fff" filter="url(#sheen)" style="mix-blend-mode:screen" opacity="0.4"/>
    </g>
  </g>'''


def garlic(cx, cy, r, rot):
    return f'''
  <g transform="rotate({rot} {cx} {cy})">
    <ellipse cx="{cx+5}" cy="{cy+8}" rx="{r}" ry="{r*0.72}" fill="#000" opacity="0.5" filter="url(#shadowBlur)"/>
    <ellipse cx="{cx}" cy="{cy}" rx="{r}" ry="{r*0.72}" fill="url(#garlicG)" filter="url(#fatTex)"/>
    <ellipse cx="{cx}" cy="{cy}" rx="{r}" ry="{r*0.72}" fill="none" stroke="#9a6a2a" stroke-width="3" opacity="0.7"/>
    <ellipse cx="{cx-r*0.1}" cy="{cy-r*0.05}" rx="{r*0.28}" ry="{r*0.16}" fill="#c9a060" opacity="0.5"/>
  </g>'''


# 불판(무쇠 그릴) 줄무늬
grate = []
for k in range(-8, 18):
    x = k * 140
    grate.append(f'<rect x="{x}" y="-200" width="110" height="{H+400}" fill="url(#ridge)" '
                 f'transform="rotate(-8 {W/2} {H/2})"/>')

slices = [
    meat_slice(0, 790, 300, 1180, 210, -4),
    meat_slice(1, 760, 560, 1220, 230, 2),
    meat_slice(2, 830, 820, 1150, 200, -1),
]
garlics = [garlic(1390, 450, 38, 20), garlic(1450, 700, 34, -30),
           garlic(160, 690, 36, 10), garlic(220, 960, 32, 45)]


def grad_pair(i, fat_tint, lean_dark):
    return f'''
    <linearGradient id="fat{i}" x1="0" y1="0" x2="1" y2="0.3">
      <stop offset="0" stop-color="#d4953f"/>
      <stop offset="0.35" stop-color="{fat_tint}"/>
      <stop offset="0.7" stop-color="#f0cf8c"/>
      <stop offset="1" stop-color="#c98b45"/>
    </linearGradient>
    <linearGradient id="lean{i}" x1="0" y1="0" x2="1" y2="0.2">
      <stop offset="0" stop-color="{lean_dark}"/>
      <stop offset="0.3" stop-color="#a8653f"/>
      <stop offset="0.55" stop-color="#b9774a"/>
      <stop offset="0.8" stop-color="#9c5834"/>
      <stop offset="1" stop-color="{lean_dark}"/>
    </linearGradient>'''


svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <defs>
    {grad_pair(0, "#ecc887", "#7d3b18")}
    {grad_pair(1, "#f0d199", "#8a4420")}
    {grad_pair(2, "#e8c07a", "#743516")}
    <radialGradient id="garlicG" cx="0.45" cy="0.4" r="0.7">
      <stop offset="0" stop-color="#fbf0d2"/>
      <stop offset="0.6" stop-color="#ead39a"/>
      <stop offset="1" stop-color="#b98a43"/>
    </radialGradient>
    <linearGradient id="ridge" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#050505"/>
      <stop offset="0.3" stop-color="#141312"/>
      <stop offset="0.48" stop-color="#2a2724"/>
      <stop offset="0.6" stop-color="#1f1d1b"/>
      <stop offset="1" stop-color="#040404"/>
    </linearGradient>
    <radialGradient id="vignette" cx="0.5" cy="0.5" r="0.75">
      <stop offset="0.55" stop-color="#000" stop-opacity="0"/>
      <stop offset="1" stop-color="#000" stop-opacity="0.75"/>
    </radialGradient>
    <radialGradient id="warmLight" cx="0.35" cy="0.25" r="0.8">
      <stop offset="0" stop-color="#ffa050" stop-opacity="0.32"/>
      <stop offset="1" stop-color="#ffb066" stop-opacity="0"/>
    </radialGradient>

    <!-- 살코기: 근섬유 결 + 굽기 얼룩 -->
    <filter id="leanTex" x="-5%" y="-20%" width="110%" height="140%">
      <feTurbulence type="fractalNoise" baseFrequency="0.004 0.09" numOctaves="4" seed="3" result="fiber"/>
      <feColorMatrix in="fiber" type="matrix" values="0 0 0 0 0.32  0 0 0 0 0.14  0 0 0 0 0.06  0 0 0 1.0 -0.35" result="fiberC"/>
      <feTurbulence type="fractalNoise" baseFrequency="0.018" numOctaves="3" seed="11" result="blotch"/>
      <feColorMatrix in="blotch" type="matrix" values="0 0 0 0 0.15  0 0 0 0 0.05  0 0 0 0 0  0 0 0 2.2 -0.95" result="blotchC"/>
      <feComposite in="fiberC" in2="SourceGraphic" operator="atop" result="a"/>
      <feComposite in="blotchC" in2="SourceGraphic" operator="in" result="b"/>
      <feMerge><feMergeNode in="a"/><feMergeNode in="b"/></feMerge>
    </filter>

    <!-- 지방: 부드러운 반투명 얼룩 + 노릇한 반점 -->
    <filter id="fatTex" x="-5%" y="-20%" width="110%" height="140%">
      <feTurbulence type="fractalNoise" baseFrequency="0.012 0.04" numOctaves="4" seed="21" result="n"/>
      <feColorMatrix in="n" type="matrix" values="0 0 0 0 0.66  0 0 0 0 0.38  0 0 0 0 0.12  0 0 0 1.4 -0.45" result="brown"/>
      <feTurbulence type="fractalNoise" baseFrequency="0.05" numOctaves="2" seed="5" result="n2"/>
      <feColorMatrix in="n2" type="matrix" values="0 0 0 0 1  0 0 0 0 0.96  0 0 0 0 0.85  0 0 0 0.6 -0.3" result="glow"/>
      <feComposite in="brown" in2="SourceGraphic" operator="in" result="b"/>
      <feComposite in="glow" in2="SourceGraphic" operator="in" result="g"/>
      <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="b"/></feMerge>
    </filter>

    <!-- 층 경계를 유기적으로 흔들기 -->
    <filter id="organicEdge" x="-5%" y="-10%" width="110%" height="120%">
      <feTurbulence type="fractalNoise" baseFrequency="0.02 0.05" numOctaves="2" seed="9" result="d"/>
      <feDisplacementMap in="SourceGraphic" in2="d" scale="14" xChannelSelector="R" yChannelSelector="G"/>
    </filter>

    <!-- 기름 광택: 노이즈 범프 + 스펙큘러 라이트 -->
    <filter id="sheen" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.025 0.06" numOctaves="3" seed="17" result="bump"/>
      <feGaussianBlur in="bump" stdDeviation="3.5" result="bumpS"/>
      <feSpecularLighting in="bumpS" surfaceScale="6" specularConstant="1.6" specularExponent="18" lighting-color="#fff4dc" result="spec">
        <feDistantLight azimuth="235" elevation="38"/>
      </feSpecularLighting>
      <feComponentTransfer in="spec">
        <feFuncA type="linear" slope="1.6" intercept="-0.6"/>
      </feComponentTransfer>
    </filter>

    <!-- 무쇠 불판 질감 -->
    <filter id="ironTex">
      <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="2" result="grain"/>
      <feColorMatrix in="grain" type="matrix" values="0 0 0 0 0.35  0 0 0 0 0.33  0 0 0 0 0.3  0 0 0 0.18 0" result="g"/>
      <feComposite in="g" in2="SourceGraphic" operator="in" result="gi"/>
      <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="gi"/></feMerge>
    </filter>

    <filter id="shadowBlur" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="14"/></filter>
    <filter id="charMark" x="-50%" y="-10%" width="200%" height="120%">
      <feTurbulence type="fractalNoise" baseFrequency="0.08" numOctaves="3" seed="4" result="n"/>
      <feDisplacementMap in="SourceGraphic" in2="n" scale="16" xChannelSelector="R" yChannelSelector="G" result="d"/>
      <feGaussianBlur in="d" stdDeviation="3.5"/>
    </filter>
    <filter id="markBlur" x="-50%" y="-10%" width="200%" height="120%"><feGaussianBlur stdDeviation="4"/></filter>
    <filter id="edgeBlur" x="-10%" y="-30%" width="120%" height="160%"><feGaussianBlur stdDeviation="9"/></filter>
    <filter id="steamBlur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="30"/></filter>
  </defs>

  <!-- 불판 -->
  <rect width="{W}" height="{H}" fill="#070707"/>
  <g filter="url(#ironTex)">{''.join(grate)}</g>
  <!-- 불판 위 기름 번들거림 -->
  <ellipse cx="520" cy="420" rx="420" ry="260" fill="#ffcf8a" opacity="0.05" filter="url(#steamBlur)"/>

  {''.join(garlics)}
  {''.join(slices)}

  <!-- 김(연기) -->
  <g opacity="0.10" fill="#fff" filter="url(#steamBlur)">
    <ellipse cx="560" cy="200" rx="160" ry="60"/>
    <ellipse cx="980" cy="470" rx="130" ry="50"/>
    <ellipse cx="700" cy="760" rx="150" ry="45"/>
  </g>

  <rect width="{W}" height="{H}" fill="url(#warmLight)"/>
  <rect width="{W}" height="{H}" fill="url(#vignette)"/>
</svg>'''

if __name__ == "__main__":
    import pathlib
    out = pathlib.Path(__file__).with_name("samgyeopsal.svg")
    out.write_text(svg, encoding="utf-8")
    print("wrote", out)
