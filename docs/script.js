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
    { label: 'Vault',        brief: 'Markdown notes',          text: 'Raw markdown notes, organised into numbered folders — from daily scratchpads to permanent knowledge.' },
    { label: 'Watcher',      brief: 'Detects file saves',      text: 'watch_vault.sh watches for saved files (with a 3-second debounce) and triggers re-indexing automatically.' },
    { label: 'Ingestion',    brief: 'Filters unchanged',       text: 'index_vault.py strips metadata and skips anything unchanged, using a content hash. Only new text moves forward.' },
    { label: 'Chunking',     brief: 'Splits into pieces',      text: 'Text is split into ~200-word pieces with a small overlap, so each piece stays meaningful and fits the model.' },
    { label: 'Embedding',    brief: 'Turns text into vectors', text: 'Each chunk becomes a number-vector that captures its meaning, computed locally with mxbai-embed-large.' },
    { label: 'Vector DB',    brief: 'Stores vectors',          text: 'Vectors are stored in a local ChromaDB index so similar chunks can be found instantly.' },
    { label: 'Retrieval',    brief: 'Finds matches',           text: 'Your question is embedded the same way, then the closest matching chunks are pulled out.' },
    { label: 'Synthesis',    brief: 'Answers with sources',    text: 'The AI answers using only those chunks and must cite each source and its match score.' },
    { label: 'Graph',        brief: 'Links related notes',     text: 'Related notes are auto-linked so you can see how your ideas connect.' },
  ];

  // Serpentine layout: 5 on top, 4 below.
  const POS = [
    [20, 20], [225, 20], [430, 20], [635, 20], [840, 20],
    [840, 200], [635, 200], [430, 200], [225, 200],
  ];

  // Which source/target handle pair each edge uses.
  // Top row (n0→n4): left→right. Vertical drop (n4→n5). Bottom row (n5→n8): right→left.
  const HANDLES = [
    ['sr', 'tl'], ['sr', 'tl'], ['sr', 'tl'], ['sr', 'tl'],
    ['sb', 'tt'],
    ['sl', 'tr'], ['sl', 'tr'], ['sl', 'tr'],
  ];

  function FlowNode({ data }) {
    const revealed = data.revealed;
    const active = data.active;
    const inner = {
      background: active ? '#262626' : '#141414',
      border: active ? '1px solid #f2f2f2' : '1px solid rgba(255,255,255,.22)',
      borderRadius: 12,
      padding: '10px 12px',
      width: 168,
      textAlign: 'center',
      cursor: 'pointer',
      boxShadow: active ? '0 0 24px rgba(255,255,255,.18)' : 'none',
      opacity: revealed ? 1 : 0,
      transform: revealed ? 'scale(1)' : 'scale(0.35)',
      transition: 'opacity .5s ease, transform .5s ease, border-color .3s ease',
    };
    const handleStyle = { background: 'transparent', border: 'none', width: 0, height: 0, opacity: 0 };
    return h('div', { style: inner, onClick: () => data.onSelect(data.index) }, [
      h('div', { style: { fontSize: 10, color: '#8a8a8a', letterSpacing: '.12em' } },
        String(data.index + 1).padStart(2, '0')),
      h('div', { style: { fontWeight: 700, color: '#f2f2f2', fontSize: 15, marginTop: 2 } },
        data.label),
      h('div', { style: { fontSize: 11, color: '#9a9a9a', marginTop: 2, lineHeight: 1.3 } },
        data.brief),
      h(RF.Handle, { type: 'source', position: RF.Position.Right, id: 'sr', style: handleStyle }),
      h(RF.Handle, { type: 'target', position: RF.Position.Left, id: 'tl', style: handleStyle }),
      h(RF.Handle, { type: 'source', position: RF.Position.Bottom, id: 'sb', style: handleStyle }),
      h(RF.Handle, { type: 'target', position: RF.Position.Top, id: 'tt', style: handleStyle }),
      h(RF.Handle, { type: 'source', position: RF.Position.Left, id: 'sl', style: handleStyle }),
      h(RF.Handle, { type: 'target', position: RF.Position.Right, id: 'tr', style: handleStyle }),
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
      sourceHandle: HANDLES[i][0],
      targetHandle: HANDLES[i][1],
      markerEnd: { type: RF.MarkerType.ArrowClosed, color: '#ffffff' },
      style: {
        stroke: '#ffffff',
        strokeWidth: 2,
        strokeDasharray: '7 6',
        opacity: i < visible ? 1 : 0.18,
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
          ]),
          h('div', { className: 'flow-tip' },
            `${cur.label} — ${cur.brief}`))),

      h('div', { className: 'flow-detail' }, [
        h('div', { className: 'flow-detail-num' }, `STEP ${focus + 1} OF ${STEPS.length}`),
        h('div', { className: 'flow-detail-title' }, cur.label),
        h('p', null, cur.text),
      ]),
    ]);
  }

  ReactDOM.render(h(FlowApp), document.getElementById('flow-app'));
})();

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

// ── Image lightbox (zoom on click) ────────────────────────────────────────
(function initLightbox() {
  const lb = document.getElementById('lightbox');
  const img = document.getElementById('lightbox-img');
  if (!lb || !img) return;

  let scale = 1;
  const MIN = 0.5;
  const MAX = 8;

  const apply = () => {
    img.style.transform = `scale(${scale})`;
  };

  const open = (src) => {
    scale = 1;
    img.src = src;
    img.style.transform = 'scale(1)';
    lb.classList.add('open');
    lb.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
  };

  const close = () => {
    lb.classList.remove('open');
    lb.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  };

  document.querySelectorAll('.gallery img').forEach((el) => {
    el.style.cursor = 'zoom-in';
    el.addEventListener('click', () => open(el.src));
  });

  lb.addEventListener('click', (e) => {
    if (e.target === lb || e.target.classList.contains('lightbox-close')) close();
  });

  lb.querySelectorAll('.lightbox-btn').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      scale += btn.dataset.zoom === 'in' ? 0.5 : -0.5;
      scale = Math.max(MIN, Math.min(MAX, scale));
      apply();
    });
  });

  lb.addEventListener('wheel', (e) => {
    e.preventDefault();
    scale += e.deltaY < 0 ? 0.25 : -0.25;
    scale = Math.max(MIN, Math.min(MAX, scale));
    apply();
  }, { passive: false });

  document.addEventListener('keydown', (e) => {
    if (!lb.classList.contains('open')) return;
    if (e.key === 'Escape') close();
    if (e.key === '+' || e.key === '=') { scale = Math.min(MAX, scale + 0.5); apply(); }
    if (e.key === '-') { scale = Math.max(MIN, scale - 0.5); apply(); }
  });
})();
