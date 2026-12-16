// fal.ai로 이미지 1장을 만들어 파일로 저장한다. 키는 환경변수 FAL_KEY에서 읽고 출력하지 않는다.
// 사용법: node fal-image.cjs --prompt "<영문 프롬프트>" --out <저장경로.jpg>
//         [--model fal-ai/flux/dev] [--size landscape_4_3]
// size: square_hd | square | portrait_4_3 | portrait_16_9 | landscape_4_3 | landscape_16_9
const fs = require('fs');

const args = {};
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  if (argv[i].startsWith('--')) args[argv[i].slice(2)] = argv[++i];
}
const { prompt, out, model = 'fal-ai/flux/dev', size = 'landscape_4_3' } = args;

(async () => {
  if (!process.env.FAL_KEY) throw new Error('환경변수 FAL_KEY가 없습니다.');
  if (!prompt || !out) throw new Error('--prompt 와 --out 이 필요합니다.');

  const res = await fetch(`https://fal.run/${model}`, {
    method: 'POST',
    headers: { Authorization: `Key ${process.env.FAL_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({
      prompt,
      image_size: size,
      num_inference_steps: 28,
      guidance_scale: 3.5,
      num_images: 1,
      enable_safety_checker: true,
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(`fal.ai 응답 ${res.status}: ${JSON.stringify(data).slice(0, 300)}`);
  const img = data.images && data.images[0];
  if (!img || !img.url) throw new Error('응답에 이미지가 없습니다.');
  if (data.has_nsfw_concepts && data.has_nsfw_concepts[0]) throw new Error('안전 필터에 걸린 이미지입니다. 프롬프트를 바꾸세요.');

  const bin = await fetch(img.url);
  if (!bin.ok) throw new Error(`이미지 다운로드 실패: ${bin.status}`);
  fs.writeFileSync(out, Buffer.from(await bin.arrayBuffer()));
  console.log(`SAVED: ${out}`);
  console.log(`SIZE: ${img.width}x${img.height}, SEED: ${data.seed}, MODEL: ${model}`);
})().catch((err) => {
  console.log(`ERROR: ${err.message}`);
  process.exit(1);
});
