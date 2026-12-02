(() => {
  const root = document.documentElement;
  const themeToggle = document.getElementById('themeToggle');
  const menuToggle = document.getElementById('menuToggle');
  const mainNav = document.getElementById('mainNav');
  const themeMeta = document.querySelector('meta[name="theme-color"]');

  // Tema claro/oscuro: se conserva únicamente en el navegador actual.
  const savedTheme = localStorage.getItem('piel-theme');
  if (savedTheme === 'dark' || savedTheme === 'light') root.dataset.theme = savedTheme;
  updateThemeButton();

  function updateThemeButton() {
    const dark = root.dataset.theme === 'dark';
    themeToggle.querySelector('.theme-icon').textContent = dark ? '☀' : '☾';
    themeToggle.querySelector('.theme-label').textContent = dark ? 'Modo claro' : 'Modo oscuro';
    themeToggle.setAttribute('aria-label', dark ? 'Activar modo claro' : 'Activar modo oscuro');
    if (themeMeta) themeMeta.setAttribute('content', dark ? '#171d19' : '#f6f5f0');
  }

  themeToggle.addEventListener('click', () => {
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    localStorage.setItem('piel-theme', root.dataset.theme);
    updateThemeButton();
  });

  menuToggle.addEventListener('click', () => {
    const open = mainNav.classList.toggle('open');
    menuToggle.setAttribute('aria-expanded', String(open));
    menuToggle.setAttribute('aria-label', open ? 'Cerrar menú' : 'Abrir menú');
  });
  mainNav.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
    mainNav.classList.remove('open');
    menuToggle.setAttribute('aria-expanded', 'false');
    menuToggle.setAttribute('aria-label', 'Abrir menú');
  }));

  // Generador de guía con respuesta del servidor Flask.
  const routineForm = document.getElementById('routineForm');
  const resultEmpty = document.getElementById('resultEmpty');
  const resultContent = document.getElementById('resultContent');
  const resultLoading = document.getElementById('resultLoading');
  const morningList = document.getElementById('morningList');
  const nightList = document.getElementById('nightList');
  const routineNote = document.getElementById('routineNote');
  const resultBadge = document.getElementById('resultBadge');
  const copyRoutine = document.getElementById('copyRoutine');
  let currentRoutineText = '';

  function addListItems(list, items) {
    list.replaceChildren();
    items.forEach(item => {
      const li = document.createElement('li');
      li.textContent = item;
      list.appendChild(li);
    });
  }

  routineForm.addEventListener('submit', async event => {
    event.preventDefault();
    const formData = new FormData(routineForm);
    const payload = { tipo: formData.get('tipo'), objetivo: formData.get('objetivo') };
    resultEmpty.hidden = true;
    resultContent.hidden = true;
    resultLoading.hidden = false;
    const submit = document.getElementById('generateRoutine');
    submit.disabled = true;

    try {
      const response = await fetch('/api/rutina', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'No se pudo generar la guía.');
      addListItems(morningList, data.manana);
      addListItems(nightList, data.noche);
      routineNote.textContent = data.nota;
      resultBadge.textContent = `${data.tipo} · ${data.objetivo}`;
      currentRoutineText = `PIEL EN CALMA — MI GUÍA\n\nPor la mañana:\n${data.manana.map((x, i) => `${i + 1}. ${x}`).join('\n')}\n\nPor la noche:\n${data.noche.map((x, i) => `${i + 1}. ${x}`).join('\n')}\n\nNota: ${data.nota}`;
      resultContent.hidden = false;
    } catch (error) {
      resultEmpty.hidden = false;
      resultEmpty.querySelector('h3').textContent = 'No se pudo cargar la guía.';
      resultEmpty.querySelector('p').textContent = `${error.message} Comprueba tu conexión e inténtalo de nuevo.`;
    } finally {
      resultLoading.hidden = true;
      submit.disabled = false;
    }
  });

  copyRoutine.addEventListener('click', async () => {
    if (!currentRoutineText) return;
    const original = copyRoutine.innerHTML;
    try {
      await navigator.clipboard.writeText(currentRoutineText);
      copyRoutine.textContent = 'Guía copiada ✓';
    } catch {
      copyRoutine.textContent = 'No se pudo copiar';
    }
    window.setTimeout(() => { copyRoutine.innerHTML = original; }, 1800);
  });

  // Paneles de información adicional sobre exfoliación.
  document.querySelectorAll('[data-open]').forEach(button => {
    button.addEventListener('click', () => {
      const panel = document.getElementById(button.dataset.open);
      const open = panel.hidden;
      panel.hidden = !open;
      button.setAttribute('aria-expanded', String(open));
      button.querySelector('span').textContent = open ? '−' : '＋';
    });
  });

  // Registro de hábitos local. No se envía información al servidor.
  const habitInputs = [...document.querySelectorAll('[data-habit]')];
  const progressText = document.getElementById('progressText');
  const progressBar = document.getElementById('progressBar');
  const today = new Date();
  const dateKey = `piel-habits-${today.getFullYear()}-${today.getMonth() + 1}-${today.getDate()}`;

  function readHabits() {
    try { return JSON.parse(localStorage.getItem(dateKey) || '{}'); }
    catch { return {}; }
  }
  function updateHabits() {
    const done = habitInputs.filter(input => input.checked).length;
    progressText.textContent = `${done} de ${habitInputs.length}`;
    progressBar.style.width = `${(done / habitInputs.length) * 100}%`;
    const state = Object.fromEntries(habitInputs.map(input => [input.dataset.habit, input.checked]));
    localStorage.setItem(dateKey, JSON.stringify(state));
  }
  const savedHabits = readHabits();
  habitInputs.forEach(input => {
    input.checked = Boolean(savedHabits[input.dataset.habit]);
    input.addEventListener('change', updateHabits);
  });
  updateHabits();
  document.getElementById('resetHabits').addEventListener('click', () => {
    habitInputs.forEach(input => { input.checked = false; });
    updateHabits();
  });

  // Agenda de citas: disponibilidad del servidor y Checkout Pro de Mercado Pago.
  const appointmentForm = document.getElementById('appointmentForm');
  if (appointmentForm) {
    const dateInput = document.getElementById('appointmentDate');
    const timeSelect = document.getElementById('appointmentTime');
    const statusText = document.getElementById('appointmentStatus');
    const submitButton = document.getElementById('appointmentSubmit');

    const localNow = new Date();
    const localDate = new Date(localNow.getTime() - localNow.getTimezoneOffset() * 60000);
    dateInput.min = localDate.toISOString().slice(0, 10);
    const maxDate = new Date(localDate);
    maxDate.setDate(maxDate.getDate() + 90);
    dateInput.max = maxDate.toISOString().slice(0, 10);

    async function loadAvailableTimes() {
      timeSelect.replaceChildren();
      timeSelect.disabled = true;
      const placeholder = document.createElement('option');
      placeholder.value = '';
      placeholder.textContent = 'Consultando horarios…';
      timeSelect.appendChild(placeholder);
      if (!dateInput.value) return;
      try {
        const response = await fetch(`/api/citas/horarios?fecha=${encodeURIComponent(dateInput.value)}`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'No se pudieron consultar los horarios.');
        timeSelect.replaceChildren();
        const first = document.createElement('option');
        first.value = '';
        first.textContent = data.horarios.length ? 'Selecciona un horario' : 'No hay horarios disponibles';
        timeSelect.appendChild(first);
        data.horarios.forEach(time => {
          const option = document.createElement('option');
          option.value = time;
          option.textContent = time;
          timeSelect.appendChild(option);
        });
        timeSelect.disabled = data.horarios.length === 0;
      } catch (error) {
        timeSelect.replaceChildren();
        const option = document.createElement('option');
        option.value = '';
        option.textContent = 'No se pudieron cargar horarios';
        timeSelect.appendChild(option);
        statusText.textContent = error.message;
      }
    }

    dateInput.addEventListener('change', loadAvailableTimes);
    appointmentForm.addEventListener('submit', async event => {
      event.preventDefault();
      if (!appointmentForm.reportValidity()) return;
      const form = new FormData(appointmentForm);
      const payload = {
        name: form.get('name'),
        email: form.get('email'),
        date: form.get('date'),
        time: form.get('time'),
        adult_confirmation: document.getElementById('adultConfirmation').checked,
        privacy_confirmation: document.getElementById('privacyConfirmation').checked
      };
      submitButton.disabled = true;
      statusText.textContent = 'Preparando la reservación y el pago seguro…';
      try {
        const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';
        const response = await fetch('/api/citas/crear', {
          method: 'POST',
          credentials: 'same-origin',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRF-Token': csrfToken
          },
          body: JSON.stringify(payload)
        });
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || 'No se pudo iniciar el pago.');
        if (!result.checkout_url) throw new Error('La pasarela no devolvió un enlace de pago.');
        window.location.assign(result.checkout_url);
      } catch (error) {
        statusText.textContent = error.message;
        submitButton.disabled = false;
        await loadAvailableTimes();
      }
    });
  }

  document.getElementById('year').textContent = new Date().getFullYear();
})();
