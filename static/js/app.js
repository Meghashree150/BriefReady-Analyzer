document.addEventListener('DOMContentLoaded', () => {
  const toggle = document.querySelector('.menu-toggle');
  toggle?.addEventListener('click', () => {
    const open = document.querySelector('#main-nav').classList.toggle('open');
    toggle.setAttribute('aria-expanded', String(open));
  });
  const sample = 'Build a five-page website for our bakery by 15 January. Include a menu and contact form. We will provide photos. Make it modern.';
  document.querySelectorAll('form').forEach(form => {
    const input = form.querySelector('[data-request]');
    if (!input) return;
    const count = form.querySelector('[data-count]');
    const update = () => { if (count) count.textContent = input.value.length + ' / 10,000 characters'; };
    form.querySelector('[data-sample]')?.addEventListener('click', () => { input.value = sample; update(); input.focus(); });
    form.querySelector('[data-clear]')?.addEventListener('click', () => { input.value = ''; update(); input.focus(); });
    input.addEventListener('input', update);
    const fileInput = form.querySelector('[data-import-request]');
    fileInput?.addEventListener('change', async () => {
      const file = fileInput.files[0];
      const status = form.querySelector('[data-file-status]');
      if (!file) return;
      try {
        if (!/\.(txt|md)$/i.test(file.name) || file.size > 40000) throw new Error('Choose a .txt or .md file under 40 KB.');
        const text = await file.text();
        if (!text.trim() || text.length > 10000) throw new Error('The request must contain 1–10,000 characters.');
        input.value = text;
        update();
        status.textContent = 'Request imported. You can edit it before analysis.';
      } catch (error) {
        status.textContent = error.message || 'Unable to read the file.';
      }
      fileInput.value = '';
    });
    if (form.matches('[data-analysis-form]')) {
      try {
        const saved = sessionStorage.getItem('briefready-draft');
        if (saved && !input.value) {
          const data = JSON.parse(saved);
          input.value = data.original || '';
          const title = form.querySelector('[name=title]');
          if (title) title.value = data.title || '';
          sessionStorage.removeItem('briefready-draft');
        }
      } catch {}
    }
    update();
  });
  document.querySelectorAll('[data-guest-draft]').forEach(form => {
    const go = url => {
      if (!form.reportValidity()) return;
      try {
        sessionStorage.setItem('briefready-draft', JSON.stringify(Object.fromEntries(new FormData(form))));
        location.assign(url);
      } catch { location.assign(form.dataset.newUrl); }
    };
    form.addEventListener('submit', event => {
      event.preventDefault();
      go(form.dataset.authenticated === 'yes' ? form.dataset.newUrl : form.dataset.registerUrl);
    });
    form.querySelector('[data-guest-login]')?.addEventListener('click', () => go(form.dataset.loginUrl));
  });
  document.querySelectorAll('[data-provider]').forEach(select => {
    const consent = select.form.querySelector('[data-consent]');
    const update = () => {
      if (!consent) return;
      const external = select.value !== 'local';
      consent.hidden = !external;
      const check = consent.querySelector('input');
      check.required = external;
      if (!external) check.checked = false;
    };
    select.addEventListener('change', () => { if (consent) consent.querySelector('input').checked = false; update(); });
    update();
  });
  const showStage = (panel, stage, message) => {
    if (!panel) return;
    panel.hidden = false;
    const stages = Array.from(panel.querySelectorAll('[data-stage]'));
    const index = stages.findIndex(item => item.dataset.stage === stage);
    stages.forEach((item, i) => {
      item.classList.toggle('stage-done', index > i || stage === 'Complete');
      item.classList.toggle('stage-active', index === i);
    });
    panel.querySelector('[data-progress-message]').textContent = message || stage + '…';
  };
  const poll = async (url, panel) => {
    while (true) {
      const response = await fetch(url, { headers: { 'Accept': 'application/json' } });
      if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) throw new Error('Your session may have expired. Please log in and try again.');
      const data = await response.json();
      showStage(panel, data.stage, data.error);
      if (data.stage === 'Failed') throw new Error(data.error || 'Analysis failed. Please try again.');
      if (data.stage === 'Complete') { location.assign(data.result_url); return; }
      await new Promise(resolve => setTimeout(resolve, 700));
    }
  };
  document.querySelectorAll('[data-analysis-form]').forEach(form => {
    form.addEventListener('submit', async event => {
      if (event.submitter?.matches('[data-import-ai]')) return;
      event.preventDefault();
      const panel = form.querySelector('[data-progress]');
      const button = form.querySelector('button[type=submit]');
      button.disabled = true;
      showStage(panel, 'Extracting statements', 'Analysing — extracting statements, verifying quotes, scoring readiness…');
      try {
        const response = await fetch(form.action, { method: 'POST', body: new FormData(form), headers: { 'X-Requested-With': 'XMLHttpRequest' } });
        if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('Please log in again and retry.');
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Unable to start analysis.');
        await poll(data.status_url, panel);
      } catch (error) {
        showStage(panel, '', error.message || 'Analysis could not be completed. Please retry.');
        button.disabled = false;
      }
    });
  });
  document.querySelectorAll('[data-copy-prompt]').forEach(button => {
    button.addEventListener('click', async () => {
      const form = button.form;
      const original = form.querySelector('[data-request]').value;
      const status = form.querySelector('[data-referral-status]');
      const output = form.querySelector('[data-referral-prompt]');
      if (!original.trim()) { status.textContent = 'Paste a client request first.'; return; }
      output.value = form.querySelector('[data-referral-instructions]').value + '\n\nCLIENT REQUEST:\n' + original;
      output.hidden = false;
      try {
        await navigator.clipboard.writeText(output.value);
        status.textContent = 'Prompt copied. Open your chosen tool and paste it there.';
      } catch {
        output.focus();
        output.select();
        status.textContent = 'Select and copy the prompt manually.';
      }
    });
  });
  document.querySelectorAll('[data-job-url]').forEach(async element => {
    const panel = element.querySelector('[data-progress]');
    try { await poll(element.dataset.jobUrl, panel); }
    catch (error) { showStage(panel, '', error.message); }
  });
  const gate = document.querySelector('[data-client-gate]');
  if (gate && location.hash.length > 1) {
    gate.querySelector('[name=token]').value = location.hash.slice(1);
    history.replaceState(null, '', location.pathname);
    gate.requestSubmit();
  }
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
  document.querySelectorAll('[data-copy], [data-copy-value]').forEach(button => button.addEventListener('click', async () => {
    const element = document.getElementById(button.dataset.copyValue || button.dataset.copy);
    const value = element?.value ?? element?.innerText ?? '';
    const status = document.querySelector('[data-copy-status]');
    try {
      if (!navigator.clipboard) throw new Error();
      await navigator.clipboard.writeText(value);
      if (status) status.textContent = 'Copied to clipboard.';
    } catch {
      if (element?.select) element.select();
      if (status) status.textContent = 'Clipboard unavailable. Select and copy the text manually.';
    }
  }));
  document.querySelectorAll('.sidebar a').forEach(link => {
    if (new URL(link.href).pathname === location.pathname) link.setAttribute('aria-current','page');
  });
});
