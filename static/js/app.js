document.addEventListener('DOMContentLoaded', () => {
  const toggle = document.querySelector('.menu-toggle');
  toggle?.addEventListener('click', () => {
    const open = document.querySelector('#main-nav').classList.toggle('open');
    toggle.setAttribute('aria-expanded', String(open));
  });
  document.querySelectorAll('[data-add]').forEach(button => {
    button.addEventListener('click', () => {
      const name = button.dataset.add;
      const list = document.querySelector('[data-list="' + name + '"]');
      if (list.children.length >= 100) return;
      list.append(document.querySelector('#template-' + name).content.cloneNode(true));
      list.lastElementChild.querySelector('textarea,input')?.focus();
    });
  });
  document.addEventListener('click', event => {
    const remove = event.target.closest('[data-remove]');
    if (remove) remove.closest('[data-row]').remove();
  });
  document.querySelectorAll('[data-confirm]').forEach(form => form.addEventListener('submit', event => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  }));
  document.querySelectorAll('[data-loading]').forEach(form => form.addEventListener('submit', () => {
    const status = form.querySelector('[data-loading-status]');
    if (status) status.hidden = false;
    form.querySelector('button[type=submit]').disabled = true;
  }));
  document.querySelectorAll('[data-copy]').forEach(button => button.addEventListener('click', async () => {
    const text = document.getElementById(button.dataset.copy).innerText;
    const status = document.querySelector('[data-copy-status]');
    try {
      await navigator.clipboard.writeText(text);
      if (status) status.textContent = 'Copied to clipboard.';
    } catch {
      if (status) status.textContent = 'Clipboard unavailable. Select and copy the text manually.';
    }
  }));
  document.querySelectorAll('.sidebar a').forEach(link => {
    if (new URL(link.href).pathname === location.pathname) link.setAttribute('aria-current','page');
  });
  window.addEventListener('pageshow', () => {
    document.querySelectorAll('[data-loading] button[type=submit]').forEach(b => b.disabled = false);
    document.querySelectorAll('[data-loading-status]').forEach(s => s.hidden = true);
  });
});
