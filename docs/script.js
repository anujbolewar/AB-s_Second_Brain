// ── Theme toggle ──────────────────────────────────────────────────────────
const saved = localStorage.getItem('theme');
const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
const theme = saved ?? (prefersDark ? 'dark' : 'light');
document.documentElement.dataset.theme = theme;

const btn = document.getElementById('theme-toggle');
btn.textContent = theme === 'dark' ? '☀️ Light' : '🌙 Dark';
btn.addEventListener('click', () => {
  const newTheme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = newTheme;
  localStorage.setItem('theme', newTheme);
  btn.textContent = newTheme === 'dark' ? '☀️ Light' : '🌙 Dark';
});

// ── Walkthrough controller ────────────────────────────────────────────────
const STEPS = [
  { label: 'Vault', pos: [50, 75] },
  { label: 'Watcher', pos: [150, 75] },
  { label: 'Ingestion', pos: [250, 75] },
  { label: 'Chunking', pos: [350, 75] },
  { label: 'Embedding', pos: [450, 75] },
  { label: 'Vector DB', pos: [550, 75] },
  { label: 'Retrieval', pos: [650, 75] },
  { label: 'Synthesis', pos: [750, 75] },
  { label: 'Graph', pos: [850, 75] },
];

const stepEls = Array.from(document.querySelectorAll('.step'));
const counter = document.getElementById('step-counter');
const prevBtn = document.getElementById('prev-step');
const nextBtn = document.getElementById('next-step');
const progressBar = document.querySelector('.wt-progress-bar');
const line = document.getElementById('pipe-line');
const nodesGroup = document.getElementById('nodes');
let current = 0;

// Build the SVG pipeline nodes.
function buildNodes() {
  STEPS.forEach((s, i) => {
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    g.style.cursor = 'pointer';
    g.addEventListener('click', () => goTo(i));

    const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    circle.setAttribute('cx', s.pos[0]);
    circle.setAttribute('cy', s.pos[1]);
    circle.setAttribute('r', 16);
    circle.setAttribute('class', 'pipe-node');

    const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    label.setAttribute('x', s.pos[0]);
    label.setAttribute('y', s.pos[1] - 26);
    label.setAttribute('class', 'pipe-label');
    label.textContent = s.label;

    const num = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    num.setAttribute('x', s.pos[0]);
    num.setAttribute('y', s.pos[1] + 4);
    num.setAttribute('class', 'pipe-step');
    num.textContent = i + 1;

    g.append(circle, label, num);
    nodesGroup.appendChild(g);
  });
}

function goTo(i) {
  current = Math.max(0, Math.min(STEPS.length - 1, i));
  stepEls.forEach((el, idx) => el.classList.toggle('active', idx === current));
  progressBar.style.width = `${((current + 1) / STEPS.length) * 100}%`;
  counter.textContent = `${current + 1} / ${STEPS.length}`;
  prevBtn.disabled = current === 0;
  nextBtn.disabled = current === STEPS.length - 1;

  // Light the pipeline nodes up to the current step.
  const nodes = nodesGroup.querySelectorAll('.pipe-node');
  const labels = nodesGroup.querySelectorAll('.pipe-label');
  nodes.forEach((n, idx) => n.classList.toggle('lit', idx <= current));
  labels.forEach((l, idx) => l.classList.toggle('lit', idx <= current));

  // Draw the connector line proportionally.
  const t = (current + 1) / STEPS.length;
  line.classList.add('drawn');
  line.style.strokeDashoffset = 4000 * (1 - t);
}

prevBtn.addEventListener('click', () => goTo(current - 1));
nextBtn.addEventListener('click', () => goTo(current + 1));
document.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowRight') goTo(current + 1);
  if (e.key === 'ArrowLeft') goTo(current - 1);
});

buildNodes();
goTo(0);

// ── Interactive Chart.js skill bar ────────────────────────────────────────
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
            label: 'Skill proficiency (0‑5)',
            data: scores,
            backgroundColor: 'rgba(0,102,204,0.6)',
            borderColor: 'rgba(0,102,204,1)',
            borderWidth: 1,
          }],
        },
        options: {
          responsive: true,
          plugins: { legend: { display: false } },
          scales: {
            y: { beginAtZero: true, max: 5 },
          },
        },
      });
    })
    .catch(err => console.error('Failed to load skill matrix', err));
}

// ── Evaluation results ────────────────────────────────────────────────────
fetch('data/eval_results.json')
  .then(r => r.json())
  .then(data => {
    const grid = document.getElementById('eval-results');
    const labels = {
      precision_at_1: 'Precision@1',
      precision_at_5: 'Precision@5',
      recall_at_5: 'Recall@5',
      mrr: 'MRR',
      ndcg_at_5: 'NDCG@5',
      map: 'MAP',
      faithfulness: 'Faithfulness',
    };
    grid.innerHTML = Object.entries(labels)
      .map(([key, label]) => {
        const v = data[key];
        const display = typeof v === 'number' ? v.toFixed(3) : '—';
        return `<div class="eval-card"><div class="metric">${display}</div><div class="label">${label}</div></div>`;
      })
      .join('');
  })
  .catch(() => {
    document.getElementById('eval-results').innerHTML = '<p>No evaluation results yet. Run <code>python3 scripts/evaluate_retrieval.py</code>.</p>';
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
