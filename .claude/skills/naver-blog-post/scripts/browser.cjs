// 네이버 블로그 작업용 Playwright 브라우저를 띄운다(화면에 보이는 Chromium).
// - 로그인 유지: 영구 프로필(~/.naver-blog-playwright, NAVER_PW_PROFILE로 변경 가능)을 쓴다.
// - 다른 스크립트(post.cjs)가 붙을 수 있게 CDP 포트 9333을 연다(127.0.0.1 전용).
// - 이미 떠 있으면 아무것도 하지 않고 ALREADY_RUNNING을 출력한다.
// - 사용자가 창(모든 탭)을 닫거나 브라우저를 종료하면 이 스크립트도 끝난다.
// 사용법(백그라운드 실행): NODE_PATH="$(npm root -g)" node browser.cjs [상태파일경로]
const fs = require('fs');
const os = require('os');
const path = require('path');
const { chromium } = require('playwright');

const CDP_PORT = 9333;
const PROFILE = process.env.NAVER_PW_PROFILE || path.join(os.homedir(), '.naver-blog-playwright');
const [statusPath] = process.argv.slice(2);
const report = (text) => {
  console.log(text);
  if (statusPath) fs.writeFileSync(statusPath, text + '\n');
};

(async () => {
  const alive = await fetch(`http://127.0.0.1:${CDP_PORT}/json/version`).then((r) => r.ok).catch(() => false);
  if (alive) {
    report(`ALREADY_RUNNING\nCDP: http://127.0.0.1:${CDP_PORT}`);
    process.exit(0);
  }

  const context = await chromium.launchPersistentContext(PROFILE, {
    headless: false,
    viewport: null,
    locale: 'ko-KR',
    args: ['--window-size=1280,860', `--remote-debugging-port=${CDP_PORT}`],
  });

  const exitWhenNoPages = async () => {
    if (context.pages().length === 0) {
      console.log('모든 탭이 닫혀서 브라우저를 종료합니다.');
      await context.close().catch(() => {});
      process.exit(0);
    }
  };
  context.on('page', (p) => p.on('close', exitWhenNoPages));
  context.on('close', () => {
    console.log('브라우저가 종료되었습니다.');
    process.exit(0);
  });

  const page = context.pages()[0] || (await context.newPage());
  page.on('close', exitWhenNoPages);
  await page.goto('https://www.naver.com', { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForLoadState('load', { timeout: 10000 }).catch(() => {});

  report(['READY', `CDP: http://127.0.0.1:${CDP_PORT}`, `PROFILE: ${PROFILE}`, `URL: ${page.url()}`].join('\n'));
})().catch((err) => {
  report(`ERROR: ${err && err.message}`);
  process.exit(1);
});
