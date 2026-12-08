'use strict';

// Relative positions for an illustrative district map.
const districts = [
  { name: 'Алатау', x: 18, y: 22, outline: [[3,15],[28,8],[40,12],[43,31],[31,45],[11,41]] },
  { name: 'Жетісу', x: 54, y: 22, outline: [[40,12],[61,7],[68,31],[59,40],[43,31]] },
  { name: 'Түрксіб', x: 81, y: 18, outline: [[61,7],[85,3],[96,15],[94,33],[68,31]] },
  { name: 'Наурызбай', x: 19, y: 64, outline: [[11,41],[31,45],[33,61],[28,85],[12,80],[5,64]] },
  { name: 'Әуезов', x: 40, y: 48, outline: [[31,45],[43,31],[59,40],[51,57],[33,61]] },
  { name: 'Алмалы', x: 62, y: 48, outline: [[59,40],[68,31],[78,38],[71,57],[51,57]] },
  { name: 'Бостандық', x: 48, y: 75, outline: [[33,61],[51,57],[71,57],[69,70],[67,88],[47,96],[28,85]] },
  { name: 'Медеу', x: 83, y: 61, outline: [[68,31],[94,33],[96,54],[92,76],[81,88],[67,88],[69,70],[71,57],[78,38]] },
];
const sample = {
  district: 'Әуезов',
  address: 'Абай даңғылы, аялдама маңы',
  description: 'Аялдама жанында жолдың оң жақ жолағында терең шұңқыр пайда болды. Көліктер оны айналып өтіп жатыр.',
};
const pageNames = ['submit', 'result', 'operator'];
const tones = { new: '#184f85', review: '#4879a7', active: '#749bc0', resolved: '#b8d2ea' };
const form = document.querySelector('#appeal-form');
const result = document.querySelector('#result-content');
const lookup = document.querySelector('#lookup-form');
const queueFilters = document.querySelector('#queue-filters');
const filter = queueFilters.elements.district;
const login = document.querySelector('#operator-login');
const lock = document.querySelector('#operator-lock');
const exportQueue = document.querySelector('#export-queue');
const dashboardStatus = document.querySelector('#dashboard-status');
const dashboard = document.querySelector('#dashboard-content');
const dialog = document.querySelector('#operator-dialog');
const edit = document.querySelector('#edit-form');
const districtField = form.elements.district;

let settings;
let current = null;
let stage = 'empty';
let operatorCode = '';
let queueController;
let queryTimer;
let queueData;
let settingsRequest;
let submissionKey = '';
let previewURL;
const dateFormat = new Intl.DateTimeFormat('kk-KZ', {
  timeZone: 'Asia/Almaty', dateStyle: 'short', timeStyle: 'short',
});
let editingId;
let operatorRequest = 0;
let tablePage = 1;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function errorText(selector, message = '') {
  const box = document.querySelector(selector);
  box.textContent = message;
  box.hidden = !message;
}

async function apiResponse(path, options = {}) {
  const headers = new Headers(options.headers);
  if (operatorCode && path.startsWith('operator/')) headers.set('Authorization', 'Bearer ' + operatorCode);
  let response;
  try {
    response = await fetch('/api/' + path, { cache: 'no-store', ...options, headers });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new Error('Қосылым үзілді. Қайта әрекет жасап көріңіз.');
  }
  if (!response.ok) {
    const json = await response.json().catch(() => ({}));
    const error = new Error(typeof json.detail === 'string' ? json.detail : 'Сұрауды өңдеу мүмкін болмады. Қайта көріңіз.');
    error.status = response.status;
    throw error;
  }
  return response;
}

async function api(path, options) {
  const response = await apiResponse(path, options);
  return response.json();
}

function jsonRequest(method, content) {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(content) };
}

function downloadFile(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = element('a');
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function dateLabel(value) {
  return dateFormat.format(new Date(value.replace(' ', 'T') + 'Z'));
}

function renderHistory(list, events, operatorMode = false) {
  for (const event of events) {
    const item = element('li');
    const title = event.kind === 'assignment' ? 'Санат немесе басымдық жаңарды' : settings.statuses[event.status];
    item.append(element('strong', title));
    if (event.occurred_at) {
      const time = element('time', dateLabel(event.occurred_at));
      time.dateTime = event.occurred_at.replace(' ', 'T') + 'Z';
      item.append(time);
    } else {
      item.append(element('span', 'Алдыңғы жазба · уақыты белгісіз', 'hint'));
    }
    if (operatorMode && event.category && event.priority) {
      item.append(element('span', settings.categories[event.category] + ' · ' + settings.priorities[event.priority], 'hint'));
    }
    list.append(item);
  }
  list.scrollTop = list.scrollHeight;
}

function ensureSettings() {
  if (!settingsRequest) {
    settingsRequest = loadSettings().catch(error => {
      settingsRequest = null;
      throw error;
    });
  }
  return settingsRequest;
}

function choices(select, entries) {
  for (const [value, label] of entries) {
    const option = element('option', label);
    option.value = value;
    select.append(option);
  }
}

async function loadSettings() {
  settings = await api('settings');
  const districts = settings.districts.map(name => [name, name]);
  choices(districtField, districts);
  choices(filter, districts);
  choices(queueFilters.elements.status, Object.entries(settings.statuses));
  choices(queueFilters.elements.category, [...Object.entries(settings.categories), ['unassigned', 'Анықталмады']]);
  choices(queueFilters.elements.priority, [...Object.entries(settings.priorities), ['unassigned', 'Белгіленбеді']]);
  choices(edit.elements.category, [['', 'Санатты таңдаңыз'], ...Object.entries(settings.categories)]);
  choices(edit.elements.priority, [['', 'Басымдықты таңдаңыз'], ...Object.entries(settings.priorities)]);
  choices(edit.elements.status, Object.entries(settings.statuses));
  updatePhoto();
}

function panelState(container, title, message, action) {
  const panel = element('section', '', 'panel state-panel');
  if (!action && /жатыр/.test(title)) {
    const spinner = element('span', '', 'spinner');
    spinner.setAttribute('aria-hidden', 'true');
    panel.append(spinner);
  }
  panel.append(element('h2', title), element('p', message));
  if (action) panel.append(action);
  container.replaceChildren(panel);
}

function toForm(label) {
  const link = element('a', label, 'button secondary');
  link.href = '#submit';
  return link;
}

function renderResult() {
  lookup.hidden = stage === 'loading';
  if (stage === 'empty') {
    panelState(result, 'Нәтиже әлі жоқ', 'Жаңа өтініш беріңіз немесе бұрынғы өтініштің кодын енгізіңіз.', toForm('Өтініш беру'));
    return;
  }
  if (stage === 'loading') {
    panelState(result, 'Өтініш өңделіп жатыр', 'Нәтиже дайын болғанда осы бетте көрсетіледі.');
    return;
  }
  if (stage === 'error') {
    panelState(result, 'Талдау аяқталмады', current.message, toForm('Нысанға оралу'));
    return;
  }
  const item = current;
  const needsReview = item.status === 'review';
  const content = document.querySelector('#result-template').content.cloneNode(true);
  const values = {
    id: item.number,
    status: settings.statuses[item.status],
    category: settings.categories[item.category] || 'Анықталмады',
    priority: settings.priorities[item.priority] || 'Тексерілген соң',
    service: item.service || 'Тексерілген соң',
    next: item.next_action,
  };
  for (const [key, value] of Object.entries(values)) {
    content.querySelector('[data-' + key + ']').textContent = value;
  }
  const code = content.querySelector('[data-code]');
  code.value = item.code;
  lookup.elements.code.value = item.code;
  const copy = content.querySelector('[data-copy]');
  copy.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(code.value);
      copy.textContent = 'Код көшірілді';
    } catch {
      code.focus();
      code.select();
    }
  });
  content.querySelector('[data-receipt]').addEventListener('click', () => {
    const text = [
      'Smart City — өтініш түбіртегі',
      'Өтініш: ' + item.number,
      'Бақылау коды: ' + item.code,
      'Тіркелген уақыт: ' + dateLabel(item.created_at),
      'Мәртебе: ' + settings.statuses[item.status],
      'Кодты «Нәтиже» бетінде енгізіңіз.',
    ].join('\n');
    downloadFile(new Blob([text], { type: 'text/plain;charset=utf-8' }), item.number + '.txt');
  });
  const reason = content.querySelector('[data-reason]');
  reason.hidden = !item.priority_reason;
  reason.textContent = item.priority_reason || '';
  const confidence = content.querySelector('[data-confidence]');
  confidence.textContent = item.confidence === null ? '' : 'Бастапқы модель сенімі · ' + Math.round(100 * item.confidence) + '%';
  content.querySelector('[data-status]').classList.toggle('resolved', !needsReview && item.status === 'resolved');
  const photoNote = content.querySelector('[data-photo]');
  photoNote.hidden = !item.photo_note;
  photoNote.textContent = item.photo_note ? 'Фото · ' + item.photo_note : '';
  result.replaceChildren(content);
  const history = result.querySelector('[data-history]');
  renderHistory(history, item.history);
  if (item.already_received) {
    result.querySelector('.result-fields').before(element('p', 'Бұл өтініш бұрын тіркелген. Сол бақылау коды сақталды.', 'hint'));
  }
}

function mapDistricts(map, selection, counts) {
  const canvas = element('canvas');
  canvas.width = 1000;
  canvas.height = 400;
  canvas.setAttribute('aria-hidden', 'true');
  map.append(canvas);
  const context = canvas.getContext('2d');
  context.lineJoin = 'round';
  context.lineWidth = 4;
  for (const [index, { name, x, y, outline }] of districts.entries()) {
    const count = counts[name] || 0;
    const active = selection === name;
    context.beginPath();
    for (const [index, [px, py]] of outline.entries()) {
      if (index === 0) context.moveTo(px * 10, py * 4);
      else context.lineTo(px * 10, py * 4);
    }
    context.closePath();
    context.fillStyle = active ? '#b8d2ea' : count > 2 ? '#d1e2f1' : '#e9f1f8';
    context.fill();
    context.strokeStyle = '#fff';
    context.stroke();
    const marker = element('button', '', 'district');
    marker.type = 'button';
    marker.style.left = x + '%';
    marker.style.top = y + '%';
    marker.setAttribute('aria-pressed', String(active));
    marker.append(element('span', name), element('strong', String(count)));
    marker.addEventListener('click', () => {
      filter.value = active ? '' : name;
      tablePage = 1;
      refreshDashboard().then(updated => {
        if (updated) dashboard.querySelectorAll('.district')[index]?.focus();
      });
    });
    map.append(marker);
  }
}

function chartCategories(chart, counts) {
  const categories = [...Object.entries(settings.categories)];
  if (counts.unassigned) categories.push(['unassigned', 'Анықталмады']);
  const labels = categories.map(([, label]) => label);
  const values = categories.map(([key]) => counts[key] || 0);
  chart.setAttribute('role', 'img');
  chart.setAttribute('aria-label', labels.map((label, index) => label + ': ' + values[index]).join(', '));
  Plotly.newPlot(chart, [{
    type: 'bar', orientation: 'h', x: values, y: labels,
    marker: { color: '#184f85' }, text: values.map(String), textposition: 'outside',
    cliponaxis: false, hoverinfo: 'skip',
  }], {
    margin: { l: 116, r: 23, t: 4, b: 5 }, height: 164, bargap: .46,
    font: { family: 'DejaVu Local', size: 11, color: '#182b3d' },
    xaxis: { visible: false, range: [0, Math.max(...values, 1) * 1.18], fixedrange: true },
    yaxis: { autorange: 'reversed', fixedrange: true },
  }, { displayModeBar: false, staticPlot: true, responsive: true });
}

function renderDashboard(data) {
  const content = document.querySelector('#dashboard-template').content.cloneNode(true);
  const counts = data.totals.status;
  const stat = { total: data.total, ...Object.fromEntries(Object.keys(tones).map(key => [key, counts[key] || 0])) };
  for (const [key, count] of Object.entries(stat)) {
    const destination = content.querySelector('[data-stat="' + key + '"]');
    const filterValue = key === 'total' ? '' : key;
    const button = element('button', String(count));
    button.type = 'button';
    button.setAttribute('aria-label', (settings.statuses[key] || 'Барлық мәртебе') + ': ' + count);
    button.setAttribute('aria-pressed', String(queueFilters.elements.status.value === filterValue));
    button.addEventListener('click', () => {
      queueFilters.elements.status.value = filterValue;
      tablePage = 1;
      refreshDashboard().then(updated => {
        if (updated) dashboard.querySelector('[data-stat="' + key + '"] button')?.focus();
      });
    });
    destination.append(button);
  }
  const progress = content.querySelector('.status-progress');
  const legend = content.querySelector('.status-legend');
  progress.setAttribute('aria-label', Object.keys(tones).map(key => settings.statuses[key] + ': ' + stat[key]).join(', '));
  for (const key of Object.keys(tones)) {
    const segment = element('span');
    segment.style.flexBasis = (100 * stat[key] / (data.total || 1)) + '%';
    segment.style.background = tones[key];
    if (stat[key]) progress.append(segment);
    legend.append(element('li', settings.statuses[key] + ' · ' + stat[key]));
  }
  mapDistricts(content.querySelector('.district-map'), filter.value, data.districts);

  const table = content.querySelector('table');
  const body = table.querySelector('tbody');
  const headers = [...table.querySelectorAll('th')].map(header => header.textContent);
  for (const item of data.rows) {
    const line = element('tr');
    line.setAttribute('role', 'row');
    const open = element('button', 'SC-' + String(item.id).padStart(3, '0'), 'appeal-link');
    open.type = 'button';
    open.addEventListener('click', () => openAppeal(item.id));
    const id = element('div');
    id.append(open, element('time', dateLabel(item.created_at), 'appeal-date'));
    [
      id,
      document.createTextNode(item.district),
      document.createTextNode(settings.categories[item.category] || 'Анықталмады'),
      document.createTextNode(settings.priorities[item.priority] || 'Белгіленбеді'),
      element('span', settings.statuses[item.status], 'chip ' + item.status),
    ].forEach((node, index) => {
      const cell = element('td');
      cell.setAttribute('role', 'cell');
      cell.dataset.label = headers[index];
      cell.append(node);
      line.append(cell);
    });
    body.append(line);
  }
  const start = (data.page - 1) * data.page_size;
  table.hidden = !data.rows.length;
  content.querySelector('.table-empty').hidden = Boolean(data.rows.length);
  content.querySelector('[data-count]').textContent = data.rows.length
    ? (start + 1) + '–' + (start + data.rows.length) + ' / ' + data.total
    : '0 / 0';
  const controls = content.querySelector('.page-controls');
  controls.hidden = data.pages === 1;
  for (const [selector, delta, disabled] of [
    ['[data-prev]', -1, data.page === 1],
    ['[data-next-page]', 1, data.page === data.pages],
  ]) {
    const button = controls.querySelector(selector);
    button.disabled = disabled;
    button.addEventListener('click', () => {
      tablePage = data.page + delta;
      refreshDashboard().then(updated => {
        if (updated) dashboard.querySelector(selector + ':not(:disabled), .page-controls button:not(:disabled)')?.focus();
      });
    });
  }
  const previousPlot = dashboard.querySelector('.category-chart');
  if (previousPlot) Plotly.purge(previousPlot);
  dashboard.replaceChildren(content);
  chartCategories(dashboard.querySelector('.category-chart'), data.totals.category);
}

function queueParams() {
  return new URLSearchParams(new FormData(queueFilters));
}

function showLogin(message = '') {
  operatorCode = '';
  queueData = null;
  dashboard.replaceChildren();
  dashboardStatus.textContent = '';
  queueFilters.hidden = true;
  lock.hidden = true;
  login.hidden = false;
  login.reset();
  errorText('#operator-login-error', message);
  login.elements.token.focus();
}

async function refreshDashboard() {
  const request = ++operatorRequest;
  queueController?.abort();
  queueController = new AbortController();
  const signal = queueController.signal;
  dashboard.setAttribute('aria-busy', 'true');
  exportQueue.disabled = true;
  dashboardStatus.textContent = 'Өтініштер жүктеліп жатыр…';
  try {
    await ensureSettings();
    if (request !== operatorRequest) return false;
    if (settings.operator_protected && !operatorCode) {
      showLogin();
      return false;
    }
    const params = queueParams();
    params.set('page', tablePage);
    const received = await api('operator/queue?' + params, { signal });
    if (request !== operatorRequest) return false;
    queueData = received;
    tablePage = received.page;
    login.hidden = true;
    lock.hidden = !settings.operator_protected;
    queueFilters.hidden = false;
    dashboardStatus.textContent = '';
    renderDashboard(received);
    exportQueue.disabled = !received.total;
    return true;
  } catch (error) {
    if (request !== operatorRequest || error.name === 'AbortError') return false;
    if (error.status === 401) {
      showLogin(error.message);
      return false;
    }
    const retry = element('button', 'Қайта жүктеу', 'button secondary');
    retry.addEventListener('click', refreshDashboard);
    dashboardStatus.textContent = '';
    panelState(dashboard, 'Панель жүктелмеді', error.message, retry);
    return false;
  } finally {
    if (request === operatorRequest) dashboard.removeAttribute('aria-busy');
  }
}

function applyFilters() {
  clearTimeout(queryTimer);
  tablePage = 1;
  refreshDashboard();
}

queueFilters.addEventListener('submit', event => {
  event.preventDefault();
  applyFilters();
});
queueFilters.addEventListener('change', event => {
  if (event.target.tagName === 'SELECT') applyFilters();
});
queueFilters.elements.query.addEventListener('input', () => {
  exportQueue.disabled = true;
  clearTimeout(queryTimer);
  queryTimer = setTimeout(applyFilters, 250);
});
queueFilters.addEventListener('reset', () => {
  setTimeout(applyFilters, 0);
});
exportQueue.addEventListener('click', async () => {
  exportQueue.disabled = true;
  try {
    const response = await apiResponse('operator/export.csv?' + queueParams());
    downloadFile(await response.blob(), 'smartcity-appeals.csv');
    dashboardStatus.textContent = 'CSV дайын.';
  } catch (error) {
    dashboardStatus.textContent = error.message;
    if (error.status === 401) showLogin(error.message);
  } finally {
    exportQueue.disabled = !queueData?.total;
  }
});
login.addEventListener('submit', event => {
  event.preventDefault();
  operatorCode = login.elements.token.value;
  login.reset();
  refreshDashboard();
});
lock.addEventListener('click', () => {
  operatorRequest += 1;
  queueController?.abort();
  showLogin();
});

async function openAppeal(id) {
  editingId = id;
  if (!dialog.open) dialog.showModal();
  edit.hidden = true;
  document.querySelector('#edit-loading').hidden = false;
  errorText('#edit-error');
  document.querySelector('#reload-edit').hidden = true;
  document.querySelector('#edit-history-box').hidden = true;
  try {
    const item = await api('operator/appeals/' + id);
    if (editingId !== id || !dialog.open) return;
    document.querySelector('#edit-title').textContent = 'Өтініш SC-' + String(id).padStart(3, '0');
    document.querySelector('#edit-address').textContent = item.district + ' ауданы, ' + item.address;
    document.querySelector('#edit-description').textContent = item.description;
    edit.elements.category.value = item.category || '';
    edit.elements.priority.value = item.priority || '';
    edit.elements.status.value = item.status;
    edit.elements.version.value = item.version;
    const history = document.querySelector('#edit-history');
    history.replaceChildren();
    renderHistory(history, item.history, true);
    document.querySelector('#edit-history-box').hidden = !item.history.length;
    edit.hidden = false;
  } catch (error) {
    errorText('#edit-error', error.message);
  } finally {
    document.querySelector('#edit-loading').hidden = true;
  }
}

edit.addEventListener('submit', async event => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(edit));
  const submit = edit.querySelector('button[type=submit]');
  submit.disabled = true;
  errorText('#edit-error');
  try {
    await api('operator/appeals/' + editingId, jsonRequest('PATCH', values));
    dialog.close();
    refreshDashboard();
  } catch (error) {
    errorText('#edit-error', error.message);
    if (error.status === 409) document.querySelector('#reload-edit').hidden = false;
  } finally {
    submit.disabled = false;
  }
});

function showPage(focus = false) {
  const route = location.hash.slice(1);
  if (route === 'main') {
    document.querySelector('#main').focus();
    return;
  }
  const page = pageNames.includes(route) ? route : 'submit';
  for (const name of pageNames) document.getElementById(name).hidden = name !== page;
  for (const link of document.querySelectorAll('nav [data-page]')) {
    if (link.dataset.page === page) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  if (page === 'result') renderResult();
  if (page === 'operator') refreshDashboard();
  else {
    operatorRequest += 1;
    queueController?.abort();
    clearTimeout(queryTimer);
  }
  if (focus) {
    window.scrollTo(0, 0);
    document.getElementById(page + '-title').focus({ preventScroll: true });
  }
}

function updatePhoto() {
  const file = form.elements.photo.files[0];
  const provider = settings?.photo_provider;
  const preview = document.querySelector('#photo-preview');
  if (previewURL) URL.revokeObjectURL(previewURL);
  previewURL = file && file.size <= 5 * 1024 * 1024 && ['image/jpeg','image/png','image/webp'].includes(file.type)
    ? URL.createObjectURL(file)
    : null;
  if (previewURL) preview.src = previewURL;
  else preview.removeAttribute('src');
  preview.hidden = !previewURL;
  document.querySelector('#photo-name').textContent = file?.name || 'Файл таңдалмады';
  document.querySelector('#photo-consent').hidden = !(file && provider);
  if (provider) {
    const service = provider === 'gemini' ? 'Google Gemini' : 'OpenAI';
    document.querySelector('#photo-consent-text').textContent =
      'Фотосуретті талдау үшін ' + service + ' қызметіне жіберуге келісемін.';
    form.elements.consent.value = provider;
  }
  form.elements.consent.checked = false;
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  const button = form.querySelector('button[type=submit]');
  const data = new FormData(form);
  errorText('#form-error');
  if (data.get('address').trim().length < 4 || data.get('description').trim().length < 8) {
    errorText('#form-error', 'Мекенжайды және мәселенің толық сипаттамасын жазыңыз.');
    return;
  }
  const photo = data.get('photo');
  if (photo?.name && photo.size > 5 * 1024 * 1024) {
    errorText('#form-error', 'Фотосурет көлемі 5 МБ-тан аспауы керек.');
    return;
  }
  if (!photo?.name) data.delete('photo');
  submissionKey ||= crypto.randomUUID();
  data.set('request_key', submissionKey);
  button.disabled = true;
  stage = 'loading';
  location.hash = 'result';
  renderResult();
  try {
    await ensureSettings();
    current = await api('appeals', { method: 'POST', body: data });
    stage = 'success';
  } catch (error) {
    current = { message: error.message };
    stage = 'error';
  } finally {
    button.disabled = false;
    renderResult();
  }
});

lookup.addEventListener('submit', async event => {
  event.preventDefault();
  const code = lookup.elements.code.value.trim().toLowerCase();
  const button = lookup.querySelector('button[type=submit]');
  errorText('#lookup-error');
  if (!/^[0-9a-f]{16}$/.test(code)) {
    errorText('#lookup-error', 'Өтініштің 16 таңбалы кодын жазыңыз.');
    return;
  }
  button.disabled = true;
  try {
    await ensureSettings();
    current = await api('appeals/track', jsonRequest('POST', { code }));
    stage = 'success';
    renderResult();
  } catch (error) {
    errorText('#lookup-error', error.message);
  } finally {
    button.disabled = false;
  }
});

ensureSettings().catch(error => errorText('#form-error', error.message));
document.querySelector('#example').addEventListener('click', async () => {
  try {
    await ensureSettings();
    for (const [name, value] of Object.entries(sample)) form.elements[name].value = value;
    submissionKey = '';
    updateLength();
    errorText('#form-error');
    form.elements.description.focus();
  } catch (error) {
    errorText('#form-error', error.message);
  }
});
result.addEventListener('click', event => {
  if (!event.target.closest('[data-new-appeal]')) return;
  form.reset();
  submissionKey = '';
  updateLength();
  updatePhoto();
});
form.elements.photo.addEventListener('change', updatePhoto);
document.querySelector('#photo-preview').addEventListener('error', event => {
  event.target.hidden = true;
});
function updateLength() {
  document.querySelector('#description-length').textContent = form.elements.description.value.length + ' / 1000';
}
form.addEventListener('input', () => {
  submissionKey = '';
  updateLength();
});
document.querySelector('#reload-edit').addEventListener('click', () => openAppeal(editingId));
document.querySelector('#close-edit').addEventListener('click', () => dialog.close());
window.addEventListener('hashchange', () => showPage(true));
showPage();
