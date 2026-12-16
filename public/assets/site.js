// SAYU site script. No tracking, no cookies.
// The released files come from assets/release.js (site/build.py makes it from
// site/data/releases.json): { mac: {url, version, trial, date, size, sha256, name}, windows: {...} }.
// trial: the old Swift app's release, worded here in the page's language.
const RELEASE = window.SAYU_RELEASE || {};
const EN = document.documentElement.lang === 'en';
const LABELS = EN ? { mac: 'Download for macOS', windows: 'Download for Windows' } : { mac: 'macOS용 내려받기', windows: 'Windows용 내려받기' };
// "primary": the visitor's own system only. Without a file for it the button says it is not
// ready, and the per-system links below it offer the other one (never a file that cannot
// be installed on this computer).
const detected = /Windows/i.test(navigator.userAgent) ? 'windows' : 'mac';
const platformOf = (key) => (key && key !== 'primary' ? key : detected);

const nav = document.getElementById('nav');
const onScroll = () => nav && nav.classList.toggle('scrolled', scrollY > 4);
addEventListener('scroll', onScroll, { passive: true });
onScroll();

// Download buttons: a working link once the file is published, an honest
// "preparing" state until then.
// The big buttons ("primary") say which system they are for; the small per-system links
// keep their own words.
document.querySelectorAll('[data-download]').forEach((el) => {
  const primary = el.dataset.download === 'primary';
  const platform = platformOf(el.dataset.download);
  const file = RELEASE[platform];
  const label = el.querySelector('[data-label]');
  if (file) {
    el.href = file.url;
    if (label && primary) label.textContent = LABELS[platform];
  } else {
    el.setAttribute('aria-disabled', 'true');
    el.removeAttribute('href');
    const os = platform === 'windows' ? 'Windows' : 'macOS';
    if (label) label.textContent = EN ? (primary ? `${os} file coming soon` : `${label.textContent} (coming soon)`) : (primary ? `${os}용 파일 준비 중` : `${label.textContent}(준비 중)`);
  }
});
document.querySelectorAll('[data-version]').forEach((el) => {
  const file = RELEASE[platformOf(el.dataset.version)];
  const version = file && file.trial ? `${file.version}${EN ? ' trial' : ' 체험판'}` : file && file.version;
  el.textContent = file ? `${version} · ${file.size} · ${file.name}` : (EN ? 'The file for this system is not ready yet.' : '이 운영체제용 파일은 준비 중입니다.');
});

// Reading pages: highlight the section in view.
const links = [...document.querySelectorAll('.doc-nav a[href^="#"]')];
if (links.length) {
  const map = new Map(links.map((a) => [a.getAttribute('href').slice(1), a]));
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (e.isIntersecting) { links.forEach((a) => a.classList.remove('active')); map.get(e.target.id)?.classList.add('active'); }
    });
  }, { rootMargin: '-20% 0px -70% 0px' });
  map.forEach((_, id) => { const el = document.getElementById(id); if (el) io.observe(el); });
}

// Demo videos: nothing goes to YouTube until play is pressed. Then the poster link becomes
// the youtube-nocookie player in the same box. A modified click (new tab) keeps the link.
document.querySelectorAll('a[data-video]').forEach((a) => {
  a.addEventListener('click', (e) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    const frame = document.createElement('div');
    frame.className = 'video-frame';
    const iframe = document.createElement('iframe');
    iframe.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(a.dataset.video)}?autoplay=1&rel=0&hl=${EN ? 'en' : 'ko'}`;
    iframe.title = a.dataset.title || 'YouTube';
    iframe.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    iframe.allowFullscreen = true;
    iframe.referrerPolicy = 'strict-origin-when-cross-origin';
    frame.appendChild(iframe);
    a.replaceWith(frame);
    iframe.focus();
  });
});
