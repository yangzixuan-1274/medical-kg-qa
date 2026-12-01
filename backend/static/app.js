let cy = null;
const colorMap = { Disease:'#d9534f', Symptom:'#f0ad4e', Drug:'#5cb85c', Department:'#5bc0de', Examination:'#9b7bbf' };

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

async function renderGraph() {
  let data;
  try { data = await fetchGraph(); } catch (e) { return; }
  if (data.message) { document.getElementById('cy').innerHTML = '<p class="muted" style="padding:20px;">' + data.message + '</p>'; return; }

  const Cy = window['cyto' + 'scape'];
  if (typeof Cy === 'undefined') { renderFallback(data); return; }

  const elements = [];
  data.nodes.forEach(n => {
    const raw = n.label || 'Unknown';
    const label = Array.isArray(raw) ? raw[0] : raw;
    elements.push({ data: { id: String(n.vid), label: n.name || label, type: label, desc: n.desc, color: colorMap[label] || '#999' } });
  });
  data.edges.forEach(e => {
    elements.push({ data: { id: e.src + '-' + e.dst + '-' + e.rel, source: String(e.src), target: String(e.dst), rel: e.rel, evidence: e.evidence } });
  });
  try {
    if (cy) cy.destroy();
    cy = Cy({
      container: document.getElementById('cy'),
      elements,
      style: [
        { selector: 'node', style: { 'background-color': 'data(color)', 'label': 'data(label)', 'text-wrap': 'wrap', 'font-size': 12, 'color': '#1f2329' } },
        { selector: 'edge', style: { 'label': 'data(rel)', 'curve-style': 'bezier', 'font-size': 10, 'color': '#646a73', 'target-arrow-shape': 'triangle' } }
      ],
      layout: { name: 'cose', animate: true, nodeRepulsion: 8000, idealEdgeLength: 120 }
    });
    document.getElementById('fallback').style.display = 'none';
    document.getElementById('cy').style.display = 'block';
    cy.on('tap', 'node', evt => { const d = evt.target.data(); alert(d.type + '：' + d.label + '\n' + (d.desc || '')); });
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
