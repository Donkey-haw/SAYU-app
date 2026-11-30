// SAYU site script. No tracking, no cookies.
// The released files come from assets/release.js (site/build.py makes it from
// site/data/releases.json): { mac: {url, version, date, size, sha256, name}, windows: {...} }.
const RELEASE = window.SAYU_RELEASE || {};
const LABELS = { mac: 'macOS용 내려받기', windows: 'Windows용 내려받기' };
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
    if (label) label.textContent = primary ? `${platform === 'windows' ? 'Windows' : 'macOS'}용 파일 준비 중` : `${label.textContent}(준비 중)`;
  }
});
document.querySelectorAll('[data-version]').forEach((el) => {
  const file = RELEASE[platformOf(el.dataset.version)];
  el.textContent = file ? `${file.version} · ${file.size} · ${file.name}` : '이 운영체제용 파일은 준비 중입니다.';
});

// The hero's one authored moment: the AI's work steps advance in place, the
// way the app shows them.
const win = document.querySelector('.window[data-play]');
if (win) {
  const trace = win.querySelector('.trace');
  const head = trace.querySelector('[data-step]');
  const clock = trace.querySelector('[data-clock]');
  const items = [...trace.querySelectorAll('li')];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const finish = () => {
    items.forEach((li) => { li.classList.add('ok'); li.classList.remove('now'); });
    trace.classList.add('done');
    head.textContent = `작업 ${items.length}단계`;
    clock.textContent = '0:47';
  };
  if (reduce) { finish(); } else {
    let i = 0, seconds = 0;
    items.forEach((li) => li.classList.remove('ok'));
    trace.classList.remove('done');
    let tick;
    const step = () => {
      items.forEach((li, n) => { li.classList.toggle('ok', n < i); li.classList.toggle('now', n === i); });
      if (i < items.length) { head.textContent = `${items[i].dataset.label} 중…`; i += 1; setTimeout(step, 1100); }
      else { clearInterval(tick); finish(); }
    };
    const start = () => {
      tick = setInterval(() => { seconds += 1; clock.textContent = `0:${String(Math.min(seconds, 59)).padStart(2, '0')}`; }, 120);
      step();
    };
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) { io.disconnect(); start(); }
    }, { threshold: 0.4 });
    io.observe(win);
  }
}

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
