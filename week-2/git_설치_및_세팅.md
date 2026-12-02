# Git · GitHub CLI 설치 및 버전관리 세팅 기록

- **작업일:** 2026-12-02
- **환경:** macOS (Apple Silicon, arm64), zsh
- **프로젝트 폴더:** `~/Desktop/test`

---

## 1. Git 설치 확인

Git은 **이미 설치되어 있었어요.** 따로 설치하지 않았어요.

```bash
git --version
# git version 2.54.0 (Apple Git-157)
```

- 위치: `/usr/bin/git`
- Xcode Command Line Tools(`/Library/Developer/CommandLineTools`)에 함께 들어 있는 Git이에요.

---

## 2. GitHub CLI(gh) 설치

gh는 없었고 Homebrew도 없어서, **GitHub 공식 릴리스**에서 직접 받아 설치했어요.

| 항목 | 내용 |
|---|---|
| 버전 | gh 2.106.0 (2026-11-25) |
| 파일 | `gh_2.106.0_macOS_arm64.zip` |
| 출처 | https://github.com/cli/cli/releases |
| 검증 | 공식 `checksums.txt`로 SHA-256 체크섬 확인 (OK) |
| 설치 위치 | `~/.local/bin/gh` |

설치 과정 요약:

```bash
# 1) 최신 버전 zip과 체크섬 파일 다운로드
curl -fsSLO https://github.com/cli/cli/releases/download/v2.106.0/gh_2.106.0_macOS_arm64.zip
curl -fsSL  https://github.com/cli/cli/releases/download/v2.106.0/gh_2.106.0_checksums.txt | grep " gh_2.106.0_macOS_arm64.zip$" > sum.txt

# 2) 체크섬 확인
shasum -a 256 -c sum.txt

# 3) 압축 풀고 실행 파일 복사
unzip -q gh_2.106.0_macOS_arm64.zip
mkdir -p ~/.local/bin
cp gh_2.106.0_macOS_arm64/bin/gh ~/.local/bin/gh
chmod +x ~/.local/bin/gh
```

### ⚠️ 아직 남은 일: PATH 설정

새 터미널은 `~/.local/bin`을 찾아보지 않아서, 지금은 `gh`를 입력하면 `command not found`가 나와요.
`~/.zshrc`에 아래 한 줄을 추가해야 해요. (Claude가 추가하려 했지만 권한이 거부돼서 직접 해야 해요.)

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
```

추가한 뒤 터미널을 새로 열고 확인:

```bash
gh --version
```

---

## 3. 프로젝트 폴더 버전관리 시작

### 3-1. `.gitignore` 만들기

기록하지 않을 파일을 먼저 정했어요.

```gitignore
# macOS
.DS_Store

# 압축본 (원본 폴더와 중복)
*.zip

# Python
__pycache__/
*.pyc
.venv/
venv/

# Office 임시 파일
~$*
```

- `.DS_Store`: macOS가 폴더마다 자동으로 만드는 파일이라 필요 없어요.
- `*.zip`: `week-1/quests_이정빈_week1.zip`은 quests 폴더를 압축한 거라 내용이 겹치고, 5MB로 가장 커요.
- 이미지(PNG), docx, pdf 같은 과제 결과물은 포함했어요.

### 3-2. 저장소 만들기와 설정

```bash
cd ~/Desktop/test
git init -b main                         # 기본 브랜치 이름을 main으로
git config core.quotepath false          # 한글 파일명이 \354\240... 처럼 깨지지 않게
git config core.precomposeunicode true   # macOS 한글 파일명(자모 분리) 문제 방지
```

### 3-3. 커밋 작성자 설정 (이 폴더에만 적용)

커밋하려면 이름과 이메일이 필요해서 **이 저장소에만** 설정했어요. (`--global`이 아니라서 다른 폴더에는 영향 없음)

```bash
git config user.name "이정빈"
git config user.email "본인 이메일"
```

> GitHub에 올리면 이 이름과 이메일이 커밋 기록에 함께 공개돼요.
> 지금 설정된 값 확인: `git config user.name`, `git config user.email`

모든 폴더에 같은 값을 쓰고 싶으면 `--global`로 한 번 설정하면 돼요.

```bash
git config --global user.name "이름"
git config --global user.email "이메일@example.com"
```

### 3-4. 첫 커밋

```bash
git add -A
git commit -m "첫 커밋: week-1, week-2 과제 파일 추가"
```

- 커밋: `311d2af 첫 커밋: week-1, week-2 과제 파일 추가`
- 파일 27개, 약 17MB
- zip 파일과 `.DS_Store`는 `.gitignore` 덕분에 빠졌어요.

---

## 4. 다음에 할 일

1. **PATH 설정** (위 2번의 ⚠️ 참고)
2. **GitHub 로그인**: 브라우저에서 직접 로그인해요.
   ```bash
   gh auth login
   ```
3. **GitHub에 올리기** (비공개 저장소 예시)
   ```bash
   gh repo create --private --source=. --push
   ```

---

## 자주 쓰는 Git 명령어

| 명령어 | 하는 일 |
|---|---|
| `git status` | 바뀐 파일 확인 |
| `git add 파일` / `git add -A` | 커밋할 파일 담기 (전체는 `-A`) |
| `git commit -m "메시지"` | 담은 파일을 하나의 버전으로 저장 |
| `git log --oneline` | 커밋 기록 한 줄씩 보기 |
| `git diff` | 아직 담지 않은 변경 내용 보기 |
| `git push` | GitHub에 올리기 (원격 저장소 연결 후) |
