// 실행 중인 Playwright 브라우저(browser.cjs, CDP 9333)에 붙어 네이버 블로그 글을 다룬다.
// 연결만 끊고 끝나므로 창은 계속 열려 있다. browser.close()는 부르지 않는다.
//
// 명령:
//   check                                 로그인 여부 확인 (글쓰기 화면을 열어 봄)
//   write --title T --body-file F [--image P]... [--publish] [--shot S]
//                                         새 글 작성. 본문 파일의 한 줄 = 한 문단, 빈 줄 = 빈 문단
//   add-image --url <글 주소> --image P [--image P]... [--publish] [--shot S]
//                                         기존 글 수정 화면에서 본문 끝에 이미지 추가
//   publish [--shot S]                    지금 열린 작성/수정 화면을 검증한 뒤 발행
//
// 출력: 마지막 줄에 결과(LOGIN_REQUIRED / DRAFT_READY / PUBLISHED: <주소> / ERROR: ...)
// 사용법: NODE_PATH="$(npm root -g)" node post.cjs <명령> [옵션]
const fs = require('fs');
const os = require('os');
const path = require('path');
const { chromium } = require('playwright');

const DRAFT_STATE = path.join(os.homedir(), '.naver-blog-playwright-draft.json');

// ---------- 인자 ----------
function parseArgs(argv) {
  const [cmd, ...rest] = argv;
  const o = { cmd, image: [] };
  for (let i = 0; i < rest.length; i++) {
    if (!rest[i].startsWith('--')) continue;
    const key = rest[i].slice(2);
    const next = rest[i + 1];
    const isFlag = next === undefined || next.startsWith('--');
    const val = isFlag ? true : next;
    if (!isFlag) i++;
    if (key === 'image') o.image.push(path.resolve(val));
    else o[key.replace(/-(\w)/g, (_, c) => c.toUpperCase())] = val;
  }
  return o;
}

function fail(msg, code = 1) {
  console.log(`ERROR: ${msg}`);
  process.exit(code);
}

// ---------- 브라우저 ----------
async function connect() {
  const browser = await chromium
    .connectOverCDP('http://127.0.0.1:9333')
    .catch(() => fail('브라우저가 떠 있지 않습니다. browser.cjs를 먼저 실행하세요.'));
  const pages = browser.contexts().flatMap((c) => c.pages());
  const page = pages.find((p) => p.url().includes('blog.naver.com')) || pages.find((p) => p.url().includes('naver.com')) || pages[0];
  if (!page) fail('열린 탭이 없습니다.');
  await page.bringToFront();
  return page;
}

const editorFrame = (page) => page.frames().find((f) => /PostWriteForm|PostUpdateForm/.test(f.url()));

async function waitEditor(page) {
  for (let i = 0; i < 40; i++) {
    if (page.url().includes('nid.naver.com')) {
      console.log('LOGIN_REQUIRED');
      process.exit(3);
    }
    const f = editorFrame(page);
    if (f && (await f.locator('.se-documentTitle').count().catch(() => 0))) {
      await page.waitForTimeout(1500);
      await dismissPopups(f);
      return f;
    }
    await page.waitForTimeout(500);
  }
  fail(`에디터를 찾지 못했습니다. URL: ${page.url()}`);
}

// '작성 중인 글이 있습니다' 이어쓰기 팝업(취소 = 새로 쓰기)과 도움말 패널을 닫는다.
async function dismissPopups(frame) {
  for (const sel of ['.se-popup-button-cancel', '.se-help-panel-close-button']) {
    const b = frame.locator(sel).first();
    if (await b.isVisible().catch(() => false)) await b.click().catch(() => {});
  }
}

// ---------- 본문 읽기/검증 ----------
const clean = (t) => t.replace(/[​﻿]/g, '').replace(/ /g, ' ');
const paraLoc = (frame) => frame.locator('.se-component.se-text .se-text-paragraph');

async function readDoc(frame) {
  const title = clean(await frame.locator('.se-documentTitle .se-text-paragraph').first().textContent()).trim();
  const body = (await paraLoc(frame).allTextContents()).map(clean);
  while (body.length && body[body.length - 1].trim() === '') body.pop(); // 끝의 빈 문단은 무시
  const images = await frame.locator('.se-component.se-image').count();
  return { title, body, images };
}

const sameDoc = (a, b) => a.title === b.title && JSON.stringify(a.body) === JSON.stringify(b.body) && a.images === b.images;

// 에디터가 문단 끝에 덧붙이는 추천 문구(예: '적절한 연하장') 같은 꼬리를 지운다.
async function trimTail(page, loc, want) {
  for (let tries = 0; tries < 60; tries++) {
    const now = clean(await loc.textContent());
    if (now === want) return true;
    if (!now.startsWith(want) && !want.startsWith(now)) return false;
    await loc.click();
    await page.keyboard.press('End');
    if (now.startsWith(want)) await page.keyboard.press('Backspace');
    else await page.keyboard.insertText(want.slice(now.length));
    await page.waitForTimeout(120);
  }
  return false;
}

async function repair(page, frame, want) {
  await page.waitForTimeout(1500); // 늦게 붙는 추천 문구까지 기다린다
  const titleLoc = frame.locator('.se-documentTitle .se-text-paragraph').first();
  if (!(await trimTail(page, titleLoc, want.title))) return false;
  const count = await paraLoc(frame).count();
  for (let i = 0; i < Math.min(count, want.body.length); i++) {
    if (!(await trimTail(page, paraLoc(frame).nth(i), want.body[i]))) return false;
  }
  return sameDoc(await readDoc(frame), want);
}

// ---------- 동작 ----------
async function openNewEditor(page) {
  await page.goto('https://blog.naver.com/GoBlogWrite.naver', { waitUntil: 'domcontentloaded', timeout: 30000 });
  return waitEditor(page);
}

// 키 이벤트 대신 insertText를 써서 한글 IME 자모(ㅣ, ㅡㅇ 등)가 끼어드는 문제를 피한다.
async function typeDoc(page, frame, title, lines) {
  await frame.locator('.se-documentTitle .se-text-paragraph').first().click();
  await page.keyboard.insertText(title);
  await paraLoc(frame).first().click();
  for (let i = 0; i < lines.length; i++) {
    if (lines[i]) await page.keyboard.insertText(lines[i]);
    if (i < lines.length - 1) await page.keyboard.press('Enter');
  }
}

async function addImages(page, frame, images) {
  for (const img of images) {
    if (!fs.existsSync(img)) fail(`이미지 파일이 없습니다: ${img}`);
    const before = await frame.locator('.se-component.se-image').count();
    await paraLoc(frame).last().click();
    await page.keyboard.press('End');
    const [chooser] = await Promise.all([
      page.waitForEvent('filechooser', { timeout: 15000 }),
      frame.locator('button[data-name="image"]:visible, button.se-image-toolbar-button:visible').first().click(),
    ]);
    await chooser.setFiles(img);
    await frame.locator('.se-component.se-image').nth(before).locator('img').waitFor({ timeout: 60000 });
    await page.waitForTimeout(1500);
  }
}

async function publish(page, frame, want, shot) {
  const now = await readDoc(frame);
  if (!sameDoc(now, want) && !(await repair(page, frame, want))) {
    fail(`발행 중단: 화면 내용이 예상과 다릅니다.\n예상: ${JSON.stringify(want)}\n실제: ${JSON.stringify(await readDoc(frame))}`);
  }
  await frame.locator('button[class*="publish_btn"]:visible').first().click();
  await frame.locator('button[class*="confirm_btn"]:visible').first().waitFor({ timeout: 10000 });
  await frame.locator('button[class*="confirm_btn"]:visible').first().click();
  await page.waitForURL((u) => !/PostWriteForm|PostUpdateForm|Redirect=Write/.test(u.toString()), { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(3000);
  const u = new URL(page.url());
  const blogId = u.searchParams.get('blogId');
  const logNo = u.searchParams.get('logNo');
  const postUrl = blogId && logNo ? `https://blog.naver.com/${blogId}/${logNo}` : page.url();
  if (shot) await page.screenshot({ path: shot });
  fs.rmSync(DRAFT_STATE, { force: true });
  console.log(`PUBLISHED: ${postUrl}`);
}

async function finishDraft(page, frame, want, opts) {
  fs.writeFileSync(DRAFT_STATE, JSON.stringify(want));
  if (opts.publish) return publish(page, frame, want, opts.shot);
  if (opts.shot) await page.screenshot({ path: opts.shot });
  console.log('DRAFT_READY (발행 전. 발행하려면 publish 명령)');
}

// ---------- 명령 ----------
(async () => {
  const opts = parseArgs(process.argv.slice(2));
  const page = await connect();

  if (opts.cmd === 'check') {
    await openNewEditor(page);
    const m = page.url().match(/blog\.naver\.com\/([^/?#]+)/);
    console.log(`LOGGED_IN${m ? `: ${m[1]}` : ''}`);
  } else if (opts.cmd === 'write') {
    if (!opts.title || !opts.bodyFile) fail('--title 과 --body-file 이 필요합니다.');
    const lines = fs.readFileSync(opts.bodyFile, 'utf8').replace(/\r/g, '').replace(/\n+$/, '').split('\n');
    const frame = await openNewEditor(page);
    await typeDoc(page, frame, opts.title, lines);
    const want = { title: opts.title, body: lines, images: 0 };
    if (!(await repair(page, frame, want))) fail(`입력 확인 실패: ${JSON.stringify(await readDoc(frame))}`);
    await addImages(page, frame, opts.image);
    want.images = opts.image.length;
    console.log(`TITLE: ${want.title}\nPARAGRAPHS: ${lines.length}, IMAGES: ${want.images}`);
    await finishDraft(page, frame, want, opts);
  } else if (opts.cmd === 'add-image') {
    if (!opts.url || !opts.image.length) fail('--url 과 --image 가 필요합니다.');
    const m = String(opts.url).match(/blog\.naver\.com\/([^/?#]+)\/(\d+)/) || [];
    const u = new URL(opts.url);
    const blogId = m[1] || u.searchParams.get('blogId');
    const logNo = m[2] || u.searchParams.get('logNo');
    if (!blogId || !logNo) fail('글 주소에서 blogId/logNo를 찾지 못했습니다.');
    await page.goto(`https://blog.naver.com/PostUpdateForm.naver?blogId=${blogId}&logNo=${logNo}`, { waitUntil: 'domcontentloaded' });
    const frame = await waitEditor(page);
    const before = await readDoc(frame);
    await addImages(page, frame, opts.image);
    const want = { ...before, images: before.images + opts.image.length };
    console.log(`TITLE: ${want.title}\nIMAGES: ${before.images} -> ${want.images}`);
    await finishDraft(page, frame, want, opts);
  } else if (opts.cmd === 'publish') {
    const frame = editorFrame(page);
    if (!frame) fail('열려 있는 작성/수정 화면이 없습니다.');
    if (!fs.existsSync(DRAFT_STATE)) fail('검증할 초안 기록이 없습니다. write 또는 add-image부터 실행하세요.');
    await publish(page, frame, JSON.parse(fs.readFileSync(DRAFT_STATE, 'utf8')), opts.shot);
  } else {
    fail('명령: check | write | add-image | publish');
  }
})()
  .then(() => process.exit(0))
  .catch((err) => fail(err && err.message));
