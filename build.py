#!/usr/bin/env python3
"""Build the SAYU site: site/src/pages/*.html → site/public/*.html.

Each page starts with a JSON header in an HTML comment:
    <!--{"title": "...", "description": "...", "nav": "download"}-->
The layout adds <head>, the navigation and the footer. `{{icon:name}}` inserts
an inline SVG icon (one stroke family, drawn for this site).

The releases come from one source, site/data/releases.json (docs/배포-사이트-계획.md, W1):
- public/assets/release.js      the download buttons (newest release per platform)
- `{{releases}}` in a page       the changelog entries of the new app (app "tauri")
- public/updates/latest.json    what the new app reads to say a newer version is out
- public/updates/updater.json   what its updater reads to install it: each platform's signed file
                                (a file with `signature`; Mac's is the role "update" .app.tar.gz)
- public/updates/appcast.xml    the old Mac app's Sparkle feed (src/updates/appcast-swift.xml,
                                its signed items unchanged) with, once the new app is out, an
                                informational item that points its users to the download page
The build checks the release data and every link between the pages, and stops on a fault.
Publish with site/publish.py.
"""
import hashlib
import html
import json
from email.utils import format_datetime
from datetime import datetime, timezone
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
SRC = ROOT / 'src/pages'
OUT = ROOT / 'public'
DATA = ROOT / 'data/releases.json'
# The old Mac app's Sparkle feeds, their signed items as published: 0.12.x reads
# updates/appcast.xml, the 0.11.x alpha the site's root appcast.xml.
FEEDS = {'updates/appcast.xml': ROOT / 'src/updates/appcast-swift.xml', 'appcast.xml': ROOT / 'src/updates/appcast-alpha.xml'}
EMAIL = 'jonyeock@gmail.com'
SITE_URL = 'https://donkey-haw.github.io/SAYU-app/'

ICONS = {
    'download': '<path d="M10 3.5v9M6 9l4 4 4-4M4 16.5h12"/>',
    'chevron': '<path d="M7.5 4.5 13 10l-5.5 5.5"/>',
    'mac': '<rect x="2.5" y="3.5" width="15" height="10" rx="1.6"/><path d="M7 16.5h6M10 13.5v3"/>',
    'nostudent': '<circle cx="10" cy="7" r="3"/><path d="M4 17c1.2-3.2 3.4-4.8 6-4.8s4.8 1.6 6 4.8"/><path d="M3 3l14 14"/>',
    'shield': '<path d="M10 2.8 16 5v4.6c0 3.6-2.5 6.3-6 7.6-3.5-1.3-6-4-6-7.6V5z"/><path d="m7.4 10 1.8 1.8 3.6-3.6"/>',
    'key': '<circle cx="7" cy="12.5" r="3.5"/><path d="M9.5 10 16 3.5M13.5 6l2 2"/>',
    'mail': '<rect x="2.5" y="4.5" width="15" height="11" rx="1.6"/><path d="m3 5.5 7 5.5 7-5.5"/>',
    'chat': '<path d="M3.5 5.5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H9l-3.5 3v-3h0a2 2 0 0 1-2-2z"/>',
    'undo': '<path d="M5 8h7a4 4 0 0 1 0 8H8"/><path d="M8 5 5 8l3 3"/>',
    'sparkle': '<path d="M10 2.5c.6 3.7 2.8 5.9 6.5 6.5-3.7.6-5.9 2.8-6.5 6.5-.6-3.7-2.8-5.9-6.5-6.5 3.7-.6 5.9-2.8 6.5-6.5z"/>',
    'doc': '<path d="M5.5 2.5h6l3.5 3.5v11a.9.9 0 0 1-.9.9H5.5a.9.9 0 0 1-.9-.9V3.4a.9.9 0 0 1 .9-.9z"/><path d="M11.5 2.5V6h3.5M7.5 10h5M7.5 13h5"/>',
    'sidebar': '<rect x="2.5" y="3.5" width="15" height="13" rx="1.6"/><path d="M7.5 3.5v13"/>',
    'gear': '<circle cx="10" cy="10" r="2.6"/><path d="M10 2.5v2M10 15.5v2M2.5 10h2M15.5 10h2M4.7 4.7l1.4 1.4M13.9 13.9l1.4 1.4M4.7 15.3l1.4-1.4M13.9 6.1l1.4-1.4"/>',
    'paperclip': '<path d="M14.5 9.5 9 15a3.5 3.5 0 0 1-5-5l6-6a2.3 2.3 0 0 1 3.3 3.3l-6 6a1.1 1.1 0 0 1-1.6-1.6L11 6.5"/>',
    'up': '<path d="M10 16V4M5.5 8.5 10 4l4.5 4.5"/>',
    'folder': '<path d="M2.5 5.5A1.5 1.5 0 0 1 4 4h4.2l1.8 2H16a1.5 1.5 0 0 1 1.5 1.5V15a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 15z"/><path d="M2.5 8.5h15"/>',
    'bulb': '<path d="M7.2 13.2c0-1.4-2.2-2.6-2.2-5.4a5 5 0 0 1 10 0c0 2.8-2.2 4-2.2 5.4"/><path d="M7.6 15.5h4.8M8.4 17.8h3.2"/>',
    'board': '<rect x="2.5" y="3.5" width="15" height="13" rx="1.6"/><path d="M2.5 7h15M6.25 7v9.5M10 7v9.5M13.75 7v9.5"/>',
    'sliders': '<path d="M3.5 6h7M14.5 6h2M3.5 14h2M9.5 14h7"/><circle cx="12.5" cy="6" r="2"/><circle cx="7.5" cy="14" r="2"/>',
    'check': '<circle cx="10" cy="10" r="7.5"/><path d="m6.8 10.2 2.2 2.2 4.2-4.4"/>',
    'arrow': '<path d="M4 10h12M11.5 5.5 16 10l-4.5 4.5"/>',
    'book': '<path d="M10 5.5c-1.6-1.3-3.8-2-6.5-2v11c2.7 0 4.9.7 6.5 2 1.6-1.3 3.8-2 6.5-2v-11c-2.7 0-4.9.7-6.5 2z"/><path d="M10 5.5v11"/>',
}


def icon(name, size=20, cls='icon'):
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 20 20" fill="none" stroke="currentColor" '
            f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


# Section links of the intro page, then the reading pages.
SECTIONS = [('features', '주요 기능'), ('flow', '이용 과정'), ('screens', '실제 화면'), ('examples', '활용 예시')]
PAGES = [('guide', 'guide.html', '사용 설명서'), ('faq', 'faq.html', '자주 묻는 질문'), ('pilot', 'pilot.html', '시험 배포 참여')]
# The report form (문의·신고). Empty: the support page offers mail only.
FORM_URL = ''

LAYOUT = '''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{site}assets/img/og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#ffffff">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="favicon-32.png" sizes="32x32">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="assets/site.css?v={css_v}">
<script src="assets/release.js?v={release_v}" defer></script>
<script src="assets/site.js?v={js_v}" defer></script>
</head>
<body class="page-{nav}">
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="nav" id="nav">
  <div class="nav-in">
    <a class="brand" href="./" aria-label="SAYU 처음으로"><img src="assets/img/sayu-mark.svg" alt="" width="26" height="22">SAYU</a>
    <nav class="nav-links" aria-label="소개 페이지 구역">{sections}</nav>
    <nav class="nav-pages" aria-label="사이트">{pages}</nav>
    <a class="btn btn-small" href="download.html">{download}무료로 내려받기</a>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <div class="foot-in">
    <div class="foot-brand"><a class="brand" href="./"><img src="assets/img/sayu-mark.svg" alt="" width="22" height="19">SAYU</a>
      <p>선생님의 생각에서 시작하는 수업 설계. Mac·Windows 시험 배포판.</p></div>
    <nav class="foot-cols" aria-label="바닥글">
      <div><h2>SAYU</h2><a href="./">소개</a><a href="download.html">내려받기</a><a href="changelog.html">업데이트 기록</a><a href="known-issues.html">알려진 문제</a></div>
      <div><h2>도움</h2><a href="guide.html">사용 설명서</a><a href="faq.html">자주 묻는 질문</a><a href="support.html">문의·문제 알리기</a><a href="pilot.html">시험 배포 참여</a></div>
      <div><h2>정책</h2><a href="privacy.html">개인정보 처리방침</a><a href="terms.html">이용 조건</a><a href="notices.html">오픈소스 고지</a><a href="about.html">만든 사람과 저작권</a></div>
    </nav>
  </div>
  <div class="foot-legal">
    <span>© 2026 임종혁</span>
    <span>Apple, Mac, iPad, Numbers는 Apple Inc.의, Windows는 Microsoft Corporation의 상표입니다. ChatGPT와 Codex는 OpenAI의, Claude와 Claude Code는 Anthropic의 상표입니다. SAYU는 이들 회사와 관련이 없으며, 이들 회사가 SAYU를 만들거나 보증하지 않습니다.</span>
  </div>
</footer>
</body>
</html>
'''


def version(path):
    # Content hash in the URL so browsers fetch a changed file at once
    # (GitHub Pages lets them cache assets for 10 minutes).
    return hashlib.sha256((OUT / path).read_bytes()).hexdigest()[:10]


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    data = load_releases()
    write_release_outputs(data)
    css_v, js_v, release_v = version('assets/site.css'), version('assets/site.js'), version('assets/release.js')
    entries = changelog_entries(data)
    # A page removed or renamed in src/pages goes from public/ too (else links to it would pass).
    for stale in OUT.glob('*.html'):
        if not (SRC / stale.name).exists():
            stale.unlink()
    current = ' aria-current="page"'
    for page in sorted(SRC.glob('*.html')):
        text = page.read_text(encoding='utf-8')
        header = re.match(r'<!--(\{.*?\})-->\r?\n', text, re.S)
        if not header:
            fail(f'{page.name}: 첫 줄에 <!--{{"title": ...}}--> 머리가 없습니다.')
        meta = json.loads(header.group(1))
        body = text[header.end():]
        body = re.sub(r'\{\{icon:(\w+)(?::(\d+))?\}\}', lambda m: icon(m.group(1), int(m.group(2) or 20)), body)
        body = body.replace('{{email}}', EMAIL).replace('{{releases}}', entries)
        body = re.sub(r'<!--form-->(.*?)<!--/form-->', lambda m: m.group(1).replace('{{form}}', FORM_URL) if FORM_URL else '', body, flags=re.S)
        here = meta.get('nav')
        prefix = '' if page.stem == 'index' else './'
        sections = ''.join(f'<a href="{prefix}#{key}">{label}</a>' for key, label in SECTIONS)
        pages = ''.join(f'<a href="{href}"{current if key == here else ""}>{label}</a>' for key, href, label in PAGES)
        url = SITE_URL + ('' if page.stem == 'index' else page.name)
        page_html = LAYOUT.format(css_v=css_v, js_v=js_v, release_v=release_v, site=SITE_URL, url=url, title=html.escape(meta['title']), description=html.escape(meta['description']), nav=meta.get('nav', page.stem), sections=sections, pages=pages, download=icon('download', 16), body=body, email=EMAIL)
        if page.stem == '404':
            # Served for any missing path, also deep ones: the links resolve from the site's root.
            page_html = page_html.replace('<head>\n', f'<head>\n<base href="{SITE_URL}">\n', 1)
        (OUT / page.name).write_text(page_html, encoding='utf-8')
        print('built', page.name)
    write_crawl_files()
    check_links()


def write_crawl_files():
    pages = sorted(p.stem for p in SRC.glob('*.html') if p.stem != '404')
    urls = ''.join(f'  <url><loc>{SITE_URL}{"" if p == "index" else p + ".html"}</loc></url>\n' for p in pages)
    # No robots.txt: under donkey-haw.github.io/SAYU-app/ crawlers would not read it (only the
    # host's root counts); the sitemap can be given to a search console directly.
    (OUT / 'sitemap.xml').write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', encoding='utf-8')


# ---- Releases ---------------------------------------------------------------------------

PLATFORMS = {'mac': 'macOS (Apple Silicon)', 'windows': 'Windows (x64)'}
# The updater's names for them (Tauri's updater: <os>-<arch>).
UPDATER_TARGETS = {'mac': 'darwin-aarch64', 'windows': 'windows-x86_64'}


def fail(message):
    sys.exit(f'build.py: {message}')


def parse_version(text):
    if not re.fullmatch(r'\d+\.\d+\.\d+', text):
        fail(f'판 번호 {text!r}는 0.15.0 같은 꼴이어야 합니다.')
    return tuple(int(p) for p in text.split('.'))


def load_releases():
    """releases.json, checked: newest first, one entry per version, each file complete."""
    data = json.loads(DATA.read_text(encoding='utf-8'))
    releases = data['releases']
    versions = [parse_version(r['version']) for r in releases]
    if versions != sorted(versions, reverse=True) or len(set(versions)) != len(versions):
        fail('releases.json의 판은 새 판부터 한 번씩만 적어야 합니다.')
    for r in releases:
        where = f"releases.json {r['version']}"
        datetime.strptime(r['date'], '%Y-%m-%d')
        if r.get('app') not in ('tauri', 'swift') or r.get('channel') not in ('stable', 'test'):
            fail(f'{where}: app은 tauri/swift, channel은 stable/test여야 합니다.')
        if r['app'] == 'tauri' and (not r.get('title') or not r.get('changes')):
            fail(f'{where}: 새 앱의 판에는 title과 changes(소제목별 목록)가 있어야 합니다.')
        if r['app'] == 'tauri' and r['channel'] == 'stable' and not r.get('files'):
            # latest.json and the old app's notice would announce a version nobody can download.
            fail(f'{where}: 사이트에 올리는 판(stable)에는 설치 파일(files)이 있어야 합니다.')
        for f in r.get('files', []):
            if f.get('platform') not in PLATFORMS:
                fail(f"{where}: platform은 {'/'.join(PLATFORMS)} 중 하나여야 합니다.")
            if not re.fullmatch(r'[0-9a-f]{64}', f.get('sha256', '')) or not isinstance(f.get('size'), int) or f['size'] <= 0:
                fail(f"{where}: {f.get('name')}의 size·sha256이 없거나 잘못됐습니다.")
            if not f.get('name') or '/' in f['name']:
                fail(f'{where}: 파일 이름이 잘못됐습니다.')
            if f.get('role', 'download') not in ('download', 'update'):
                fail(f"{where}: {f['name']}의 role은 download(내려받기 단추)나 update(앱 안 업데이트 전용)여야 합니다.")
            if f.get('role') == 'update' and 'signature' not in f:
                fail(f"{where}: 업데이트 전용 파일 {f['name']}에는 signature가 있어야 합니다.")
            if 'signature' in f and not valid_signature(f['signature']):
                fail(f"{where}: {f['name']}의 signature가 업데이트 서명(scripts/sign_update.py의 .sig 내용)이 아닙니다.")
            # Only what the app's updater can install: Mac's app archive, Windows' installer.
            installable = {'mac': ('.app.tar.gz',), 'windows': ('-setup.exe', '.msi')}.get(f['platform'], ())
            if 'signature' in f and not f['name'].endswith(installable):
                fail(f"{where}: {f['name']}에는 signature를 둘 수 없습니다. 앱 안 업데이트는 Mac은 .app.tar.gz, Windows는 설치 파일(-setup.exe·.msi)만 설치합니다.")
        signed = [f['platform'] for f in r.get('files', []) if 'signature' in f]
        if len(signed) != len(set(signed)):
            fail(f'{where}: 한 플랫폼에 서명된 업데이트 파일은 하나여야 합니다.')
    return data


def valid_signature(text):
    """A .sig as scripts/sign_update.py writes it: base64 of a minisign signature."""
    import base64, binascii
    try:
        decoded = base64.b64decode(text, validate=True).decode('utf-8')
    except (binascii.Error, UnicodeDecodeError):
        return False
    return decoded.startswith('untrusted comment:') and 'trusted comment:' in decoded


def file_url(data, release, f):
    return f"https://github.com/{data['repository']}/releases/download/v{release['version']}/{f['name']}"


def megabytes(size):
    return f'{round(size / 1_000_000)}MB'


def date_label(text):
    d = datetime.strptime(text, '%Y-%m-%d')
    return f'{d.year}년 {d.month}월 {d.day}일'


def stable(data):
    return [r for r in data['releases'] if r['channel'] == 'stable']


def write_release_outputs(data):
    # Download buttons: the newest stable release that has a file for each platform.
    downloads = {}
    for platform in PLATFORMS:
        for r in stable(data):
            f = next((f for f in r.get('files', []) if f['platform'] == platform and f.get('role', 'download') == 'download'), None)
            if f:
                label = f"{r['version']}{' 체험판' if r['app'] == 'swift' else ''}"
                downloads[platform] = {'url': file_url(data, r, f), 'version': label, 'date': r['date'],
                                       'size': megabytes(f['size']), 'sha256': f['sha256'], 'name': PLATFORMS[platform]}
                break
    (OUT / 'assets').mkdir(parents=True, exist_ok=True)
    (OUT / 'assets/release.js').write_text(
        '// Made by site/build.py from site/data/releases.json. Do not edit.\n'
        f'window.SAYU_RELEASE = {json.dumps(downloads, ensure_ascii=False, indent=2)};\n', encoding='utf-8')
    # The new app's update check.
    updates = OUT / 'updates'
    updates.mkdir(parents=True, exist_ok=True)
    latest = next((r for r in stable(data) if r['app'] == 'tauri'), None)
    if latest:
        (updates / 'latest.json').write_text(json.dumps({
            'version': latest['version'], 'date': latest['date'], 'title': latest['title'],
            'notes': data['site'] + 'changelog.html#v' + latest['version'].replace('.', '-'),
            'download': data['site'] + 'download.html',
            # The download buttons' files only (an update-only archive is not an installer).
            'files': {f['platform']: {'url': file_url(data, latest, f), 'size': f['size'], 'sha256': f['sha256']}
                      for f in latest.get('files', []) if f.get('role', 'download') == 'download'},
        }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        (updates / 'latest.json').unlink(missing_ok=True)
    # The installed app's updater (자동 업데이트): the newest version's signed file per platform.
    signed = [f for f in (latest or {}).get('files', []) if 'signature' in f]
    if signed:
        (updates / 'updater.json').write_text(json.dumps({
            'version': latest['version'],
            'notes': latest['title'],
            'pub_date': f"{latest['date']}T00:00:00Z",
            'platforms': {UPDATER_TARGETS[f['platform']]: {'signature': f['signature'], 'url': file_url(data, latest, f)} for f in signed},
        }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        (updates / 'updater.json').unlink(missing_ok=True)
    for published, source in FEEDS.items():
        (OUT / published).write_text(swift_feed(data, latest, source), encoding='utf-8')


def changes_html(release, level='h3'):
    parts = []
    for heading, items in release['changes'].items():
        parts.append(f'<{level}>{html.escape(heading)}</{level}>')
        parts.append('<ul>' + ''.join(f'<li>{html.escape(i)}</li>' for i in items) + '</ul>')
    return '\n      '.join(parts)


def changelog_entries(data):
    sections = []
    for r in stable(data):
        if r['app'] != 'tauri':
            continue
        anchor = 'v' + r['version'].replace('.', '-')
        sections.append(f'''<section id="{anchor}">
      <h2>{r['version']}</h2>
      <p><time datetime="{r['date']}">{date_label(r['date'])}</time> · {html.escape(r['title'])}</p>
      {changes_html(r)}
    </section>''')
    return '\n    '.join(sections)


def swift_feed(data, latest, source):
    """One of the old Mac app's feeds. With the new app out, one informational item first:
    Sparkle shows the notes and a button to the download page, and installs nothing (another
    identifier and signature; the teacher installs the new app over it)."""
    feed = source.read_text(encoding='utf-8')
    if not latest:
        return feed
    major, minor, patch = parse_version(latest['version'])
    when = datetime.strptime(latest['date'], '%Y-%m-%d').replace(hour=9, tzinfo=timezone.utc)
    # The same look as the feed's own notes (their <style>: dark mode, the system font).
    style = re.search(r'<!\[CDATA\[(<style>.*?</style>)', feed, re.S)
    notes = ((style.group(1) if style else '')
             + f'<p class="date"><time datetime="{latest["date"]}">{date_label(latest["date"])}</time> · {html.escape(latest["title"])}</p>'
             f'<p>새 SAYU가 나왔습니다({latest["version"]}). 이 앱 안에서는 바로 설치되지 않습니다. '
             '내려받기 페이지에서 새 SAYU를 받아 응용 프로그램 폴더에 덮어 설치해 주세요. '
             '처음 열 때 이 앱의 작업 공간을 가져올 수 있고, 이 앱의 기록은 그대로 남습니다.</p>'
             + changes_html(latest))
    item = f'''    <item>
      <title>SAYU {latest['version']}</title>
      <pubDate>{format_datetime(when)}</pubDate>
      <sparkle:version>{major * 10000 + minor * 100 + patch}</sparkle:version>
      <sparkle:shortVersionString>{latest['version']}</sparkle:shortVersionString>
      <sparkle:minimumSystemVersion>14.0</sparkle:minimumSystemVersion>
      <sparkle:informationalUpdate></sparkle:informationalUpdate>
      <link>{data['site']}download.html#from-old-app</link>
      <description><![CDATA[{notes}]]></description>
    </item>
'''
    marker = re.search(r'^\s*<language>ko</language>\r?\n', feed, re.M)
    if not marker:
        fail(f'{source.name}에서 <language> 줄을 찾지 못했습니다.')
    return feed[:marker.end()] + item + feed[marker.end():]


# ---- Links ------------------------------------------------------------------------------

def check_links():
    """Every href between the pages points at a page that exists and an id on it."""
    pages = {p.name: p.read_text(encoding='utf-8') for p in OUT.glob('*.html')}
    ids = {name: set(re.findall(r'\sid="([^"]+)"', text)) for name, text in pages.items()}
    faults = []
    for name, text in pages.items():
        for href in re.findall(r'href="([^"]+)"', text):
            if re.match(r'(https?:|mailto:|data:)', href) or href.startswith('assets/') or href.endswith(('.svg', '.png', '.xml', '.json', '.css')):
                continue
            target, _, anchor = href.partition('#')
            if target in ('./', '.') or target.startswith('./'):
                target = target[2:] or 'index.html'  # "./" and "./#flow": the first page
            target = target or name
            if target not in pages:
                faults.append(f'{name}: {href} (페이지 없음)')
            elif anchor and anchor not in ids[target]:
                faults.append(f'{name}: {href} (#{anchor} 없음)')
    if faults:
        fail('깨진 링크:\n  ' + '\n  '.join(faults))
    print('links ok', sum(len(re.findall(r'href=', t)) for t in pages.values()))


if __name__ == '__main__':
    build()
