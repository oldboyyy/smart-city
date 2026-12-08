'use strict';

const pageNames = ['submit', 'result', 'operator'];
const categories = ['Жол жабыны', 'Қоқыс', 'Жарық', 'Сумен қамту', 'Жылумен қамту'];
const statuses = { new: 'Жаңа', active: 'Қаралуда', resolved: 'Орындалды', review: 'Қолмен тексеріледі' };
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
const rows = [
  ['SC-014', 'Әуезов', 0, 'Жоғары', 'active'],
  ['SC-013', 'Алмалы', 2, 'Орташа', 'new'],
  ['SC-012', 'Медеу', 3, 'Жоғары', 'active'],
  ['SC-011', 'Бостандық', 1, 'Орташа', 'resolved'],
  ['SC-010', 'Алатау', 4, 'Жоғары', 'new'],
  ['SC-009', 'Жетісу', 0, 'Орташа', 'resolved'],
  ['SC-008', 'Түрксіб', 0, 'Орташа', 'active'],
  ['SC-007', 'Алмалы', 1, 'Орташа', 'resolved'],
  ['SC-006', 'Бостандық', 2, 'Орташа', 'active'],
  ['SC-005', 'Әуезов', 0, 'Орташа', 'resolved'],
  ['SC-004', 'Жетісу', 3, 'Жоғары', 'new'],
  ['SC-003', 'Алатау', 1, 'Орташа', 'resolved'],
  ['SC-002', 'Алмалы', 2, 'Орташа', 'resolved'],
  ['SC-001', 'Медеу', 0, 'Орташа', 'resolved'],
];
const sample = {
  district: 'Әуезов',
  address: 'Абай даңғылы, аялдама маңы',
  description: 'Аялдама жанында жолдың оң жақ жолағында терең шұңқыр пайда болды. Көліктер оны айналып өтіп жатыр.',
};
const form = document.querySelector('#appeal-form');
const error = document.querySelector('#form-error');
const result = document.querySelector('#result-content');
const filter = document.querySelector('#district-filter');
const dashboard = document.querySelector('#dashboard-content');

let submitted;
let stage = 'empty';
let timer;
let sequence = 14;

const resultStates = {
  empty: ['Нәтиже әлі жоқ', 'Санат пен басымдықты көру үшін өтініш жіберіңіз.', 'Өтініш беру'],
  loading: ['Өтініш талданып жатыр', 'Нәтиже дайын болғанда осы бетте көрсетіледі.', ''],
  error: ['Талдау аяқталмады', 'Өтініш нысанына оралып, қайта жіберіңіз.', 'Нысанға оралу'],
};

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function renderResult(preview) {
  const state = preview || stage;
  if (Object.hasOwn(resultStates, state)) {
    const [title, message, action] = resultStates[state];
    const panel = element('section', '', 'panel state-panel');
    if (state === 'loading') {
      const spinner = element('span', '', 'spinner');
      spinner.setAttribute('aria-hidden', 'true');
      panel.append(spinner);
    }
    panel.append(element('h2', title), element('p', message));
    if (action) {
      const returnLink = element('a', action, 'button secondary');
      returnLink.href = '#submit';
      panel.append(returnLink);
    }
    result.replaceChildren(panel);
    return;
  }

  const current = preview ? { ...sample, id: 'SC-014' } : submitted;
  const needsReview = state === 'review';
  const content = document.querySelector('#result-template').content.cloneNode(true);
  const values = {
    id: current.id,
    status: needsReview ? 'Қолмен тексеріледі' : 'Талданды',
    category: needsReview ? 'Анықталмады' : categories[0],
    priority: needsReview ? 'Тексерілген соң' : 'Жоғары',
    service: needsReview ? 'Тексерілген соң' : 'Жолдарды күтіп ұстау қызметі',
    next: needsReview
      ? 'Санатты сенімді анықтау мүмкін болмады. Оператор өтінішті қарап, жауапты қызметті белгілейді.'
      : 'Оператор жол қызметіне жолданатын өтінішті қарап, мекенжайды нақтылайды.',
    address: current.district + ' ауданы, ' + current.address,
    description: current.description,
    photo: current.photo,
  };
  for (const [key, value] of Object.entries(values)) {
    content.querySelector('[data-' + key + ']').textContent = value || '';
  }
  content.querySelector('[data-photo-row]').hidden = !current.photo;
  result.replaceChildren(content);
}

function renderDashboard() {
  const selection = filter.value;
  const filtered = rows.filter(row => !selection || row[1] === selection);
  const content = document.querySelector('#dashboard-template').content.cloneNode(true);
  const stats = { total: filtered.length };
  stats.new = filtered.filter(row => row[4] === 'new').length;
  stats.active = filtered.filter(row => ['active', 'review'].includes(row[4])).length;
  stats.resolved = filtered.filter(row => row[4] === 'resolved').length;
  for (const [key, count] of Object.entries(stats)) {
    content.querySelector('[data-stat="' + key + '"]').textContent = count;
  }

  const chart = content.querySelector('.bar-chart');
  const chartCategories = filtered.some(row => row[2] === categories.length)
    ? [...categories, 'Анықталмады']
    : categories;
  const counts = chartCategories.map((_, index) => filtered.filter(row => row[2] === index).length);
  const max = Math.max(...counts, 1);
  chartCategories.forEach((category, index) => {
    const item = element('li');
    const track = element('span', '', 'bar-track');
    const fill = element('span', '', 'bar-fill');
    fill.style.width = counts[index] / max * 100 + '%';
    track.setAttribute('aria-hidden', 'true');
    track.append(fill);
    item.append(element('span', category), track, element('strong', String(counts[index])));
    chart.append(item);
  });

  const map = content.querySelector('.district-map');
  const canvas = element('canvas');
  canvas.width = 1000;
  canvas.height = 400;
  canvas.setAttribute('aria-hidden', 'true');
  map.append(canvas);
  const context = canvas.getContext('2d');
  context.lineJoin = 'round';
  context.lineWidth = 4;
  for (const [index, { name, x, y, outline }] of districts.entries()) {
    const count = rows.filter(row => row[1] === name).length;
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
      renderDashboard();
      dashboard.querySelectorAll('.district')[index].focus();
    });
    map.append(marker);
  }

  const table = content.querySelector('table');
  const body = table.querySelector('tbody');
  const headers = [...table.querySelectorAll('th')].map(header => header.textContent);
  for (const [id, district, category, priority, status] of filtered.slice(0, 5)) {
    const line = element('tr');
    line.setAttribute('role', 'row');
    [id, district, categories[category] ?? 'Анықталмады', priority, statuses[status]].forEach((value, index) => {
      const cell = element('td');
      cell.setAttribute('role', 'cell');
      cell.dataset.label = headers[index];
      cell.append(index === 4 ? element('span', value, 'chip ' + status) : document.createTextNode(value));
      line.append(cell);
    });
    body.append(line);
  }
  table.hidden = filtered.length === 0;
  content.querySelector('.table-empty').hidden = filtered.length > 0;
  content.querySelector('[data-count]').textContent = 'Көрсетілгені ' + Math.min(5, filtered.length) + ' / ' + filtered.length;
  dashboard.replaceChildren(content);
}

function showPage(focus = false) {
  const [route, state] = location.hash.slice(1).split('/');
  if (route === 'main') {
    document.querySelector('#main').focus();
    return;
  }
  const page = pageNames.includes(route) ? route : 'submit';
  for (const id of pageNames) {
    document.getElementById(id).hidden = id !== page;
  }
  for (const link of document.querySelectorAll('nav [data-page]')) {
    if (link.dataset.page === page) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  if (page === 'result') renderResult(['empty', 'loading', 'error', 'review', 'success'].includes(state) ? state : '');
  if (page === 'operator') renderDashboard();
  if (focus) {
    window.scrollTo(0, 0);
    document.getElementById(page + '-title').focus({ preventScroll: true });
  }
}

document.querySelector('#example').addEventListener('click', () => {
  for (const [name, value] of Object.entries(sample)) form.elements[name].value = value;
  error.hidden = true;
  form.elements.description.focus();
});
form.elements.photo.addEventListener('change', () => {
  document.querySelector('#photo-name').textContent = form.elements.photo.files[0]?.name || 'Файл таңдалмады';
  error.hidden = true;
});
form.addEventListener('submit', event => {
  event.preventDefault();
  const address = form.elements.address.value.trim();
  const description = form.elements.description.value.trim();
  const photo = form.elements.photo.files[0];
  if (address.length < 4 || description.length < 8) {
    error.textContent = 'Мекенжайды және мәселенің толық сипаттамасын жазыңыз.';
    error.hidden = false;
    form.elements[address.length < 4 ? 'address' : 'description'].focus();
    return;
  }
  if (photo && (photo.size > 5 * 1024 * 1024 || !['image/jpeg', 'image/png', 'image/webp'].includes(photo.type))) {
    error.textContent = 'Көлемі 5 МБ-тан аспайтын JPG, PNG немесе WebP файлын таңдаңыз.';
    error.hidden = false;
    form.elements.photo.focus();
    return;
  }
  error.hidden = true;
  const district = form.elements.district.value;
  submitted = { id: 'SC-' + String(++sequence).padStart(3, '0'), district, address, description, photo: photo?.name };
  stage = 'loading';
  location.hash = 'result';
  showPage(true);
  clearTimeout(timer);
  timer = setTimeout(() => {
    stage = description === sample.description ? 'success' : 'review';
    const needsReview = stage === 'review';
    rows.unshift([
      submitted.id,
      district,
      needsReview ? categories.length : 0,
      needsReview ? 'Белгіленбеді' : 'Жоғары',
      needsReview ? 'review' : 'new',
    ]);
    if (location.hash === '#result') renderResult();
  }, 650);
});
result.addEventListener('click', event => {
  if (!event.target.closest('[data-new-appeal]')) return;
  form.reset();
  error.hidden = true;
  document.querySelector('#photo-name').textContent = 'Файл таңдалмады';
});
filter.addEventListener('change', renderDashboard);
window.addEventListener('hashchange', () => showPage(true));
showPage();
