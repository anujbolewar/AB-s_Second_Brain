// Initialise theme from localStorage or OS preference
const saved = localStorage.getItem('theme');
const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
const theme = saved ?? (prefersDark ? 'dark' : 'light');
document.documentElement.dataset.theme = theme;

// Toggle button
const btn = document.getElementById('theme-toggle');
btn.textContent = theme === 'dark' ? '☀️ Light' : '🌙 Dark';
btn.addEventListener('click', () => {
  const newTheme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = newTheme;
  localStorage.setItem('theme', newTheme);
  btn.textContent = newTheme === 'dark' ? '☀️ Light' : '🌙 Dark';
});

// Load Chart.js from CDN
const chartScript = document.createElement('script');
chartScript.src = 'https://cdn.jsdelivr.net/npm/chart.js';
chartScript.onload = renderChart;
document.head.appendChild(chartScript);

function renderChart() {
  fetch('data/skill_matrix.json')
    .then(r => r.json())
    .then(data => {
      const labels = Object.keys(data);
      const scores = labels.map(k => data[k].score);
      const ctx = document.getElementById('skillChart').getContext('2d');
      new Chart(ctx, {
        type: 'bar',
        data: {
          labels,
          datasets: [{
            label: 'Skill proficiency (0‑5)',
            data: scores,
            backgroundColor: 'rgba(0,102,204,0.6)',
            borderColor: 'rgba(0,102,204,1)',
            borderWidth: 1
          }]
        },
        options: {
          scales: {
            y: { beginAtZero: true, max: 5 }
          }
        }
      });
    })
    .catch(err => console.error('Failed to load skill matrix', err));
}
