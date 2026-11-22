const root = document.documentElement;
const toggle = document.querySelector('.toggle');

function updateTheme() {
  const dark = root.dataset.theme === 'dark';
  toggle?.setAttribute('aria-label', portfolioCopy(dark ? 'Switch to light mode' : 'Switch to dark mode'));
  toggle?.setAttribute('aria-pressed', String(dark));
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', getComputedStyle(document.body).backgroundColor);
}

updateTheme();
toggle?.addEventListener('click', () => {
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  try {
    localStorage.setItem('mp-direction-' + root.dataset.direction, root.dataset.theme);
  } catch {}
  updateTheme();
});

const questButtons = document.querySelectorAll('[data-quest]');
if (questButtons.length) {
  const link = document.querySelector('.quest-link');
  const quests = [
    {
      name: 'EUJobs',
      status: 'QUEST COMPLETE · SOLD',
      description: 'A focused place for careers in European affairs. Built and sold.',
      url: link.getAttribute('href'),
    },
    {
      name: 'GPTandME',
      status: 'OPEN SOURCE · LOCAL FIRST',
      description: 'A prompt counter for your AI conversations. Understand your habits while keeping your data on your own device.',
      url: 'https://github.com/MadanChaollaPark/gptandme',
    },
    {
      name: 'Sign Chat',
      status: 'EXPERIMENT · ACCESSIBILITY',
      description: 'Exploring webcam ASL fingerspelling as an interface to ChatGPT.',
      url: 'https://github.com/MadanChaollaPark/sign-chat',
    },
  ];
  for (const button of questButtons) {
    button.addEventListener('click', () => {
      const item = quests[Number(button.dataset.quest)];
      for (const choice of questButtons) {
        choice.setAttribute('aria-pressed', String(choice === button));
      }
      document.querySelector('.quest-name').textContent = item.name;
      document.querySelector('.quest-status').textContent = portfolioCopy(item.status);
      document.querySelector('.quest-description').textContent = portfolioCopy(item.description);
      link.href = item.url;
    });
  }
}
