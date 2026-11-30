# SAYU

선생님의 생각에서 시작하는 수업 설계 — SAYU 앱의 배포 사이트입니다.

사이트: https://donkey-haw.github.io/SAYU-app/

- 이 저장소는 SAYU 앱 저장소의 `site/` 폴더에서 `publish.py`로 올립니다. 여기서 직접 고치지 않습니다.
- `src/pages/*.html`을 고치고 `python3 build.py`로 `public/`을 만듭니다. 판 정보는 `data/releases.json` 한 곳에 적으며, 내려받기 단추·업데이트 기록·앱의 업데이트 확인(`public/updates/latest.json`)·옛 Mac 앱의 업데이트 알림(`public/updates/appcast.xml`)이 여기서 만들어집니다.
- 설치 파일은 이 저장소의 Releases에 올립니다. `main`에 올리면 GitHub Actions가 `public/`을 GitHub Pages로 배포합니다.

문의: jonyeock@gmail.com
