const portfolioMessages = JSON.parse(document.documentElement.dataset.copy || '{}');

function portfolioCopy(message, values = {}) {
  return (portfolioMessages[message] || message).replace(/\{(\w+)\}/g, (match, key) => values[key] ?? match);
}

for (const picker of document.querySelectorAll('.language-picker')) {
  const closeOutside = event => {
    if (picker.open && !picker.contains(event.target)) picker.open = false;
  };
  document.addEventListener('click', closeOutside);
  document.addEventListener('focusin', closeOutside);
  picker.addEventListener('keydown', event => {
    if (event.key === 'Escape' && picker.open) {
      picker.open = false;
      picker.querySelector('summary').focus();
    }
  });
}

// Keep shared homepage sections when switching to or from the custom Korean layout.
if (document.getElementById('opengo')) {
  const links = document.querySelectorAll('header a[hreflang]');
  const sections = new Set(['#main', '#work', '#opengo', '#about', '#contact']);
  function syncSection() {
    const hash = sections.has(location.hash) ? location.hash : '';
    for (const link of links) link.hash = hash;
    const project = document.querySelector('details#opengo');
    if (hash === '#opengo' && project) project.open = true;
  }
  syncSection();
  window.addEventListener('hashchange', syncSection);
}
