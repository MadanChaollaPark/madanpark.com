const portfolioMessages = JSON.parse(document.documentElement.dataset.copy || '{}');

function portfolioCopy(message, values = {}) {
  return (portfolioMessages[message] || message).replace(/\{(\w+)\}/g, (match, key) => values[key] ?? match);
}

for (const picker of document.querySelectorAll('.language-picker')) {
  picker.addEventListener('keydown', event => {
    if (event.key === 'Escape' && picker.open) {
      picker.open = false;
      picker.querySelector('summary').focus();
    }
  });
}
