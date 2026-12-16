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
import urllib.parse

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


# The maker's name on the English pages, as the teacher writes it (2026-12-09).
MAKER_EN = 'LIM JONG HYEOK'

# The site's words per language (docs/배포-사이트-계획.md, W6-b): Korean at the site's root,
# English under en/. Each page in one language links to the same page in the other.
LANGS = ('ko', 'en')
WORDS = {
    'ko': {
        'sections': [('features', '주요 기능'), ('flow', '이용 과정'), ('screens', '실제 화면'), ('examples', '활용 예시')],
        'pages': [('guide', 'guide.html', '사용 설명서'), ('faq', 'faq.html', '자주 묻는 질문'), ('pilot', 'pilot.html', '시험 배포 참여')],
        'skip': '본문으로 건너뛰기', 'home': 'SAYU 처음으로', 'nav_sections': '소개 페이지 구역', 'nav_site': '사이트',
        'download': '무료로 내려받기', 'other': 'English', 'other_label': 'English version of this page',
        'tagline': '선생님의 생각에서 시작하는 수업 설계. Mac·Windows 시험 배포판.', 'footer': '바닥글',
        'cols': [('SAYU', [('./', '소개'), ('download.html', '내려받기'), ('changelog.html', '업데이트 기록'), ('known-issues.html', '알려진 문제')]),
                 ('도움', [('guide.html', '사용 설명서'), ('faq.html', '자주 묻는 질문'), ('support.html', '문의·문제 알리기'), ('pilot.html', '시험 배포 참여')]),
                 ('정책', [('privacy.html', '개인정보 처리방침'), ('terms.html', '이용 조건'), ('notices.html', '오픈소스 고지'), ('about.html', '만든 사람과 저작권')])],
        'copyright': '© 2026 임종혁',
        'trademarks': 'Apple, Mac, iPad, Numbers는 Apple Inc.의, Windows는 Microsoft Corporation의 상표입니다. ChatGPT와 Codex는 OpenAI의, Claude와 Claude Code는 Anthropic의 상표입니다. SAYU는 이들 회사와 관련이 없으며, 이들 회사가 SAYU를 만들거나 보증하지 않습니다.',
    },
    'en': {
        'sections': [('features', 'Features'), ('flow', 'How it works'), ('screens', 'Screens'), ('examples', 'Examples')],
        'pages': [('guide', 'guide.html', 'Guide'), ('faq', 'faq.html', 'FAQ'), ('pilot', 'pilot.html', 'Try it')],
        'skip': 'Skip to content', 'home': 'SAYU home', 'nav_sections': 'Sections of the intro page', 'nav_site': 'Site',
        'download': 'Download free', 'other': '한국어', 'other_label': '이 페이지의 한국어판',
        'tagline': "Lesson design that starts from the teacher's thinking. Free trial for Mac and Windows.", 'footer': 'Footer',
        'cols': [('SAYU', [('./', 'About SAYU'), ('download.html', 'Download'), ('changelog.html', 'Release notes'), ('known-issues.html', 'Known issues')]),
                 ('Help', [('guide.html', 'Guide'), ('faq.html', 'FAQ'), ('support.html', 'Contact and report a problem'), ('pilot.html', 'Try it and tell us')]),
                 ('Policies', [('privacy.html', 'Privacy policy'), ('terms.html', 'Terms of use'), ('notices.html', 'Open source notices'), ('about.html', 'Maker and copyright')])],
        'copyright': '© 2026 ' + MAKER_EN,
        'trademarks': 'Apple, Mac, iPad and Numbers are trademarks of Apple Inc. Windows is a trademark of Microsoft Corporation. ChatGPT and Codex are trademarks of OpenAI. Claude and Claude Code are trademarks of Anthropic. SAYU is not affiliated with these companies, and they do not make or endorse SAYU.',
    },
}
# The demo videos (docs/배포-사이트-계획.md, W6-d): unlisted on YouTube, channel 동키샘.
# A page shows a local poster (assets/img/video/, en/ for English) and a play button; nothing
# goes to YouTube until the visitor presses play, then site.js puts the youtube-nocookie player
# in its place. Without the script the poster is a plain link to the video on YouTube.
# key: (seconds, {lang: (YouTube id, full title, short title)})
VIDEOS = {
    'intro': (156, {'ko': ('1MkTJopXxBo', 'SAYU 소개 — 선생님의 생각에서 시작하는 수업 설계', 'SAYU 소개'),
                    'en': ('QG1FUNw1MRs', "SAYU — Lesson design that starts from the teacher's thinking", 'About SAYU')}),
    'F01': (33, {'ko': ('8zgA_pdCJ_Y', 'SAYU 사용법 1. 시작하기', '1. 시작하기'),
                 'en': ('z3i0I1PWv60', 'SAYU how-to 1: Getting started', '1. Getting started')}),
    'F02': (75, {'ko': ('WoNI10U9vM4', 'SAYU 사용법 2. 수업 설계 인터뷰', '2. 수업 설계 인터뷰'),
                 'en': ('gDAkMjf6IMM', 'SAYU how-to 2: The lesson interview', '2. The lesson interview')}),
    'F03': (69, {'ko': ('jxnbmcIhvnQ', 'SAYU 사용법 3. 수업 보드 만들기', '3. 수업 보드 만들기'),
                 'en': ('zeVWtejXvuc', 'SAYU how-to 3: Making the lesson board', '3. Making the lesson board')}),
    'F04': (58, {'ko': ('8UrTbcImiek', 'SAYU 사용법 4. 대화로 보드 고치기', '4. 대화로 보드 고치기'),
                 'en': ('-TeV1ed9lbI', 'SAYU how-to 4: Editing the board by asking', '4. Editing the board by asking')}),
    'F05': ({'ko': 83, 'en': 76}, {'ko': ('Z_LlC70in38', 'SAYU 사용법 5. 보드 직접 편집', '5. 보드 직접 편집'),
                                   'en': ('rRFcdw2wA6g', 'SAYU how-to 5: Editing the board by hand', '5. Editing the board by hand')}),
    'F06': (60, {'ko': ('nUpjDpQuI7o', 'SAYU 사용법 6. 학습지와 인쇄', '6. 학습지와 인쇄'),
                 'en': ('kOAGW_pA7T4', 'SAYU how-to 6: Worksheets and printing', '6. Worksheets and printing')}),
    'F07': (55, {'ko': ('jIfkCUBF3uc', 'SAYU 사용법 7. 평가지 만들기', '7. 평가지 만들기'),
                 'en': ('r3ihVZykth4', 'SAYU how-to 7: Assessments', '7. Assessments')}),
    'F08': (56, {'ko': ('i-_p6plZ5oY', 'SAYU 사용법 8. 보드에 자료 붙이기', '8. 보드에 자료 붙이기'),
                 'en': ('DjlvKQ_METc', 'SAYU how-to 8: Adding your materials', '8. Adding your materials')}),
    'F09': (63, {'ko': ('N2IEafQGiHM', 'SAYU 사용법 9. 자료실', '9. 자료실'),
                 'en': ('vuT_z1_n-cg', 'SAYU how-to 9: The Library', '9. The Library')}),
    'F10': (45, {'ko': ('5hthc8civEQ', 'SAYU 사용법 10. 웹 자료 조사와 출처', '10. 웹 자료 조사와 출처'),
                 'en': ('v6bW20-Q4aQ', 'SAYU how-to 10: Web research', '10. Web research')}),
    'F11': (71, {'ko': ('DVFUrvJ90K0', 'SAYU 사용법 11. 나의 수업 설정', '11. 나의 수업 설정'),
                 'en': ('-raK_OaeX4w', 'SAYU how-to 11: My teaching preferences', '11. My teaching preferences')}),
    'F12': (31, {'ko': ('NZWRVpg05nQ', 'SAYU 사용법 12. AI 고르기와 사용량', '12. AI 고르기와 사용량'),
                 'en': ('IP0KsZT5Jm8', 'SAYU how-to 12: Choosing the AI', '12. Choosing the AI')}),
    'F13': (40, {'ko': ('1rCSvIjWE_c', 'SAYU 사용법 13. 보관·백업·준비 상태', '13. 보관·백업·준비 상태'),
                 'en': ('PapeSGKtLf4', 'SAYU how-to 13: Archive, backup and readiness', '13. Archive, backup and readiness')}),
}
PLAYLISTS = {'ko': 'PLJCPT8No1LhQ', 'en': 'PLBMlY3XPP1Dw'}
VIDEO_WORDS = {
    'ko': {'play': '영상 재생', 'minutes': '{m}분 {s}초', 'playlist': 'YouTube 재생목록에서 보기',
           'note': '재생을 누르면 그때 YouTube(개인정보 보호 강화 모드)에서 영상을 불러옵니다. 누르기 전에는 YouTube에 아무것도 보내지 않습니다.'},
    'en': {'play': 'Play video', 'minutes': '{m} min {s} s', 'playlist': 'Watch the playlist on YouTube',
           'note': "The video loads from YouTube (privacy-enhanced mode) only when you press play. Nothing is sent to YouTube before that."},
}
PLAY_SVG = ('<svg width="22" height="22" viewBox="0 0 20 20" aria-hidden="true">'
            '<path d="M6.5 4.2v11.6a.6.6 0 0 0 .9.5l9-5.8a.6.6 0 0 0 0-1L7.4 3.7a.6.6 0 0 0-.9.5z" fill="currentColor"/></svg>')


def video_card(key, lang, size='small'):
    """One video: poster + play button, a link to YouTube until site.js takes over."""
    seconds, by_lang = VIDEOS[key]
    if isinstance(seconds, dict):
        seconds = seconds[lang]
    vid, title, short = by_lang[lang]
    w = VIDEO_WORDS[lang]
    root = '../' if lang == 'en' else ''
    poster = f'{root}assets/img/video/{"en/" if lang == "en" else ""}{key}.webp'
    width, height = (1280, 720) if key == 'intro' else (640, 360)
    length = w['minutes'].format(m=seconds // 60, s=seconds % 60)
    clock = f'{seconds // 60}:{seconds % 60:02d}'
    label = html.escape(f'{w["play"]}: {title} ({length}, YouTube)', quote=True)
    return (f'<figure class="video video-{size}">'
            f'<a class="video-poster" href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener" '
            f'data-video="{vid}" data-title="{html.escape(title, quote=True)}" aria-label="{label}">'
            f'<img src="{poster}" width="{width}" height="{height}" loading="lazy" alt="">'
            f'<span class="video-play">{PLAY_SVG}</span><span class="video-time">{clock}</span></a>'
            f'<figcaption>{html.escape(short)}</figcaption></figure>')


def video_list(lang):
    """The how-to videos, all in order, with the playlist link and the privacy line."""
    w = VIDEO_WORDS[lang]
    cards = ''.join(video_card(k, lang) for k in VIDEOS if k != 'intro')
    return (f'<div class="videos">{cards}</div>'
            f'<p class="video-note"><a href="https://www.youtube.com/playlist?list={PLAYLISTS[lang]}" target="_blank" rel="noopener">{w["playlist"]}</a> · {w["note"]}</p>')


def videos_html(body, lang):
    """{{video:intro}} the intro, large; {{video:F03,F04}} a row of how-to videos; {{video_list}} all
    how-tos with the playlist link and the privacy line; {{video_note}} the privacy line alone."""
    def row(m):
        keys = m.group(1).split(',')
        unknown = [k for k in keys if k not in VIDEOS]
        if unknown:
            fail(f'모르는 영상: {unknown}. build.py의 VIDEOS에 있는 것만 씁니다.')
        if keys == ['intro']:
            return video_card('intro', lang, 'large')
        return '<div class="videos in-section">' + ''.join(video_card(k, lang) for k in keys) + '</div>'
    body = body.replace('{{video_list}}', video_list(lang))
    body = body.replace('{{video_note}}', f'<p class="video-note">{VIDEO_WORDS[lang]["note"]}</p>')
    return re.sub(r'\{\{video:([\w,]+)\}\}', row, body)


# The report form (문의·신고). Empty: the support page offers mail only.
FORM_URL = ''

LAYOUT = '''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{base}<title>{title}</title>
<meta name="description" content="{description}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{site}assets/img/og.png">
<meta property="og:locale" content="{og_locale}">
<meta name="twitter:card" content="summary_large_image">
{canonical}{alternates}<meta name="theme-color" content="#ffffff">
<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
<link rel="icon" href="{root}favicon-32.png" sizes="32x32">
<link rel="apple-touch-icon" href="{root}apple-touch-icon.png">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="{root}assets/site.css?v={css_v}">
<script src="{root}assets/release.js?v={release_v}" defer></script>
<script src="{root}assets/site.js?v={js_v}" defer></script>
</head>
<body class="page-{nav}">
<a class="skip" href="#main">{w[skip]}</a>
<header class="nav" id="nav">
  <div class="nav-in">
    <a class="brand" href="./" aria-label="{w[home]}"><img src="{root}assets/img/sayu-mark.svg" alt="" width="26" height="22">SAYU</a>
    <nav class="nav-links" aria-label="{w[nav_sections]}">{sections}</nav>
    <nav class="nav-pages" aria-label="{w[nav_site]}">{pages}</nav>
    <a class="nav-lang" href="{other_href}" hreflang="{other_lang}" lang="{other_lang}" title="{w[other_label]}">{w[other]}</a>
    <a class="btn btn-small" href="download.html">{download}{w[download]}</a>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <div class="foot-in">
    <div class="foot-brand"><a class="brand" href="./"><img src="{root}assets/img/sayu-mark.svg" alt="" width="22" height="19">SAYU</a>
      <p>{w[tagline]}</p></div>
    <nav class="foot-cols" aria-label="{w[footer]}">
      {cols}
    </nav>
  </div>
  <div class="foot-legal">
    <span>{w[copyright]}</span>
    <span>{w[trademarks]}</span>
  </div>
</footer>
</body>
</html>
'''


def page_url(lang, name):
    """A page's address on the site: Korean at the root, English under en/."""
    stem = '' if name == 'index.html' else name
    return SITE_URL + ('en/' if lang == 'en' else '') + stem


def version(path):
    # Content hash in the URL so browsers fetch a changed file at once
    # (GitHub Pages lets them cache assets for 10 minutes).
    return hashlib.sha256((OUT / path).read_bytes()).hexdigest()[:10]


def build():
    # 404.html is one page in both languages at the site's root (W6-c): GitHub Pages serves
    # only the root's 404.html, for every missing address, also those under en/. Checked before
    # anything in public/ changes.
    if (SRC / 'en' / NOT_FOUND).exists():
        fail('en/404.html은 두지 않습니다. 404는 루트의 404.html 하나가 두 언어로 보입니다.')
    OUT.mkdir(parents=True, exist_ok=True)
    data = load_releases()
    write_release_outputs(data)
    css_v, js_v, release_v = version('assets/site.css'), version('assets/site.js'), version('assets/release.js')
    entries = {lang: changelog_entries(data, lang) for lang in LANGS}
    # A page removed or renamed in src/pages goes from public/ too (else links to it would pass).
    for lang in LANGS:
        for stale in (OUT / LANG_DIR[lang]).glob('*.html'):
            if not (SRC / LANG_DIR[lang] / stale.name).exists():
                stale.unlink()
    for lang in LANGS:
        (OUT / LANG_DIR[lang]).mkdir(parents=True, exist_ok=True)
        names = {p.name for p in (SRC / LANG_DIR[lang]).glob('*.html')} - {NOT_FOUND}
        other = 'en' if lang == 'ko' else 'ko'
        others = {p.name for p in (SRC / LANG_DIR[other]).glob('*.html')} - {NOT_FOUND}
        if names != others:
            fail(f'한국어 쪽과 영어 쪽이 짝이 맞지 않습니다: {sorted(names ^ others)}')
        for page in sorted((SRC / LANG_DIR[lang]).glob('*.html')):
            render(page, lang, entries[lang], css_v, js_v, release_v)
    write_crawl_files()
    check_links()


# Each language's folder under src/pages and public.
LANG_DIR = {'ko': '', 'en': 'en'}
# The page GitHub Pages shows for a missing address, and the site's own path on the host.
NOT_FOUND = '404.html'
SITE_PATH = urllib.parse.urlsplit(SITE_URL).path.rstrip('/') + '/'


def absolute(page_html):
    """404.html shows at the missing address itself (such as /SAYU-app/en/x/y), so its relative
    links and files would resolve from there: they become the site's absolute paths. Links within
    the page (#main) stay. No <base>: it would send #main to the first page."""
    def fix(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r'(https?:|mailto:|data:|#|/)', url):
            return m.group(0)
        path = url[2:] if url.startswith('./') else url
        return f'{attr}="{SITE_PATH}{path}"'
    # Kinds of address this does not rewrite: the build stops rather than ship a broken one.
    if re.search(r"""\b(srcset|poster|action)=|\b(href|src)='|url\(""", page_html):
        fail(f'{NOT_FOUND}: srcset·poster·action·url()·작은따옴표 주소는 404에서 절대 경로로 바꾸지 못합니다.')
    return re.sub(r'\b(href|src)="([^"]*)"', fix, page_html)


def render(page, lang, entries, css_v, js_v, release_v):
    w = WORDS[lang]
    current = ' aria-current="page"'
    text = page.read_text(encoding='utf-8')
    header = re.match(r'<!--(\{.*?\})-->\r?\n', text, re.S)
    if not header:
        fail(f'{LANG_DIR[lang]}/{page.name}: 첫 줄에 <!--{{"title": ...}}--> 머리가 없습니다.')
    meta = json.loads(header.group(1))
    body = text[header.end():]
    body = re.sub(r'\{\{icon:(\w+)(?::(\d+))?\}\}', lambda m: icon(m.group(1), int(m.group(2) or 20)), body)
    body = body.replace('{{email}}', EMAIL).replace('{{maker_en}}', MAKER_EN)
    body = videos_html(body, lang)
    body = re.sub(r'<!--form-->(.*?)<!--/form-->', lambda m: m.group(1).replace('{{form}}', FORM_URL) if FORM_URL else '', body, flags=re.S)
    # Checked before the release notes go in: their text may hold '{{' of its own.
    if '{{' in body.replace('{{releases}}', ''):
        fail(f'{(LANG_DIR[lang] + "/") if LANG_DIR[lang] else ""}{page.name}: 바꾸지 못한 {{{{…}}}}가 남았습니다.')
    body = body.replace('{{releases}}', entries)
    here = meta.get('nav')
    prefix = '' if page.stem == 'index' else './'
    sections = ''.join(f'<a href="{prefix}#{key}">{label}</a>' for key, label in w['sections'])
    pages = ''.join(f'<a href="{href}"{current if key == here else ""}>{label}</a>' for key, href, label in w['pages'])
    cols = '\n      '.join(f'<div><h2>{head}</h2>' + ''.join(f'<a href="{href}">{label}</a>' for href, label in links) + '</div>' for head, links in w['cols'])
    other = 'en' if lang == 'ko' else 'ko'
    root = '../' if lang == 'en' else ''
    # The same page in the other language, relative to this one.
    other_href = ('en/' if lang == 'ko' else '../') + ('' if page.name == 'index.html' else page.name)
    alternates = '\n'.join([f'<link rel="alternate" hreflang="{l}" href="{page_url(l, page.name)}">' for l in LANGS]
                           + [f'<link rel="alternate" hreflang="x-default" href="{page_url("ko", page.name)}">']) + '\n'
    base = ''
    canonical = f'<link rel="canonical" href="{page_url(lang, page.name)}">\n'
    not_found = page.name == NOT_FOUND
    if not_found:
        # Not a page to find in search, and it has no other-language page: both languages are on it.
        base = '<meta name="robots" content="noindex">\n'
        alternates = canonical = ''
    page_html = LAYOUT.format(lang=lang, base=base, canonical=canonical, css_v=css_v, js_v=js_v, release_v=release_v, site=SITE_URL, url=page_url(lang, page.name),
                              title=html.escape(meta['title']), description=html.escape(meta['description']), nav=meta.get('nav', page.stem),
                              og_locale='ko_KR' if lang == 'ko' else 'en_US', alternates=alternates, root=root,
                              sections=sections, pages=pages, cols=cols, w=w, other_href=other_href, other_lang=other,
                              download=icon('download', 16), body=body)
    if not_found:
        page_html = re.sub(r'\n    <a class="nav-lang"[^\n]*', '', page_html)
        page_html = absolute(page_html)
    target = OUT / LANG_DIR[lang] / page.name
    target.write_text(page_html, encoding='utf-8')
    print('built', (LANG_DIR[lang] + '/' if LANG_DIR[lang] else '') + page.name)


def write_crawl_files():
    pages = sorted(p.name for p in SRC.glob('*.html') if p.stem != '404')
    urls = ''
    for lang in LANGS:
        for name in pages:
            # The same alternates as each page's <head>: both languages and x-default (Korean).
            links = ''.join(f'    <xhtml:link rel="alternate" hreflang="{l}" href="{page_url(l, name)}"/>\n' for l in LANGS)
            links += f'    <xhtml:link rel="alternate" hreflang="x-default" href="{page_url("ko", name)}"/>\n'
            urls += f'  <url>\n    <loc>{page_url(lang, name)}</loc>\n{links}  </url>\n'
    # No robots.txt: under donkey-haw.github.io/SAYU-app/ crawlers would not read it (only the
    # host's root counts); the sitemap can be given to a search console directly.
    (OUT / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                     '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
                                     f'{urls}</urlset>\n', encoding='utf-8')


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
        if ('title_en' in r) != ('changes_en' in r):
            fail(f'{where}: 영어는 title_en과 changes_en을 함께 적어야 합니다.')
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


def date_label(text, lang='ko'):
    d = datetime.strptime(text, '%Y-%m-%d')
    if lang == 'en':
        return f'{d.strftime("%B")} {d.day}, {d.year}'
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
                # site.js words the old Swift app's 'trial' in the page's language.
                downloads[platform] = {'url': file_url(data, r, f), 'version': r['version'], 'trial': r['app'] == 'swift', 'date': r['date'],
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
            # The English page and title (W6-b). The app reads them from 0.18.1; older apps
            # ignore fields they do not know (crates/sayu-core/src/app_update.rs).
            **({'titleEn': latest['title_en'],
                'notesEn': data['site'] + 'en/changelog.html#v' + latest['version'].replace('.', '-'),
                'downloadEn': data['site'] + 'en/download.html'} if 'title_en' in latest else {}),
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


def changes_html(release, level='h3', lang='ko'):
    parts = []
    for heading, items in release['changes_en' if lang == 'en' else 'changes'].items():
        parts.append(f'<{level}>{html.escape(heading)}</{level}>')
        parts.append('<ul>' + ''.join(f'<li>{html.escape(i)}</li>' for i in items) + '</ul>')
    return '\n      '.join(parts)


def changelog_entries(data, lang='ko'):
    """The new app's releases; in English only those written in English (0.18.0 on)."""
    sections = []
    for r in stable(data):
        if r['app'] != 'tauri' or (lang == 'en' and 'title_en' not in r):
            continue
        anchor = 'v' + r['version'].replace('.', '-')
        title = r['title_en'] if lang == 'en' else r['title']
        sections.append(f'''<section id="{anchor}">
      <h2>{r['version']}</h2>
      <p><time datetime="{r['date']}">{date_label(r['date'], lang)}</time> · {html.escape(title)}</p>
      {changes_html(r, lang=lang)}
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
    """Every href between the pages points at a page that exists and an id on it, in both
    languages; every picture, stylesheet and script a page names exists."""
    import posixpath
    pages = {str(p.relative_to(OUT)): p.read_text(encoding='utf-8') for p in [*OUT.glob('*.html'), *OUT.glob('en/*.html')]}
    ids = {name: set(re.findall(r'\sid="([^"]+)"', text)) for name, text in pages.items()}
    faults = []
    for name, text in pages.items():
        here = posixpath.dirname(name)
        for href in re.findall(r'href="([^"]+)"', text) + re.findall(r'src="([^"]+)"', text):
            if re.match(r'(https?:|mailto:|data:)', href):
                continue
            target, _, anchor = href.partition('#')
            target = target.split('?')[0]
            base = here
            if target.startswith('/'):
                # The site's absolute paths (404.html): from the site's root.
                if not target.startswith(SITE_PATH):
                    faults.append(f'{name}: {href} (사이트 밖)')
                    continue
                target, base = target[len(SITE_PATH):] or './', ''
            path = posixpath.normpath(posixpath.join(base, target)) if target else name
            if target.endswith('/') or target in ('.', '..'):
                # A folder means its index.html; a '../' that leaves the site stays '../index.html'.
                path = posixpath.normpath(posixpath.join(base, target, 'index.html'))
            if path.startswith('..'):
                faults.append(f'{name}: {href} (사이트 밖)')
            elif not path.endswith('.html'):
                if not (OUT / path).exists():
                    faults.append(f'{name}: {href} (파일 없음)')
            elif path not in pages:
                faults.append(f'{name}: {href} (페이지 없음)')
            elif anchor and anchor not in ids[path]:
                faults.append(f'{name}: {href} (#{anchor} 없음)')
    if faults:
        fail('깨진 링크:\n  ' + '\n  '.join(faults))
    print('links ok', sum(len(re.findall(r'href=', t)) for t in pages.values()))


if __name__ == '__main__':
    build()
