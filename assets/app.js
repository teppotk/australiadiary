// EXITPLAN 2004 · photo lightbox for day pages.
// Thumbnails are plain links to the full file, so everything works without JS too.
// Deep link to a photo: <day>.html#photo=<id>
(function () {
  var dataEl = document.getElementById('media-data');
  if (!dataEl) return;
  var items = JSON.parse(dataEl.textContent);
  var base = dataEl.getAttribute('data-base') || '';
  if (!items.length) return;

  var lb = document.createElement('div');
  lb.className = 'lightbox';
  lb.setAttribute('role', 'dialog');
  lb.setAttribute('aria-modal', 'true');
  lb.setAttribute('aria-label', 'Photo viewer');
  lb.innerHTML =
    '<div class="lb-top"><span class="lb-count"></span><button class="lb-close" aria-label="Close">×</button></div>' +
    '<div class="lb-stage"><button class="lb-prev" aria-label="Previous">‹</button><div class="lb-media"></div><button class="lb-next" aria-label="Next">›</button></div>' +
    '<div class="lb-caption"></div>';
  document.body.appendChild(lb);

  var stage = lb.querySelector('.lb-stage');
  var mediaBox = lb.querySelector('.lb-media');
  var countEl = lb.querySelector('.lb-count');
  var capEl = lb.querySelector('.lb-caption');
  var current = -1;
  var lastFocus = null;

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
  }

  function show(i, push) {
    if (i < 0 || i >= items.length) return;
    current = i;
    var it = items[i];
    var pano = it.type === 'image' && it.w / it.h > 2.2;
    stage.classList.toggle('is-pano', pano);
    mediaBox.style.cssText = pano ? 'height:100%' : 'display:contents';
    if (it.type === 'video') {
      mediaBox.innerHTML = '<video controls autoplay playsinline preload="metadata" poster="' + base + esc(it.poster) + '" src="' + base + esc(it.file) + '"></video>';
    } else {
      mediaBox.innerHTML = '<img src="' + base + esc(it.file) + '" alt="' + esc(it.caption_fi || it.caption_en || '') + '">';
    }
    countEl.textContent = (i + 1) + ' / ' + items.length;
    // Caption in the chosen diary language first, the other one smaller below
    var html = '';
    var en = window.diaryLang && window.diaryLang() === 'en';
    var first = en ? (it.caption_en || it.caption_fi) : (it.caption_fi || it.caption_en);
    var second = en ? it.caption_fi : it.caption_en;
    if (first) html += '<div class="fi">' + esc(first) + '</div>';
    if (second && second !== first) html += '<div class="en">' + esc(second) + '</div>';
    var meta = [it.location, it.taken ? it.taken.slice(11) : '', it.camera].filter(Boolean).join(' · ');
    if (meta) html += '<div class="meta">' + esc(meta) + '</div>';
    capEl.innerHTML = html;
    lb.querySelector('.lb-prev').style.visibility = i > 0 ? 'visible' : 'hidden';
    lb.querySelector('.lb-next').style.visibility = i < items.length - 1 ? 'visible' : 'hidden';
    // Preload neighbours
    [i - 1, i + 1].forEach(function (j) {
      if (items[j] && items[j].type === 'image') { var im = new Image(); im.src = base + items[j].file; }
    });
    var h = '#photo=' + encodeURIComponent(it.id);
    if (push !== false && location.hash !== h) history.replaceState(null, '', h);
  }

  function open(i) {
    lastFocus = document.activeElement;
    lb.classList.add('is-open');
    document.documentElement.style.overflow = 'hidden';
    show(i);
    lb.querySelector('.lb-close').focus();
  }

  function close() {
    lb.classList.remove('is-open');
    mediaBox.innerHTML = '';
    document.documentElement.style.overflow = '';
    history.replaceState(null, '', location.pathname + location.search);
    if (lastFocus) lastFocus.focus();
    current = -1;
  }

  document.querySelectorAll('[data-index]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      open(+a.getAttribute('data-index'));
    });
  });
  lb.querySelector('.lb-close').addEventListener('click', close);
  lb.querySelector('.lb-prev').addEventListener('click', function () { show(current - 1); });
  lb.querySelector('.lb-next').addEventListener('click', function () { show(current + 1); });
  stage.addEventListener('click', function (e) { if (e.target === stage) close(); });

  document.addEventListener('keydown', function (e) {
    if (current < 0) return;
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowLeft') show(current - 1);
    else if (e.key === 'ArrowRight') show(current + 1);
  });

  var x0 = null;
  stage.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; }, { passive: true });
  stage.addEventListener('touchend', function (e) {
    if (x0 === null || stage.classList.contains('is-pano')) return;
    var dx = e.changedTouches[0].clientX - x0;
    if (Math.abs(dx) > 50) show(current + (dx < 0 ? 1 : -1));
    x0 = null;
  });

  document.addEventListener('diary-lang', function () { if (current >= 0) show(current, false); });

  var m = location.hash.match(/^#photo=(.+)$/);
  if (m) {
    var id = decodeURIComponent(m[1]);
    for (var i = 0; i < items.length; i++) if (items[i].id === id) { open(i); break; }
  }
})();
