# 잇답

Instagram 댓글을 확인하고 답글과 답방을 관리하는 Vue 3 앱입니다.

모바일에서는 홈·댓글·기록 하단 메뉴를 사용합니다. 댓글 목록에서 항목을
선택하면 상세 화면에서 답글을 작성하고, 같은 화면 아래에서 답방 추천 댓글을
만들고 복사할 수 있습니다. 답방 댓글은 Instagram에서 직접 등록합니다.
AI 답글은 내 게시글에 달린 상대방 댓글을 답변 대상으로 삼고, 내 게시글은
맥락으로만 참고합니다. 답방 댓글은 상대방 게시글을 대상으로 별도로 생성합니다.
AI 생성 결과는 정확성을 보장하지 않으므로 등록하거나 복사하기 전에 확인하세요.
연결된 계정 이름은 계정 연결 또는 댓글 업데이트 시 확인합니다. 기존 사용자는
한 번 댓글을 업데이트하면 본인 계정이 표시되고 답방 대상을 구분할 수 있습니다.
현재 댓글·답방 기록은 계정별로 분리되지 않으므로 한 브라우저에서는 한 계정만
사용하세요. 계정을 바꾸기 전에 기록을 백업하고 별도 브라우저 프로필을 사용하세요.
연결 화면과 설정에서 5단계 계정 연결 가이드를 열 수 있습니다. 가이드는
초기 안내이며 실제 다른 계정에서 전체 발급·연결 과정의 검증이 필요합니다.
가이드의 Muse 안내 문구에는 직접 열 수 있는 가이드 링크가 포함됩니다.
로그인과 토큰 발급은 AI가 접근할 수 없는 브라우저에서 직접 진행하세요.

## 실행

Node.js 20.19 이상의 20.x 버전 또는 22.12 이상이 필요합니다.

```powershell
npm ci
npm run dev
```

개발 서버 주소는 터미널에 표시됩니다. 기존 `dako-social-v1` 및
`dako-device-credentials-v1` 브라우저 저장소 키는 유지됩니다.
Vite 개발 서버에서는 스타일 핫 리로드를 위해 CSP의 스타일 제한을 완화하며,
프로덕션 빌드에는 적용하지 않습니다.
같은 출처(origin)에서 실행할 때 기존 데이터가 그대로 보입니다.
호스트, 포트 또는 경로가 바뀌면 브라우저 저장소가 분리될 수 있으므로
이전 화면의 **기록 백업**을 먼저 사용하세요. 현재 백업 자동 복원 기능은 없습니다.

## 빌드와 테스트

```powershell
npm test
npm run build
npm run preview
```

배포에는 `dist` 폴더의 내용을 사용합니다. 기존 API 테스트 화면도
`dako-api-test.html`로 포함됩니다. 서비스워커는 HTTPS에서 등록됩니다.
오프라인 캐시는 앱 화면용이며 Instagram과 Gemini 요청은 네트워크가 필요합니다.

### GitHub Pages 배포

GitHub 저장소의 **Settings → Pages → Build and deployment → Source**를
**GitHub Actions**로 설정하세요. `main` 브랜치에 변경사항을 푸시하면
GitHub Actions가 테스트와 Vite 빌드를 실행한 뒤 `dist`를 배포합니다.
`main` 브랜치의 원본 파일을 그대로 배포하면 Vite 앱이 실행되지 않습니다.
배포 상태는 저장소의 **Actions → Deploy GitHub Pages**에서 확인할 수 있습니다.

Meta 토큰과 Gemini 키는 브라우저에서 직접 API에 사용됩니다. 선택적으로
이 기기에 저장할 수 있지만 암호화된 비밀번호 보관함은 아닙니다.

## 브라우저 검증

Playwright의 Python 패키지와 Chromium이 설치된 환경에서, 별도 터미널에
`npm run preview -- --host 127.0.0.1 --port 4173 --strictPort`를 실행한 뒤
다음 명령으로 주요 화면 흐름과 오프라인 재시작을 확인합니다.

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests\browser-smoke.py
python tests\pages-smoke.py
```

테스트는 가상 계정과 모의 API 응답을 사용하며 실제 댓글을 등록하지 않습니다.
`pages-smoke.py`는 빌드 후 GitHub Pages 하위 경로에서 정적 자산과 오프라인 동작을 검사합니다.
