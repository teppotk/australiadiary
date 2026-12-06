// EXITPLAN 2004 · diary language switch (Suomi / English).
// The <head> script has already put lang-fi or lang-en on <html>; this wires up the buttons.
(function () {
  var root = document.documentElement;

  function current() { return root.classList.contains('lang-en') ? 'en' : 'fi'; }

  function sync() {
    var l = current();
    document.querySelectorAll('.lang-switch button').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-lang') === l ? 'true' : 'false');
    });
  }

  function set(l) {
    root.classList.remove('lang-fi', 'lang-en');
    root.classList.add('lang-' + l);
    try { localStorage.setItem('diary-lang', l); } catch (e) {}
    sync();
    document.dispatchEvent(new CustomEvent('diary-lang', { detail: l }));
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.lang-switch button');
    if (b) set(b.getAttribute('data-lang'));
  });

  window.diaryLang = current;
  sync();
})();
