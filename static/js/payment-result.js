(() => {
  const root = document.documentElement;
  const toggle = document.getElementById('themeToggle');
  const meta = document.querySelector('meta[name="theme-color"]');
  const saved = localStorage.getItem('piel-theme');
  if (saved === 'dark' || saved === 'light') root.dataset.theme = saved;
  function refresh() {
    const dark = root.dataset.theme === 'dark';
    toggle.querySelector('.theme-icon').textContent = dark ? '☀' : '☾';
    toggle.querySelector('.theme-label').textContent = dark ? 'Modo claro' : 'Modo oscuro';
    if (meta) meta.setAttribute('content', dark ? '#171d19' : '#f6f5f0');
  }
  refresh();
  toggle.addEventListener('click', () => {
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    localStorage.setItem('piel-theme', root.dataset.theme);
    refresh();
  });
})();
