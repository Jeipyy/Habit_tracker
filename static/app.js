// Los formularios siguen funcionando sin JavaScript.
const notice = document.querySelector('#message');
let timer;
function announce(text) {
  clearTimeout(timer);
  notice.textContent = text;
  timer = setTimeout(() => { notice.textContent = ''; }, 3500);
}
if (notice.textContent) announce(notice.textContent);

const theme = document.querySelector('#theme');
theme?.addEventListener('change', () => {
  document.documentElement.dataset.theme = theme.value;
});

// Serializar las respuestas evita que una copia antigua sustituya una más reciente.
let saving = false;
document.addEventListener('submit', async event => {
  const form = event.target;
  if (!form.matches('.quick')) return;
  event.preventDefault();
  if (saving) {
    announce('Espera a que termine el cambio anterior.');
    return;
  }
  saving = true;
  const row = form.closest('article');
  const neighbor = row.nextElementSibling || row.previousElementSibling;
  const y = row.getBoundingClientRect().top;
  form.setAttribute('aria-busy', 'true');
  try {
    const response = await fetch(form.action, {
      method: 'POST', body: new FormData(form), signal: AbortSignal.timeout(12000)
    });
    const page = new DOMParser().parseFromString(await response.text(), 'text/html');
    if (!response.ok || !page.querySelector('#list')) {
      announce(page.querySelector('[role=alert]')?.textContent || 'Recarga la página y vuelve a iniciar sesión.');
      return;
    }
    document.querySelector('main').replaceWith(page.querySelector('main'));
    const next = document.getElementById(row.id) || (neighbor && document.getElementById(neighbor.id));
    if (next) window.scrollBy(0, next.getBoundingClientRect().top - y);
    const focus = next?.querySelector('button') || document.querySelector('.tabs [aria-current]');
    focus.focus({preventScroll: true});
    if (next?.id === row.id) focus.classList.add('saved');
    document.querySelector('.score').classList.add('updated');
    announce(page.querySelector('#message').textContent);
  } catch {
    announce('No pudimos confirmar el cambio. Recarga o vuelve a intentarlo.');
  } finally {
    saving = false;
    form.removeAttribute('aria-busy');
  }
});
