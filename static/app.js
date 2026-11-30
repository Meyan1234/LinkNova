const $ = (selector) => document.querySelector(selector);
const form = $('#create-form');
const urlInput = $('#url');
const aliasInput = $('#alias');
const notice = $('#notice');
let allLinks = [];

$('#origin-preview').textContent = `${location.host}/`;

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
}

function formatDate(value) {
  try { return new Date(value).toLocaleDateString('fa-IR'); }
  catch { return value; }
}

async function loadLinks() {
  const response = await fetch('/api/links');
  const data = await response.json();
  allLinks = data.links || [];
  $('#total-links').textContent = Number(data.stats.total_links).toLocaleString('fa-IR');
  $('#total-clicks').textContent = Number(data.stats.total_clicks).toLocaleString('fa-IR');
  renderLinks();
}

function renderLinks() {
  const query = $('#search').value.trim().toLowerCase();
  const links = allLinks.filter(link => `${link.short_url} ${link.original_url}`.toLowerCase().includes(query));
  const body = $('#links-body');
  if (!links.length) {
    body.innerHTML = '<tr><td colspan="5" class="empty">هنوز لینکی ساخته نشده یا نتیجه‌ای پیدا نشد.</td></tr>';
    return;
  }
  body.innerHTML = links.map(link => `<tr>
    <td><a class="short-link" href="${escapeHtml(link.short_url)}" target="_blank" rel="noopener">${escapeHtml(link.short_url.replace(/^https?:\/\//,''))}</a></td>
    <td><div class="destination" title="${escapeHtml(link.original_url)}">${escapeHtml(link.original_url)}</div></td>
    <td class="click-count">${Number(link.clicks).toLocaleString('fa-IR')}</td>
    <td>${escapeHtml(formatDate(link.created_at))}</td>
    <td><div class="actions"><button class="icon-btn" data-copy="${escapeHtml(link.short_url)}" title="کپی">کپی</button><button class="icon-btn delete" data-delete="${link.id}" title="حذف">حذف</button></div></td>
  </tr>`).join('');
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  notice.textContent = '';
  $('#submit-btn').disabled = true;
  $('#submit-btn').textContent = 'در حال ساخت...';
  try {
    const response = await fetch('/api/links', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({url:urlInput.value.trim(), alias:aliasInput.value.trim()})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'ساخت لینک ناموفق بود.');
    $('#created-url').href = data.short_url;
    $('#created-url').textContent = data.short_url;
    $('#created').hidden = false;
    aliasInput.value = '';
    await loadLinks();
  } catch (error) { notice.textContent = error.message; }
  finally { $('#submit-btn').disabled = false; $('#submit-btn').innerHTML = 'کوتاه کن <span>↙</span>'; }
});

$('#copy-created').addEventListener('click', () => copyText($('#created-url').href));
$('#search').addEventListener('input', renderLinks);

$('#links-body').addEventListener('click', async (event) => {
  const copyButton = event.target.closest('[data-copy]');
  const deleteButton = event.target.closest('[data-delete]');
  if (copyButton) await copyText(copyButton.dataset.copy);
  if (deleteButton) {
    if (!confirm('این لینک حذف شود؟')) return;
    const response = await fetch(`/api/links/${deleteButton.dataset.delete}`, {method:'DELETE'});
    if (response.ok) await loadLinks();
  }
});

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    notice.textContent = 'لینک کپی شد.';
    setTimeout(() => { if (notice.textContent === 'لینک کپی شد.') notice.textContent = ''; }, 2200);
  } catch { notice.textContent = 'کپی خودکار در این مرورگر در دسترس نیست؛ لینک را دستی کپی کنید.'; }
}

loadLinks().catch(() => { $('#links-body').innerHTML = '<tr><td colspan="5" class="empty">ارتباط با سرور برقرار نشد.</td></tr>'; });
