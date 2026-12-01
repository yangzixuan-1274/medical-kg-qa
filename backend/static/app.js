let cy = null;
let fullEls = [];
let nodeIndex = {};
const colorMap = { Disease:'#d9534f', Symptom:'#f0ad4e', Drug:'#5cb85c', Department:'#5bc0de', Examination:'#9b7bbf' };
const fullLayout = { name: 'cose', animate: true, nodeRepulsion: 8000, idealEdgeLength: 120 };

const graphStyle = [
  { selector: 'node', style: { 'background-color': 'data(color)', 'label': 'data(label)', 'text-wrap': 'wrap', 'font-size': 12, 'color': '#1f2329' } },
  { selector: 'node[center]', style: { 'z-index': 999, 'width': 38, 'height': 38, 'font-size': 12, 'font-weight': 'bold', 'color': '#ffffff', 'text-valign': 'center', 'text-halign': 'center', 'text-background-opacity': 0 } },
  { selector: 'edge', style: { 'label': 'data(rel)', 'curve-style': 'bezier', 'font-size': 9, 'color': '#646a73', 'target-arrow-shape': 'triangle', 'text-background-color': '#ffffff', 'text-background-opacity': 0.85, 'text-background-padding': 1 } }
];

document.querySelectorAll('nav button').forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.tab).classList.add('active');
    if (btn.dataset.tab === 'graph') renderGraph();
  };
});

async function fetchGraph() {
  const res = await fetch('/api/graph');
  return await res.json();
}

function renderFallback(data) {
  const fb = document.getElementById('fallback');
  const cyBox = document.getElementById('cy');
  cyBox.style.display = 'none';
  fb.style.display = 'block';
  const nodeById = {};
  data.nodes.forEach(n => {
    const raw = n.label || 'Unknown';
    const label = Array.isArray(raw) ? raw[0] : raw;
    nodeById[String(n.vid)] = { name: n.name || label, label };
  });
  const groups = {};
  data.edges.forEach(e => {
    const s = nodeById[String(e.src)];
    const t = nodeById[String(e.dst)];
    if (!s || !t) return;
    if (!groups[s.name]) groups[s.name] = { srcLabel: s.label, rows: [] };
    groups[s.name].rows.push({ rel: e.rel, t: t.name, tLabel: t.label, evidence: e.evidence, qa: e.qa_id });
  });
  const used = new Set(data.edges.flatMap(e => [String(e.src), String(e.dst)]));
  let html = '<div class="fallback-graph">';
  for (const src in groups) {
    const g = groups[src];
    html += '<div class="fb-group"><h4><span class="fb-node" style="background:' + (colorMap[g.srcLabel]||'#999') + '">' + src + '</span></h4>';
    g.rows.forEach(r => {
      html += '<div class="fb-row"><span class="fb-node" style="background:' + (colorMap[r.tLabel]||'#999') + '">' + r.t + '</span><span class="fb-edge">—' + r.rel + '—</span><div class="evidence">证据：' + (r.evidence || '—') + '（' + (r.qa || '') + '）</div></div>';
    });
    html += '</div>';
  }
  data.nodes.forEach(n => {
    const raw = n.label || 'Unknown';
    const label = Array.isArray(raw) ? raw[0] : raw;
    if (!used.has(String(n.vid))) {
      html += '<div class="fb-group"><h4><span class="fb-node" style="background:' + (colorMap[label]||'#999') + '">' + (n.name || label) + '</span></h4></div>';
    }
  });
  html += '</div>';
  fb.innerHTML = html;
}

function setBar(text) {
  const bar = document.getElementById('graph-bar');
  if (!text) { bar.style.display = 'none'; bar.innerHTML = ''; return; }
  bar.style.display = 'block';
  bar.innerHTML = text + ' <button id="graph-reset" style="margin-left:10px;padding:3px 10px;border:1px solid #e3e6ea;border-radius:6px;background:#f7f8fa;cursor:pointer;font-size:13px;">返回全图</button>';
  document.getElementById('graph-reset').onclick = () => { draw(fullEls, fullLayout); setBar(null); };
}

function draw(elements, layout, focusNode) {
  const Cy = window['cyto' + 'scape'];
  if (cy) { cy.destroy(); cy = null; }
  cy = Cy({ container: document.getElementById('cy'), elements, style: graphStyle, layout });
  cy.on('tap', 'node', evt => focus(evt.target.id()));
  cy.on('tap', evt => { if (evt.target === cy) { draw(fullEls, fullLayout); setBar(null); } });
}

function focus(id) {
  const node = nodeIndex[id];
  if (!node) return;
  const keep = new Set([id]);
  const edges = [];
  fullEls.forEach(e => {
    if (!e.data.source) return;
    if (e.data.source === id || e.data.target === id) {
      keep.add(e.data.source); keep.add(e.data.target); edges.push(e);
    }
  });
  const nodes = [];
  keep.forEach(k => {
    if (!nodeIndex[k]) return;
    const src = nodeIndex[k];
    nodes.push(k === id ? { data: Object.assign({}, src.data, { center: true }) } : src);
  });
  const label = node.data.type + '｜' + node.data.label;
  const desc = node.data.desc ? '｜' + node.data.desc : '';
  const hint = edges.length ? '｜邻居 ' + (nodes.length - 1) + ' 个、关系 ' + edges.length + ' 条' : '｜该节点在当前视图内没有关系';
  setBar(label + desc + hint);
  draw(nodes.concat(edges), {
    name: 'concentric', animate: true,
    concentric: n => (n.id() === id ? 100 : 10),
    levelWidth: () => 1, minNodeSpacing: 26, spacingFactor: 1.0,
    avoidOverlap: true, equidistant: true
  }, node);
}

async function renderGraph() {
  let data;
  try { data = await fetchGraph(); } catch (e) { return; }
  if (data.message) { document.getElementById('cy').innerHTML = '<p class="muted" style="padding:20px;">' + data.message + '</p>'; return; }

  const Cy = window['cyto' + 'scape'];
  if (typeof Cy === 'undefined') { renderFallback(data); return; }

  fullEls = [];
  nodeIndex = {};
  data.nodes.forEach(n => {
    const raw = n.label || 'Unknown';
    const label = Array.isArray(raw) ? raw[0] : raw;
    const el = { data: { id: String(n.vid), label: n.name || label, type: label, desc: n.desc, color: colorMap[label] || '#999' } };
    nodeIndex[el.data.id] = el;
    fullEls.push(el);
  });
  data.edges.forEach(e => {
    fullEls.push({ data: { id: e.src + '-' + e.dst + '-' + e.rel, source: String(e.src), target: String(e.dst), rel: e.rel, evidence: e.evidence } });
  });
  try {
    draw(fullEls, fullLayout);
    document.getElementById('fallback').style.display = 'none';
    document.getElementById('cy').style.display = 'block';
  } catch (err) {
    renderFallback(data);
  }
}

async function ask() {
  const q = document.getElementById('question').value.trim();
  if (!q) return;
  const res = await fetch('/api/ask', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ question: q }) });
  const data = await res.json();
  document.getElementById('cypher').textContent = data.cypher || '—';
  const box = document.getElementById('answers');
  if (data.message) box.innerHTML = '<p class="muted">' + data.message + '</p>';
  if (data.answers && data.answers.length) {
    const MAX = 10;
    const shown = data.answers.slice(0, MAX);
    box.innerHTML = shown.map(a => '<div class="answer-item">' +
      Object.entries(a).map(([k,v]) => '<div><span class="tag">' + k + '</span>' + (v ?? '') + '</div>').join('') +
      '</div>').join('');
    if (data.answers.length > MAX) {
      box.innerHTML += '<p class="muted">共返回 ' + data.answers.length + ' 条记录，此处仅展示前 ' + MAX + ' 条。</p>';
    }
  }
  if (data.review_status) box.innerHTML += '<p class="evidence">审核状态：' + data.review_status + '</p>';
}

async function loadSchema() {
  const res = await fetch('/api/schema'); const d = await res.json();
  document.getElementById('schema-nodes').innerHTML = '<tr><th>类型</th><th>含义</th></tr>' +
    d.nodes.map(n => '<tr><td>' + n.label + '</td><td>' + n.name + '</td></tr>').join('');
  document.getElementById('schema-rel').innerHTML = '<tr><th>关系</th><th>含义</th></tr>' +
    d.relations.map(r => '<tr><td>' + r.rel + '</td><td>' + r.desc + '</td></tr>').join('');
}

async function loadEvaluation() {
  const res = await fetch('/api/evaluation'); const d = await res.json();
  const fill = (id, rows) => {
    if (!rows || !rows.length) { document.getElementById(id).innerHTML = '<tr><td class="muted">暂无数据（待金标准标注后评测）</td></tr>'; return; }
    const cols = Object.keys(rows[0]);
    document.getElementById(id).innerHTML = '<tr>' + cols.map(c => '<th>' + c + '</th>').join('') + '</tr>' +
      rows.map(r => '<tr>' + cols.map(c => '<td>' + r[c] + '</td>').join('') + '</tr>').join('');
  };
  fill('eva-exp', d.experiments); fill('eva-ner', d.ner); fill('eva-re', d.re); fill('eva-err', d.errors);
}

loadSchema(); loadEvaluation(); renderGraph();
