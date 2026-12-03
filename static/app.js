let state = {
  questions: [],
  topic: 'MathSprint',
  grade: 7,
  currentIndex: 0,
  answers: {},
  timed: true,
  remainingSec: 900,
  intervalId: null
};

const setupCard = document.getElementById('setupCard');
const quizCard = document.getElementById('quizCard');
const resultsCard = document.getElementById('resultsCard');
const timerBadge = document.getElementById('timerBadge');
const timerDisplay = document.getElementById('timerDisplay');
const gradeWarningBanner = document.getElementById('gradeWarningBanner');
const printableWorksheet = document.getElementById('printableWorksheet');

function formatTime(sec) {
  const s = Math.max(0, sec);
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

function typesetMath() {
  if (window.MathJax && typeof window.MathJax.typesetPromise === 'function') {
    window.MathJax.typesetPromise().catch(() => {});
  }
}

function stopTimer() {
  if (state.intervalId) {
    clearInterval(state.intervalId);
    state.intervalId = null;
  }
}

function showBanner(msg) {
  gradeWarningBanner.textContent = msg;
  gradeWarningBanner.classList.remove('hidden');
}

function hideBanner() {
  gradeWarningBanner.classList.add('hidden');
  gradeWarningBanner.textContent = '';
}

function goHome() {
  stopTimer();
  hideBanner();
  timerBadge.classList.add('hidden');
  quizCard.classList.add('hidden');
  resultsCard.classList.add('hidden');
  printableWorksheet.classList.add('hidden');
  setupCard.classList.remove('hidden');
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

function startTimer() {
  stopTimer();
  timerBadge.classList.remove('hidden', 'urgent');
  timerDisplay.textContent = formatTime(state.remainingSec);

  state.intervalId = setInterval(() => {
    state.remainingSec -= 1;
    timerDisplay.textContent = formatTime(state.remainingSec);
    if (state.remainingSec <= 120) {
      timerBadge.classList.add('urgent');
    }
    if (state.remainingSec <= 0) {
      stopTimer();
      submitSprint();
    }
  }, 1000);
}

function renderQuestion() {
  const q = state.questions[state.currentIndex];
  document.getElementById('topicPill').textContent = q.topic || 'MathSprint';
  document.getElementById('progressText').textContent =
    `Question ${state.currentIndex + 1} of ${state.questions.length}`;
  document.getElementById('questionPrompt').innerHTML = q.prompt;

  const hintBox = document.getElementById('hintBox');
  hintBox.classList.add('hidden');
  hintBox.textContent = q.hint || '';

  const optionsList = document.getElementById('optionsList');
  optionsList.innerHTML = '';

  const selectedVal = state.answers[q.id];
  q.options.forEach((opt) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'option-btn' + (selectedVal === opt ? ' selected' : '');
    btn.innerHTML = opt;
    btn.addEventListener('click', () => {
      state.answers[q.id] = opt;
      renderQuestion();
    });
    optionsList.appendChild(btn);
  });

  document.getElementById('prevBtn').disabled = state.currentIndex === 0;
  document.getElementById('nextBtn').disabled = state.currentIndex === state.questions.length - 1;
  typesetMath();
}

async function fetchSprintPayload() {
  const prompt = document.getElementById('promptInput').value;
  const grade = parseInt(document.getElementById('gradeSelect').value, 10);
  const count = parseInt(document.getElementById('countInput').value, 10) || 5;
  const timed = document.getElementById('timedToggle').checked;
  const minutes = parseInt(document.getElementById('minutesInput').value, 10) || 15;

  const res = await fetch('/api/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt, grade, count, timed, minutes })
  });
  const data = await res.json();
  if (!res.ok) {
    showBanner(data.error || 'Cannot generate sprint for this grade and prompt.');
    return null;
  }
  hideBanner();
  return data;
}

async function prepareAndPrintWorksheet(useExistingQuestions) {
  let questions = state.questions;
  let topic = state.topic;
  let grade = state.grade;

  if (!useExistingQuestions || !questions || questions.length === 0) {
    const data = await fetchSprintPayload();
    if (!data) return;
    questions = data.questions || [];
    topic = data.topic || 'MathSprint Worksheet';
    grade = data.grade || 7;
    state.questions = questions;
    state.topic = topic;
    state.grade = grade;
  }

  document.getElementById('wsSubtitle').textContent = `${topic} (${questions.length} Questions)`;
  const container = document.getElementById('wsQuestionsContainer');
  container.innerHTML = '';

  const letters = ['A', 'B', 'C', 'D'];
  const keyLines = ['<strong>Teacher Answer Key:</strong><br/>'];

  questions.forEach((q, idx) => {
    const itemDiv = document.createElement('div');
    itemDiv.className = 'ws-question-item';
    const optsHtml = (q.options || [])
      .map((opt, oIdx) => `<span><strong>(${letters[oIdx] || oIdx + 1})</strong> ${opt}</span>`)
      .join('');
    itemDiv.innerHTML = `
      <div class="ws-q-text">${idx + 1}. ${q.prompt}</div>
      <div class="ws-options-row">${optsHtml}</div>
      <div class="ws-work-space"></div>
    `;
    container.appendChild(itemDiv);
    keyLines.push(`<div>${idx + 1}. ${q.answer}</div>`);
  });

  document.getElementById('wsAnswerKey').innerHTML = keyLines.join('');
  printableWorksheet.classList.remove('hidden');

  if (window.MathJax && typeof window.MathJax.typesetPromise === 'function') {
    await window.MathJax.typesetPromise().catch(() => {});
  }
  window.print();
  printableWorksheet.classList.add('hidden');
}

async function submitSprint() {
  stopTimer();
  const res = await fetch('/api/grade', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      questions: state.questions,
      answers: state.answers
    })
  });
  const data = await res.json();

  quizCard.classList.add('hidden');
  resultsCard.classList.remove('hidden');

  document.getElementById('scoreSummary').textContent =
    `Score: ${data.score} / ${data.total} (${data.percentage}%)`;

  const reviewList = document.getElementById('reviewList');
  reviewList.innerHTML = '';

  data.results.forEach((item) => {
    const div = document.createElement('div');
    div.className = 'review-item ' + (item.isCorrect ? 'correct' : 'incorrect');
    const stepsHtml = (item.steps || []).map((st) => `<li>${st}</li>`).join('');
    div.innerHTML = `
      <div><strong class="status">${item.isCorrect ? 'Correct' : 'Incorrect'}</strong> — ${item.prompt}</div>
      <div class="muted">Your answer: ${item.userAnswer} | Correct answer: ${item.correctAnswer}</div>
      <ul>${stepsHtml}</ul>
    `;
    reviewList.appendChild(div);
  });

  typesetMath();
}

document.getElementById('setupForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const data = await fetchSprintPayload();
  if (!data) return;

  state.questions = data.questions || [];
  state.topic = data.topic || 'MathSprint';
  state.grade = data.grade || 7;
  state.currentIndex = 0;
  state.answers = {};
  state.timed = Boolean(data.timed);
  state.remainingSec = (data.minutes || 15) * 60;

  setupCard.classList.add('hidden');
  resultsCard.classList.add('hidden');
  quizCard.classList.remove('hidden');

  if (state.timed) {
    startTimer();
  } else {
    stopTimer();
    timerBadge.classList.add('hidden');
  }

  renderQuestion();
});

document.getElementById('downloadWorksheetSetupBtn').addEventListener('click', () => {
  prepareAndPrintWorksheet(false);
});

document.getElementById('downloadWorksheetQuizBtn').addEventListener('click', () => {
  prepareAndPrintWorksheet(true);
});

document.getElementById('downloadWorksheetResultsBtn').addEventListener('click', () => {
  prepareAndPrintWorksheet(true);
});

document.getElementById('homeBrandBtn').addEventListener('click', goHome);
document.getElementById('newSprintBtn').addEventListener('click', goHome);

document.getElementById('navAboutBtn').addEventListener('click', () => {
  goHome();
  const aboutEl = document.getElementById('aboutDetails');
  if (aboutEl) {
    aboutEl.scrollIntoView({ behavior: 'smooth' });
  }
});

document.getElementById('hintBtn').addEventListener('click', () => {
  const q = state.questions[state.currentIndex];
  const hintBox = document.getElementById('hintBox');
  hintBox.textContent = q.hint || 'Work through the problem step by step.';
  hintBox.classList.remove('hidden');
  typesetMath();
});

document.getElementById('prevBtn').addEventListener('click', () => {
  if (state.currentIndex > 0) {
    state.currentIndex -= 1;
    renderQuestion();
  }
});

document.getElementById('nextBtn').addEventListener('click', () => {
  if (state.currentIndex < state.questions.length - 1) {
    state.currentIndex += 1;
    renderQuestion();
  }
});

document.getElementById('submitBtn').addEventListener('click', submitSprint);
