// ── Module imports ───────────────────────────
const express = require('express');
const path = require('path');
const fs = require('fs');

// ── Env: .env 로드 (이 폴더 → 상위 폴더 순서로 찾음, Vercel에서는 대시보드 환경변수 사용) ──
for (const dir of [__dirname, path.join(__dirname, '..'), path.join(__dirname, '..', '..')]) {
  const envPath = path.join(dir, '.env');
  if (fs.existsSync(envPath)) {
    process.loadEnvFile(envPath); // Node 20.12+ 내장, 이미 설정된 값은 덮어쓰지 않음
    break;
  }
}

// ── App init & config ────────────────────────
const app = express();
const PORT = process.env.PORT || 3000;
const FAL_KEY = (process.env.FAL_KEY || '').trim();
const FAL_MODEL = 'fal-ai/flux-pro/kontext'; // 이미지 + 프롬프트 → 편집된 이미지
const FAL_TIMEOUT_MS = 120_000;
const MAX_IMAGE_MB = 10;

// 클라이언트 STYLES의 id와 1:1로 맞춘 프롬프트
const STYLE_PROMPTS = {
  classic: 'warm orange and peach clay tones, classic plasticine figure, soft matte finish',
  pastel: 'soft pastel pink and baby blue clay, cute chubby collectible figure, gentle powdery finish',
  vivid: 'bright saturated primary-color plasticine, glossy toy-like modeling clay',
  stopmotion: 'handmade stop-motion movie claymation puppet, visible fingerprints and tool marks, warm brown tones',
};

// ── In-memory data stores ────────────────────
let generations = []; // 최근 생성 기록 (메타데이터만, 재시작 시 초기화)
let nextId = 1;

// ── Middleware ───────────────────────────────
app.use(express.json({ limit: '15mb' })); // 10MB 이미지의 base64(약 1.37배)를 받기 위함
app.use(express.static(path.join(__dirname)));

// ── Helpers ──────────────────────────────────
function buildPrompt(styleId, intensity) {
  const strength =
    intensity >= 80 ? 'Fully transform' : intensity >= 45 ? 'Transform' : 'Gently restyle';
  const keep =
    intensity >= 80
      ? 'Keep the pose and overall composition.'
      : 'Keep the face, pose, hairstyle and clothing recognizable.';
  return `${strength} this photo into a 3D clay character render: ${STYLE_PROMPTS[styleId]}. ` +
    `Smooth rounded sculpted shapes, studio lighting, soft shadows, simple clean background. ${keep}`;
}

async function callFal(input) {
  const res = await fetch(`https://fal.run/${FAL_MODEL}`, {
    method: 'POST',
    headers: { Authorization: `Key ${FAL_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
    signal: AbortSignal.timeout(FAL_TIMEOUT_MS),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail || body);
    const err = new Error(`Fal API ${res.status}: ${detail}`);
    err.status = res.status;
    throw err;
  }
  return body;
}

// Fal 결과 URL을 data URL로 바꿔서 돌려준다 (클라이언트 다운로드·비교 뷰가 그대로 동작하도록)
async function urlToDataURL(url) {
  const res = await fetch(url, { signal: AbortSignal.timeout(60_000) });
  if (!res.ok) throw new Error(`결과 이미지 다운로드 실패 (${res.status})`);
  const type = res.headers.get('content-type') || 'image/jpeg';
  const buf = Buffer.from(await res.arrayBuffer());
  return `data:${type};base64,${buf.toString('base64')}`;
}

// ── API routes ───────────────────────────────
// GET: 서버 상태 (키 설정 여부만 알려주고 값은 절대 노출하지 않음)
app.get('/api/health', (_req, res) => {
  res.json({ success: true, data: { falConfigured: Boolean(FAL_KEY), model: FAL_MODEL } });
});

app.get('/api/generations', (_req, res) => {
  res.json({ success: true, data: generations });
});

// POST: 사진 → 클레이 3D 이미지 생성
app.post('/api/clay', async (req, res) => {
  try {
    const { image, styleId = 'classic', intensity = 70 } = req.body || {};

    if (typeof image !== 'string' || !/^data:image\/(jpeg|png|webp|gif);base64,/.test(image)) {
      return res.status(400).json({ success: false, message: 'image는 JPG/PNG/WEBP/GIF data URL이어야 해요.' });
    }
    if (image.length * 0.75 > MAX_IMAGE_MB * 1024 * 1024) {
      return res.status(400).json({ success: false, message: `이미지는 ${MAX_IMAGE_MB}MB 이하만 가능해요.` });
    }
    if (!STYLE_PROMPTS[styleId]) {
      return res.status(400).json({ success: false, message: `알 수 없는 styleId: ${styleId}` });
    }
    const level = Number(intensity);
    if (!Number.isFinite(level) || level < 10 || level > 100) {
      return res.status(400).json({ success: false, message: 'intensity는 10~100 사이 숫자여야 해요.' });
    }
    if (!FAL_KEY) {
      return res.status(500).json({ success: false, message: '서버에 FAL_KEY가 설정되지 않았어요.' });
    }

    const prompt = buildPrompt(styleId, level);
    const result = await callFal({
      prompt,
      image_url: image, // Fal은 data URI를 그대로 받는다
      guidance_scale: 2.5 + (level / 100) * 2.5, // 강도 10→2.75, 100→5.0
      num_images: 1,
      output_format: 'jpeg',
      safety_tolerance: '2',
    });

    const falImage = result.images && result.images[0];
    if (!falImage || !falImage.url) {
      return res.status(502).json({ success: false, message: '이미지가 생성되지 않았어요. 다른 사진으로 시도해 주세요.' });
    }
    if (result.has_nsfw_concepts && result.has_nsfw_concepts[0]) {
      return res.status(422).json({ success: false, message: '안전 필터에 걸려 이미지를 만들 수 없었어요.' });
    }

    const output = await urlToDataURL(falImage.url);
    const record = {
      id: nextId++,
      styleId,
      intensity: level,
      width: falImage.width,
      height: falImage.height,
      seed: result.seed,
      createdAt: Date.now(),
    };
    generations = [record, ...generations].slice(0, 50);

    res.status(201).json({ success: true, data: { ...record, output, prompt } });
  } catch (err) {
    console.error('[POST /api/clay]', err.message);
    if (err.name === 'TimeoutError') {
      return res.status(504).json({ success: false, message: '생성 시간이 너무 오래 걸려요. 잠시 후 다시 시도해 주세요.' });
    }
    if (err.status === 401 || err.status === 403) {
      return res.status(502).json({ success: false, message: 'Fal API 키가 유효하지 않아요.' });
    }
    if (err.status === 422) {
      return res.status(400).json({ success: false, message: 'Fal이 이 이미지를 처리하지 못했어요.' });
    }
    res.status(502).json({ success: false, message: '이미지 생성 서비스에 문제가 생겼어요. 다시 시도해 주세요.' });
  }
});

// ── SPA fallback (Express 5 문법) ─────────────
app.get('/{*splat}', (_req, res) => {
  res.sendFile(path.join(__dirname, 'index.html'));
});

// ── Error handler ────────────────────────────
app.use((err, _req, res, _next) => {
  console.error(err);
  if (err.type === 'entity.too.large') {
    return res.status(413).json({ success: false, message: '요청이 너무 커요. 더 작은 이미지를 올려 주세요.' });
  }
  if (err.type === 'entity.parse.failed') {
    return res.status(400).json({ success: false, message: '잘못된 JSON 요청이에요.' });
  }
  res.status(500).json({ success: false, message: 'Internal server error' });
});

// ── Startup & export ─────────────────────────
// Local: 서버 시작 / Vercel: app export
if (require.main === module) {
  app.listen(PORT, () => {
    console.log(`Server running on http://localhost:${PORT}`);
    if (!FAL_KEY) console.warn('⚠️  FAL_KEY가 없어요. .env에 FAL_KEY=... 를 넣어 주세요.');
  });
}
module.exports = app;
