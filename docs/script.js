// ═══════════════════════════════════════════════════════════════════════════
// Second Brain – docs site script
// Interactive React Flow pipeline + Chart.js + evaluation + KaTeX
// ═══════════════════════════════════════════════════════════════════════════

const REDUCED = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// ── React Flow: unfold the pipeline node by node ──────────────────────────
// Uses React + ReactDOM + ReactFlow loaded via UMD CDN in index.html.
(function mountFlow() {
  if (!window.React || !window.ReactDOM || !window.ReactFlow || !document.getElementById('flow-app')) return;
  const { React, ReactDOM, ReactFlow: RF } = window;
  const h = React.createElement;

  const STEPS = [
    { label: 'Vault',        text: 'Raw markdown notes, organised into numbered folders — from daily scratchpads to permanent knowledge.' },
    { label: 'Watcher',      text: 'watch_vault.sh watches for saved files (with a 3-second debounce) and triggers re-indexing automatically.' },
    { label: 'Ingestion',    text: 'index_vault.py strips metadata and skips anything unchanged, using a content hash. Only new text moves forward.' },
    { label: 'Chunking',     text: 'Text is split into ~200-word pieces with a small overlap, so each piece stays meaningful and fits the model.' },
    { label: 'Embedding',    text: 'Each chunk becomes a number-vector that captures its meaning, computed locally with mxbai-embed-large.' },
    { label: 'Vector DB',    text: 'Vectors are stored in a local ChromaDB index so similar chunks can be found instantly.' },
    { label: 'Retrieval',    text: 'Your question is embedded the same way, then the closest matching chunks are pulled out.' },
    { label: 'Synthesis',    text: 'The AI answers using only those chunks and must cite each source and its match score.' },
    { label: 'Graph',        text: 'Related notes are auto-linked so you can see how your ideas connect.' },
  ];

  // Serpentine layout: 5 on top, 4 below.
  const POS = [
    [30, 20], [225, 20], [420, 20], [615, 20], [810, 20],
    [810, 190], [615, 190], [420, 190], [225, 190],
  ];

  function FlowNode({ data }) {
    const revealed = data.revealed;
    const active = data.active;
    const inner = {
      background: active ? '#262626' : '#141414',
      border: active ? '1px solid #f2f2f2' : '1px solid rgba(255,255,255,.22)',
      borderRadius: 12,
      padding: '10px 14px',
      width: 150,
      textAlign: 'center',
      cursor: 'pointer',
      boxShadow: active ? '0 0 24px rgba(255,255,255,.18)' : 'none',
      opacity: revealed ? 1 : 0,
      transform: revealed ? 'scale(1)' : 'scale(0.35)',
      transition: 'opacity .5s ease, transform .5s ease, border-color .3s ease',
    };
    return h('div', { style: inner, onClick: () => data.onSelect(data.index) }, [
      h('div', { style: { fontSize: 11, color: '#8a8a8a', letterSpacing: '.12em' } },
        String(data.index + 1).padStart(2, '0')),
      h('div', { style: { fontWeight: 700, color: '#f2f2f2', fontSize: 14, marginTop: 2 } },
        data.label),
    ]);
  }

  const nodeTypes = { flowNode: FlowNode };

  function FlowApp() {
    const [visible, setVisible] = React.useState(1);   // how many nodes revealed
    const [focus, setFocus] = React.useState(0);       // which node is explained
    const [playing, setPlaying] = React.useState(false);

    // Auto-play: reveal one node at a time.
    React.useEffect(() => {
      if (!playing) return;
      if (visible >= STEPS.length) { setPlaying(false); return; }
      const t = setInterval(() => {
        setVisible(v => Math.min(STEPS.length, v + 1));
        setFocus(f => Math.min(STEPS.length - 1, f + 1));
      }, REDUCED ? 1 : 1500);
      return () => clearInterval(t);
    }, [playing, visible]);

    const goTo = (i) => {
      setFocus(Math.max(0, Math.min(STEPS.length - 1, i)));
      setVisible(v => Math.max(v, i + 1));
    };
    const next = () => goTo(focus + 1);
    const prev = () => { setFocus(f => Math.max(0, f - 1)); };
    const togglePlay = () => setPlaying(p => !p);

    const nodes = STEPS.map((s, i) => ({
      id: `n${i}`,
      type: 'flowNode',
      position: { x: POS[i][0], y: POS[i][1] },
      data: {
        label: s.label,
        index: i,
        revealed: i < visible,
        active: i === focus,
        onSelect: goTo,
      },
    }));

    const edges = STEPS.slice(0, -1).map((_, i) => ({
      id: `e${i}`,
      source: `n${i}`,
      target: `n${i + 1}`,
      markerEnd: { type: RF.MarkerType.ArrowClosed, color: '#666' },
      style: {
        stroke: '#666',
        strokeWidth: 2,
        opacity: i + 1 < visible ? 1 : 0,
        transition: 'opacity .5s ease',
      },
    }));

    const cur = STEPS[focus];

    return h('div', { className: 'flow-root' }, [
      h('div', { className: 'flow-toolbar' }, [
        h('div', { className: 'flow-counter' },
          `Step ${String(focus + 1).padStart(2, '0')} / ${STEPS.length} · ${cur.label}`),
        h('div', { className: 'flow-btns' }, [
          h('button', { className: 'btn', onClick: prev, disabled: focus === 0 }, '← Back'),
          h('button', { className: 'btn btn-primary', onClick: togglePlay },
            playing ? '⏸ Pause' : '▶ Play'),
          h('button', { className: 'btn', onClick: () => { setPlaying(false); setFocus(0); setVisible(1); } },
            '↺ Reset'),
          h('button', { className: 'btn', onClick: next, disabled: focus === STEPS.length - 1 }, 'Next →'),
        ]),
      ]),

      h(RF.ReactFlowProvider, null,
        h('div', { className: 'flow-canvas' },
          h(RF.ReactFlow, {
            nodes,
            edges,
            nodeTypes,
            fitView: true,
            fitViewOptions: { padding: 0.2 },
            proOptions: { hideAttribution: false },
            nodesConnectable: false,
            elementsSelectable: false,
            minZoom: 0.4,
          }, [
            h(RF.Background, { color: '#2a2a2a', gap: 22 }),
            h(RF.Controls, { showInteractive: false }),
          ]))),

      h('div', { className: 'flow-detail' }, [
        h('div', { className: 'flow-detail-num' }, `STEP ${focus + 1} OF ${STEPS.length}`),
        h('div', { className: 'flow-detail-title' }, cur.label),
        h('p', null, cur.text),
      ]),
    ]);
  }

  ReactDOM.render(h(FlowApp), document.getElementById('flow-app'));
})();

// ── Interactive skill bar ─────────────────────────────────────────────────
const chartScript = document.createElement('script');
chartScript.src = 'https://cdn.jsdelivr.net/npm/chart.js';
chartScript.onload = renderChart;
document.head.appendChild(chartScript);

function renderChart() {
  fetch('data/skill_matrix.json')
    .then(r => r.json())
    .then(data => {
      const entries = Object.entries(data).sort((a, b) => b[1].score - a[1].score);
      const labels = entries.map(([k]) => k);
      const scores = entries.map(([, v]) => v.score);
      const ctx = document.getElementById('skillChart');
      if (!ctx) return;
      new Chart(ctx, {
        type: 'bar',
        data: {
          labels,
          datasets: [{
            label: 'Skill proficiency (0-5)',
            data: scores,
            backgroundColor: 'rgba(212,212,212,0.85)',
            borderColor: 'rgba(255,255,255,0.6)',
            borderWidth: 1,
          }],
        },
        options: {
          responsive: true,
          plugins: { legend: { display: false } },
          scales: {
            y: { beginAtZero: true, max: 5, grid: { color: 'rgba(255,255,255,0.08)' }, ticks: { color: '#9a9a9a' } },
            x: { grid: { display: false }, ticks: { color: '#d4d4d4' } },
          },
        },
      });
    })
    .catch(err => console.error('Failed to load skill matrix', err));
}

// ── Evaluation results (plain labels) ─────────────────────────────────────
fetch('data/eval_results.json')
  .then(r => r.json())
  .then(data => {
    const grid = document.getElementById('eval-results');
    if (!grid) return;
    const items = [
      ['precision_at_1', 'Right note found first', '%'],
      ['recall_at_5', 'Right note found in top 5', '%'],
      ['mrr', 'Avg. position quality (higher = better)'],
      ['ndcg_at_5', 'Ranking quality (higher = better)'],
      ['faithfulness', 'Answers grounded in a real note', '%'],
    ];
    const pct = (v) => `${(v * 100).toFixed(0)}%`;
    grid.innerHTML = items
      .map(([key, label, fmt]) => {
        const v = data[key];
        const display = typeof v === 'number' ? (fmt === '%' ? pct(v) : v.toFixed(3)) : '—';
        return `<div class="eval-card"><div class="metric">${display}</div><div class="label">${label}</div></div>`;
      })
      .join('');
  })
  .catch(() => {
    const grid = document.getElementById('eval-results');
    if (grid) grid.innerHTML = '<p>No evaluation results yet. Run <code>python3 scripts/evaluate_retrieval.py</code>.</p>';
  });

// ── KaTeX render ──────────────────────────────────────────────────────────
function renderKaTeX() {
  if (window.renderMathInElement) {
    renderMathInElement(document.body, { throwOnError: false });
  }
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', renderKaTeX);
} else {
  renderKaTeX();
}
window.addEventListener('load', renderKaTeX);
