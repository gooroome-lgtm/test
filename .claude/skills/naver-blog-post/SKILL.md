---
name: naver-blog-post
description: Playwright로 띄운 브라우저에서 사용자의 네이버 블로그에 새 글을 쓰거나, 기존 글에 이미지(fal.ai 생성 포함)를 넣어 수정·발행한다. "네이버 블로그에 글 써줘", "블로그 포스팅 작성 준비해줘", "이 글에 이미지 넣고 수정해줘", "블로그에 발행까지 해줘"처럼 네이버 블로그 포스팅을 요청할 때 사용한다.
---

# 네이버 블로그 포스팅 스킬

Playwright로 화면에 보이는 Chromium을 띄우고, 그 창에 붙어서 네이버 블로그 스마트에디터를 조작한다.
스크립트는 모두 `.claude/skills/naver-blog-post/scripts/`에 있다. 아래에서 `S`는 이 폴더의 절대경로다
(`/Users/jb/Desktop/test/.claude/skills/naver-blog-post/scripts`).
모든 node 명령은 `NODE_PATH="$(npm root -g)"`를 앞에 붙여 실행한다. Playwright는 npm 전역 설치를 쓴다.

## 지켜야 할 규칙

1. **로그인은 사용자가 직접 한다.** 아이디·비밀번호를 입력하거나 요청하지 않는다. `LOGIN_REQUIRED`가 나오면 Playwright 창에서 로그인해 달라고 하고, 사용자가 됐다고 하면 이어서 진행한다.
2. **발행은 사용자가 요청했을 때만 한다.** "작성 준비", "써 줘"까지만 들었으면 `DRAFT_READY`에서 멈추고 화면을 확인받는다. "발행까지", "올려 줘"처럼 분명히 말했을 때만 `--publish`나 `publish`를 쓴다.
3. **사용자의 말로 쓰지 않은 본문은 발행 전에 보여 준다.** Claude가 지어 쓴 글은 발행 요청이 함께 있었더라도, 최종 답변에 제목·본문 전문을 그대로 적는다.
4. **글 삭제, 공개 범위·카테고리 변경, 다른 사람 글에 대한 댓글·공감은 하지 않는다.** 요청받으면 먼저 확인한다.
5. **결과는 직접 확인하고 보고한다.** `--shot`으로 찍은 스크린샷을 Read로 열어 본 뒤, 게시된 글 주소와 함께 알린다.

## 작업 순서

1. **브라우저 띄우기**: 이미 떠 있으면 그대로 쓴다(스크립트가 `ALREADY_RUNNING`을 출력하고 끝난다).
   - Bash의 `run_in_background: true`로 실행한다.
     `NODE_PATH="$(npm root -g)" node "$S/browser.cjs" <스크래치패드>/status.txt`
   - 이어서 상태 파일에 `READY` 또는 `ALREADY_RUNNING`이 생길 때까지 최대 40초 기다린 뒤 내용을 읽는다.
   - 로그인 정보는 `~/.naver-blog-playwright` 프로필에 남는다. 창을 닫아도 다음에 다시 로그인할 필요가 없다.
2. **로그인 확인**: `node "$S/post.cjs" check`를 실행한다.
   - `LOGGED_IN: <블로그ID>`가 나오면 다음 단계로 간다.
   - `LOGIN_REQUIRED`가 나오면 규칙 1을 따른다.
3. **(선택) 이미지 만들기**: 사용자가 이미지를 원하면 fal.ai로 만든다.
   - 실행: `node "$S/fal-image.cjs" --prompt "<영문 프롬프트>" --out <스크래치패드>/fal/<이름>.jpg`
   - 키는 환경변수 `FAL_KEY`에서 읽는다. 키 값을 출력하거나 대화에 적지 않는다.
   - 프롬프트는 영어로 쓰고 `No text, no letters.`를 붙인다. 이미지 속 글자는 깨지기 쉽다.
   - 만든 이미지는 Read로 열어 내용이 맞는지 확인한다.
4. **새 글 쓰기**
   - 본문을 텍스트 파일에 쓴다. 한 줄이 한 문단이고, 빈 줄은 빈 문단이 된다.
   - 실행: `node "$S/post.cjs" write --title "<제목>" --body-file <파일> [--image <경로>]... [--publish] --shot <스크래치패드>/post.png`
   - 이미지는 본문 끝에 붙는다.
   - `--publish`를 빼면 `DRAFT_READY`에서 멈춘다. 사용자가 확인한 뒤 `node "$S/post.cjs" publish --shot ...`로 발행한다.
5. **기존 글에 이미지 넣고 수정하기**
   - 실행: `node "$S/post.cjs" add-image --url https://blog.naver.com/<ID>/<글번호> --image <경로> [--publish] --shot ...`
   - 글자는 건드리지 않고 본문 끝에 이미지만 더한다.
6. **확인하고 보고하기**
   - 스크린샷을 Read로 확인한다.
   - `PUBLISHED: <주소>`의 주소와 함께, 발행한 제목·본문·이미지와 발행 설정을 사용자에게 알린다. 발행 설정은 기본값(전체공개, 기본 카테고리)이다.

## 알아 둘 점 (실제로 겪은 문제)

1. **한글 자모 끼어들기**: `keyboard.type`으로 한글을 치면 제목·본문 맨 앞에 'ㅣ', 'ㅡㅇ' 같은 자모가 끼었다. 그래서 `post.cjs`는 `keyboard.insertText`를 쓴다.
2. **추천 문구 덧붙음**: 에디터가 마지막 문단 끝에 '적절한 연하장' 같은 문구를 저절로 붙인 적이 있다. `post.cjs`는 입력 직후와 발행 직전에 제목·본문을 예상과 비교한다. 꼬리에 붙은 문구는 End와 Backspace로 지우고, 그래도 다르면 발행하지 않고 `ERROR`로 멈춘다.
3. **Cmd+A, Delete 금지**: 이 두 키는 에디터에서 여러 문단을 한꺼번에 지웠다. 직접 고칠 때도 End와 Backspace로 한 글자씩 지운다.
4. **비슷한 버튼 구분**: 상단 '발행' 버튼은 `button[class*="publish_btn"]`, 설정 창의 최종 버튼은 `button[class*="confirm_btn"]`이다. `has-text("발행")`으로 찾으면 숨겨진 예약 버튼이 먼저 잡힌다.
5. **에디터 위치**: 에디터는 `PostWriteForm`(새 글) / `PostUpdateForm`(수정) iframe 안에 있다.
6. **창 유지**: 스크립트는 끝날 때 `browser.close()`를 부르지 않고 연결만 끊는다. 창은 사용자가 닫을 때까지 열려 있다.
7. **선택자 변경**: 네이버가 화면을 바꿔 선택자가 안 맞으면 스크린샷과 `frame.locator(...)` 조사로 원인을 찾는다. 고친 내용은 이 스킬 파일과 스크립트에 반영한다.
