const specMode = new URLSearchParams(location.search).get('spec') || 'auto';
const view = document.getElementById('view');
const sessionTransfers = [];

const esc = (s) =>
  String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

const money = (cents, cur = 'usd') =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: String(cur).toUpperCase() }).format(cents / 100);

function ago(iso) {
  const secs = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
  if (secs < 60) return 'just now';
  if (secs < 3600) return `${Math.floor(secs / 60)} min ago`;
  if (secs < 86400) return `${Math.floor(secs / 3600)} hr ago`;
  return `${Math.floor(secs / 86400)} d ago`;
}

function showToast(text) {
  const el = document.getElementById('toast');
  el.textContent = text;
  el.classList.add('show');
  clearTimeout(showToast.t);
  showToast.t = setTimeout(() => el.classList.remove('show'), 2600);
}

function setVersion(v) {
  if (v) document.getElementById('api-version').textContent = `v${v}`;
}

async function api(path, options = {}) {
  const sep = path.includes('?') ? '&' : '?';
  const res = await fetch(`${path}${sep}spec=${encodeURIComponent(specMode)}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  const body = await res.json().catch(() => ({}));
  setVersion(body.spec_version || (body.detail && body.detail.spec_version));
  if (!res.ok) {
    const d = body.detail || {};
    const err = new Error(d.message || 'Something went wrong');
    err.upstream = d.upstream_status;
    throw err;
  }
  return body;
}

function alertHtml(title, err) {
  const detail = err.upstream ? `PaymentsCo API returned ${err.upstream}: ${err.message}` : err.message;
  return `<div class="alert" role="alert"><strong>${esc(title)}</strong><code>${esc(detail)}</code></div>`;
}

/* Payments */

function renderPayments() {
  view.innerHTML = `
    <div class="page-head"><h1>Payments</h1><p>Charge customers and review recent activity.</p></div>
    <section class="panel">
      <div class="panel-head">New payment</div>
      <div class="panel-body">
        <form class="form" id="pay-form">
          <div class="field">
            <label for="amount">Amount</label>
            <div class="prefix"><span>$</span><input class="input" id="amount" type="number" min="0.5" step="0.01" value="25.00" required></div>
          </div>
          <button class="btn" type="submit" id="pay-btn">Charge card</button>
        </form>
        <div id="pay-error"></div>
      </div>
    </section>
    <section class="panel">
      <div class="panel-head">Recent payments</div>
      <div id="pay-list"><div class="empty">Loading payments…</div></div>
    </section>`;

  document.getElementById('pay-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('pay-btn');
    const errBox = document.getElementById('pay-error');
    const cents = Math.round(parseFloat(document.getElementById('amount').value) * 100);
    errBox.innerHTML = '';
    btn.disabled = true;
    btn.textContent = 'Processing…';
    try {
      const p = await api('/api/payments', { method: 'POST', body: JSON.stringify({ amount_cents: cents }) });
      showToast(`Payment of ${money(p.amount, p.currency)} succeeded`);
      loadPayments();
    } catch (err) {
      errBox.innerHTML = alertHtml('Payment failed', err);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Charge card';
    }
  });
  loadPayments();
}

async function loadPayments() {
  const list = document.getElementById('pay-list');
  try {
    const { data } = await api('/api/payments');
    if (!data.length) {
      list.innerHTML = '<div class="empty">No payments yet.</div>';
      return;
    }
    list.innerHTML = `
      <table>
        <thead><tr><th>Charge</th><th class="num">Amount</th><th>Status</th><th>Created</th><th></th></tr></thead>
        <tbody>${data.map((p) => `
          <tr>
            <td class="mono">${esc(p.id)}</td>
            <td class="num">${money(p.amount, p.currency)}</td>
            <td><span class="status ${esc(p.status)}">${esc(p.status[0].toUpperCase() + p.status.slice(1))}</span></td>
            <td>${ago(p.created)}</td>
            <td class="num">${p.status === 'succeeded'
              ? `<button class="btn ghost small" data-cancel="${esc(p.id)}">Cancel</button>` : ''}</td>
          </tr>`).join('')}
        </tbody>
      </table>`;
    list.querySelectorAll('[data-cancel]').forEach((b) =>
      b.addEventListener('click', () => cancelPayment(b.dataset.cancel, b)));
  } catch (err) {
    list.innerHTML = `<div class="state-error">${alertHtml('We couldn’t load your payments', err)}
      <button class="btn ghost small" id="retry">Try again</button></div>`;
    document.getElementById('retry').addEventListener('click', loadPayments);
  }
}

async function cancelPayment(id, btn) {
  btn.disabled = true;
  try {
    await api(`/api/payments/${encodeURIComponent(id)}/cancel`, { method: 'POST' });
    showToast('Charge cancelled');
    loadPayments();
  } catch (err) {
    btn.disabled = false;
    document.getElementById('pay-error').innerHTML = alertHtml('Couldn’t cancel the charge', err);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
}

/* Transfers */

function renderTransfers() {
  view.innerHTML = `
    <div class="page-head"><h1>Transfers</h1><p>Send funds to a connected bank account.</p></div>
    <section class="panel">
      <div class="panel-head">New transfer</div>
      <div class="panel-body">
        <form class="form" id="tr-form">
          <div class="field">
            <label for="tr-amount">Amount</label>
            <div class="prefix"><span>$</span><input class="input" id="tr-amount" type="number" min="1" step="0.01" value="100.00" required></div>
          </div>
          <div class="field">
            <label for="tr-account">Recipient account</label>
            <input class="input" id="tr-account" value="acct_demo_01" minlength="3" required>
          </div>
          <button class="btn" type="submit" id="tr-btn">Send transfer</button>
        </form>
        <div id="tr-error"></div>
      </div>
    </section>
    <section class="panel">
      <div class="panel-head">Sent this session</div>
      <div id="tr-list"></div>
    </section>`;

  const renderList = () => {
    const box = document.getElementById('tr-list');
    if (!sessionTransfers.length) {
      box.innerHTML = '<div class="empty">No transfers sent yet.</div>';
      return;
    }
    box.innerHTML = `<table>
      <thead><tr><th>Transfer</th><th>Recipient</th><th class="num">Amount</th><th>Status</th></tr></thead>
      <tbody>${sessionTransfers.map((t) => `<tr>
        <td class="mono">${esc(t.id)}</td><td>${esc(t.account_id)}</td>
        <td class="num">${money(t.amount)}</td>
        <td><span class="status pending">Pending</span></td></tr>`).join('')}</tbody></table>`;
  };
  renderList();

  document.getElementById('tr-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('tr-btn');
    const errBox = document.getElementById('tr-error');
    errBox.innerHTML = '';
    btn.disabled = true;
    btn.textContent = 'Sending…';
    try {
      const t = await api('/api/transfers', {
        method: 'POST',
        body: JSON.stringify({
          amount_cents: Math.round(parseFloat(document.getElementById('tr-amount').value) * 100),
          account_id: document.getElementById('tr-account').value.trim(),
        }),
      });
      sessionTransfers.unshift(t);
      showToast(`Transfer of ${money(t.amount)} sent`);
      renderList();
    } catch (err) {
      errBox.innerHTML = alertHtml('Transfer failed', err);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Send transfer';
    }
  });
}

/* Router */

function route() {
  const name = location.hash === '#/transfers' ? 'transfers' : 'payments';
  document.querySelectorAll('.nav a').forEach((a) =>
    a.classList.toggle('active', a.dataset.route === name));
  (name === 'transfers' ? renderTransfers : renderPayments)();
}

window.addEventListener('hashchange', route);
api('/api/status').catch(() => {});
route();
