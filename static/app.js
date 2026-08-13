const updateButton = document.querySelector('#update-btn');
const updatePanel = document.querySelector('#update-panel');
const updateLabel = document.querySelector('#update-label');
const updatePercent = document.querySelector('#update-percent');
const progressBar = document.querySelector('#progress-bar');
const updateCounts = document.querySelector('#update-counts');

async function pollUpdate() {
  const response = await fetch('/api/update/status');
  const data = await response.json();
  if (!data.run) return;
  const run = data.run;
  updatePanel.classList.remove('hidden');
  updateButton.disabled = run.status === 'running';
  updateButton.classList.toggle('spinning', run.status === 'running');
  updateLabel.textContent = run.status === 'running' ? `Scanning ${run.current_source || 'sources'}…` : 'Update complete';
  updatePercent.textContent = `${run.progress}%`;
  progressBar.style.width = `${run.progress}%`;
  updateCounts.textContent = `${run.new_count} new · ${run.updated_count} updated · ${run.duplicate_count} already seen · ${run.failed_count} failed`;
  if (run.status === 'running') window.setTimeout(pollUpdate, 900);
  else window.setTimeout(() => window.location.reload(), 1100);
}

updateButton?.addEventListener('click', async () => {
  updateButton.disabled = true;
  updateButton.classList.add('spinning');
  updatePanel.classList.remove('hidden');
  updateLabel.textContent = 'Starting source scan…';
  try {
    await fetch('/api/update', { method: 'POST' });
    pollUpdate();
  } catch (error) {
    updateLabel.textContent = 'Could not start the update. Please try again.';
    updateButton.disabled = false;
  }
});

document.querySelector('#score-range')?.addEventListener('input', (event) => {
  document.querySelector('#score-output').textContent = event.target.value;
});

document.querySelector('#sort-select')?.addEventListener('change', (event) => {
  const url = new URL(window.location.href);
  url.searchParams.set('sort', event.target.value);
  window.location.href = url;
});

if (!updatePanel?.classList.contains('hidden')) pollUpdate();

