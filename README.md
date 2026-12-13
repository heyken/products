# GitHub Pages 쿠팡 파트너스 블로그

무료 정적 블로그 + 원커맨드 발행 파이프라인입니다.

## 폴더 구조
- `content/posts/` : 마크다운 블로그 글 (`.md`)
- `content/images/` : 블로그에 넣을 제품 사진 파일
- `scripts/build.py` : `content/`를 읽어 `docs/`에 정적 웹사이트 생성
- `scripts/publish.sh` : 빌드 후 Git 커밋 및 `git push` 자동 실행
- `docs/` : GitHub Pages에 실제로 배포되는 결과물 (`main` 브랜치의 `/docs` 폴더)
- `site.json` : 블로그 제목, 설명, 쿠팡 파트너스 대가성 문구 설정

---

## GitHub Pages 최초 연결 방법 (1회만)

1. [GitHub](https://github.com/new)에서 새 저장소 생성 (예: `blog` 또는 `아이디.github.io`, **Public** 선택)
2. 터미널에서 원격 저장소 연결 후 첫 푸시:
   ```bash
   git remote add origin https://github.com/내아이디/저장소이름.git
   git push -u origin main
   ```
3. GitHub 저장소 페이지 → **Settings → Pages** 이동
   - **Source:** `Deploy from a branch`
   - **Branch:** `main` / **`/docs`** 선택 → **Save**
4. 1~2분 뒤 상단에 뜨는 주소(`https://내아이디.github.io/저장소이름/`)로 접속 확인!
5. `site.json`의 `"base_url"`에 위 주소를 넣고 다시 `./scripts/publish.sh`를 실행하면 `sitemap.xml`까지 자동 생성됩니다.
6. 마지막으로 **쿠팡 파트너스 `[내 정보 관리] → [웹사이트 목록]`**에 이 GitHub Pages 주소를 추가 등록하세요.

---

## 새 글 발행 방법
1. `content/posts/`에 새 `.md` 파일 작성 (이미지 파일은 `content/images/`에 저장)
2. 아래 명령어 한 줄 실행:
   ```bash
   ./scripts/publish.sh "새 글 제목"
   ```
3. 자동으로 빌드(`docs/`) + 커밋 + 푸시되어 10~30초 안에 웹사이트에 반영됩니다.

> ⚠️ 주의: 이 저장소는 GitHub Pages 무료 플랜용 `Public` 저장소이므로, 추후 쿠팡 파트너스 API 키(`Access Key`, `Secret Key`)는 절대 커밋하지 말고 `.env` 파일(이미 `.gitignore` 등록됨)에만 보관하세요.
