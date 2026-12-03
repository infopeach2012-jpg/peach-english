/* listen.js — 聞き流し（フレーズを場面別に連続再生／長文を文ごとに自動で進める）
 * window.ListenView
 */
(function () {
  'use strict';

  // 場面の一覧（data/situations.json のキーと対応）
  const SITS = [
    { key: 'greet', emoji: '👋', label: 'あいさつ・雑談' },
    { key: 'work', emoji: '💼', label: '仕事・職場' },
    { key: 'food', emoji: '🍽️', label: '食事・レストラン' },
    { key: 'shop', emoji: '🛍️', label: '買い物・お金' },
    { key: 'health', emoji: '🩺', label: '健康・体調' },
    { key: 'travel', emoji: '🚃', label: '旅行・交通' },
    { key: 'home', emoji: '🏠', label: '家・暮らし' },
    { key: 'hobby', emoji: '⚽', label: '趣味・休日' },
    { key: 'study', emoji: '📝', label: '学校・学習' },
    { key: 'plan', emoji: '📅', label: '予定・約束' },
    { key: 'feel', emoji: '💭', label: '気持ち・意見' },
    { key: 'people', emoji: '👨‍👩‍👧', label: '家族・人間関係' },
    { key: 'tech', emoji: '📱', label: '電話・スマホ' },
    { key: 'grammar', emoji: '🔤', label: '単語・文法メモ' },
  ];

  const SETTINGS_KEY = 'speak.listen.v3';
  let settings = { tab: 'phrase', sit: 'greet', ja: true, repeat: 1, kind: 'all', matKey: null, gap: 0, pattern: 'std', auto: true };
  try { Object.assign(settings, JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}')); } catch (e) { /* noop */ }
  function saveSettings() { try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); } catch (e) { /* noop */ } }
  // Restoring the v37 code alone leaves repeat/study settings in existing browsers.
  // Restore its playback defaults once, preserving category and learning progress.
  if (settings.playbackRevision !== 1) {
    Object.assign(settings, { ja: false, repeat: 1, pattern: 'std', auto: true, gap: 0.1, playbackRevision: 1 });
    saveSettings();
  }
  // Enable English → Japanese once for existing browsers, too. Later choices persist.
  if (settings.translationRevision !== 1) {
    Object.assign(settings, { ja: true, translationRevision: 1 });
    saveSettings();
  }
  // Shorten the pauses for existing listeners once; later gap choices persist.
  if (settings.timingRevision !== 1) {
    Object.assign(settings, { gap: 0, timingRevision: 1 });
    saveSettings();
  }

  // 再生状態
  let queue = [];        // [{en, ja, key, el?}]
  let idx = 0;
  let playing = false;
  let session = 0;       // 再生ループの世代（停止・切替で無効化する）
  let container = null;
  let listenedThisRun = 0;
  let initialSituation = new URLSearchParams(location.search).get('listen');


  let numberSelection = null, numberQuery = '', numberResult = null, numberRequest = 0;
  let initialNumber = new URLSearchParams(location.search).get('number');
  const numberLabel = key => window.StudyNumbers.label(key);
  const numberEsc = value => window.App.escapeHtml(String(value ?? ''));
  function numberResultHtml(row) {
    if (!row) return '';
    return '<article class="number-result" data-number-result="' + row.number + '">' +
      '<span class="study-number">No. ' + row.number + '</span>' +
      '<p class="number-result-en">' + numberEsc(row.en || row.sourceLabel) + '</p>' +
      (row.ja ? '<p class="number-result-ja">' + numberEsc(row.ja) + '</p>' : '') +
      (row.parts && row.parts.length ?
        '<button id="ls-number-select" class="notes-secondary" type="button">この教材を再生</button>' :
        '<p class="number-result-ja">原資料の文章を確認できます。</p>') +
      '<a class="studio-text-link" href="?number=' + row.number + '#dict">番号の全文・メモを見る</a></article>';
  }
  function numberFinderHtml() {
    return '<section class="number-finder" aria-labelledby="ls-number-title">' +
      '<form id="ls-number-form"><label id="ls-number-title" for="ls-number-input">教材番号で探す</label>' +
      '<div class="number-input-row"><input id="ls-number-input" type="text" inputmode="numeric" autocomplete="off" ' +
      'value="' + numberEsc(numberQuery) + '" placeholder="例：1555" aria-describedby="ls-number-hint">' +
      '<button type="submit" class="notes-secondary">検索</button></div>' +
      '<p id="ls-number-hint">PDF・全教材一覧と同じ番号で選べます。</p></form>' +
      '<div id="ls-number-result" role="status">' + numberResultHtml(numberResult) + '</div>' +
      '<a class="studio-text-link" href="#dict">番号一覧・全教材の文章を開く</a></section>';
  }
  function bindNumberFinder(root) {
    const input = root.querySelector('#ls-number-input');
    const result = root.querySelector('#ls-number-result');
    function bindResult() {
      const button = result.querySelector('#ls-number-select');
      if (button) button.onclick = () => {
        if (!numberResult || !numberResult.parts || !numberResult.parts.length) return;
        numberSelection = numberResult; numberResult = null;
        settings.tab = 'phrase'; saveSettings(); draw(); play();
      };
    }
    bindResult();
    input.oninput = () => {
      numberQuery = input.value; numberRequest++; numberResult = null; result.textContent = '';
    };
    root.querySelector('#ls-number-form').onsubmit = async event => {
      event.preventDefault(); pause();
      const ticket = ++numberRequest, number = window.StudyNumbers.parse(input.value);
      numberQuery = input.value; numberResult = null;
      if (number === null || number < 1) { result.textContent = '1以上の教材番号を入力してください。'; return; }
      result.textContent = '番号を探しています…';
      try {
        const row = await window.StudyNumbers.find(number);
        if (ticket !== numberRequest || !result.isConnected) return;
        numberResult = row;
        result.innerHTML = row ? numberResultHtml(row) : '<p>その番号の教材は見つかりませんでした。</p>';
        bindResult();
      } catch (_) {
        if (ticket !== numberRequest || !result.isConnected) return;
        result.textContent = '番号一覧を読み込めませんでした。もう一度「検索」を押してください。';
      }
    };
  }
  function numberedQueue(row) {
    const translations = (row.ja || '').match(/[^。！？!?]+[。！？!?]*/g) || [];
    const paired = translations.length === row.parts.length;
    return row.parts.map((part, i) => ({ en: part.en, key: part.key, number: row.number,
      ja: paired ? translations[i].trim() : (i === row.parts.length - 1 ? row.ja : '') }));
  }

  function recoveryItems() {
    return [1555, 1520, 1524, 1525].map(id => window.Store.content.phrases.find(p => p.id === id))
      .filter(Boolean).map(p => ({ en: p.en, ja: p.ja, key: 'p' + p.id, note: p.note, group: '体調が良くなったとき' }));
  }

  function sleep(ms) { return new Promise((r) => setTimeout(r, ms)); }

  // ---- フレーズ側のキュー ----
  function phraseItems(sitKey) {
    const C = window.Store.content;
    const out = [];
    C.phrases.forEach((p) => {
      if (sitKey !== 'all' && p.sit !== sitKey) return;
      if (settings.kind === 'word' && p.kind !== 'word') return;
      if (settings.kind === 'sentence' && p.kind !== 'sentence') return;
      out.push({ en: p.en, ja: p.ja, key: 'p' + p.id });
    });
    if (settings.kind !== 'word') {
      C.dialogues.forEach((d) => {
        if (sitKey !== 'all' && d.sit !== sitKey) return;
        out.push({ en: d.a, ja: d.aJa, key: 'd' + d.id + 'a' });
        out.push({ en: d.b, ja: d.bJa, key: 'd' + d.id + 'b' });
      });
    }
    // Preserve existing phrase/dialogue order and stable note/audio IDs. Repeated
    // submissions reuse the same canonical note, so they appear only once here.
    C.notes.forEach((n) => {
      if (!SITS.some(s => s.key === n.sit)) return;
      if (sitKey !== 'all' && n.sit !== sitKey) return;
      if (settings.kind !== 'all' && n.kind !== settings.kind) return;
      out.push({ en: n.en, ja: n.ja, key: 'n' + n.id });
    });
    return out;
  }
  function sitCount(sitKey) { return phraseItems(sitKey).length; }

  // ---- 長文側の教材 ----
  function splitSentences(text) {
    const parts = (text || '').match(/[^.!?]+[.!?]*/g) || [text];
    return parts.map((s) => s.trim()).filter(Boolean);
  }
  function materials() {
    const C = window.Store.content;
    const mats = [];
    C.reading.forEach((r) => mats.push({ key: 'r' + r.id, group: '🚗 東北旅行', title: r.section, en: r.en, ja: r.ja, parts: [r] }));
    // スピーチは同じセクション名のものを1章にまとめる
    const groups = {};
    C.speeches.forEach((s) => {
      const g = s.section || 'スピーチ';
      if (!groups[g]) { groups[g] = { key: 's' + s.id, group: '🎤 スピーチ', title: g, en: '', ja: '', parts: [] }; mats.push(groups[g]); }
      groups[g].en += (groups[g].en ? ' ' : '') + s.en;
      groups[g].ja += (groups[g].ja ? ' ' : '') + s.ja;
      groups[g].parts.push(s);
    });
    return mats;
  }

  // ---- 描画 ----
  async function render(c) {
    container = c;
    if (initialNumber !== null) {
      const value = initialNumber; initialNumber = null; numberQuery = value;
      const ticket = ++numberRequest, number = window.StudyNumbers.parse(value);
      try {
        const row = number > 0 ? await window.StudyNumbers.find(number) : null;
        if (ticket !== numberRequest) return;
        numberResult = row;
        if (row && row.parts && row.parts.length) {
          numberSelection = row; numberResult = null; settings.tab = 'phrase'; saveSettings();
        }
      } catch (_) { if (ticket !== numberRequest) return; /* The visible search form provides a retry. */ }
    }
    // A shared category link must also work after visiting long texts or words.
    if (SITS.some(s => s.key === initialSituation)) {
      Object.assign(settings, { tab: 'phrase', sit: initialSituation, kind: 'all' });
      saveSettings();
      const url = new URL(location.href);
      url.searchParams.delete('listen');
      history.replaceState(history.state, '', url.href);
    }
    initialSituation = null;
    draw();
    // Navigation from a tap can unlock audio on iPad; fresh loads need a play tap.
    if (settings.auto && navigator.userActivation && navigator.userActivation.hasBeenActive) play();
  }

  function draw() {
    numberRequest++; stop();
    const isPhrase = settings.tab === 'phrase';
    container.innerHTML = `
      ${numberFinderHtml()}
      <div class="flex gap-2 mb-4">
        <button data-tab="phrase" class="flex-1 rounded-xl py-2.5 text-sm font-bold ${isPhrase ? 'brand-grad text-white' : 'bg-gray-100 text-gray-600'}">💬 フレーズ・単語</button>
        <button data-tab="text" class="flex-1 rounded-xl py-2.5 text-sm font-bold ${!isPhrase ? 'brand-grad text-white' : 'bg-gray-100 text-gray-600'}">📖 長文</button>
      </div>
      <div class="listen-shortcuts">
        <button id="ls-health" class="notes-secondary" aria-pressed="${isPhrase && settings.sit === 'health'}">🩺 健康・体調</button>
      </div>
      <div id="ls-body"></div>
    `;
    bindNumberFinder(container);
    container.querySelectorAll('[data-tab]').forEach((b) => {
      b.onclick = () => { numberSelection = null; settings.tab = b.dataset.tab; saveSettings(); draw(); };
    });
    container.querySelector('#ls-health').onclick = () => {
      const resume = playing; numberSelection = null;
      Object.assign(settings, { tab: 'phrase', sit: 'health', kind: 'all' });
      saveSettings(); draw();
      if (resume) play();
    };
    if (isPhrase) drawPhrase(container.querySelector('#ls-body'));
    else drawText(container.querySelector('#ls-body'));
  }

  function player(extra) {
    return `
      <div class="listen-player bg-white border border-gray-100 rounded-2xl p-4 shadow-sm mb-4">
        <div class="flex items-center justify-between text-xs font-semibold text-gray-500 mb-1">
          <span><span id="ls-number" class="study-number"></span><span id="ls-pos">— / —</span></span><span id="ls-sub"></span>
        </div>
        <div class="h-1.5 bg-gray-100 rounded-full mb-4 overflow-hidden"><div id="ls-bar" class="h-full brand-grad rounded-full" style="width:0%"></div></div>
        <div id="ls-en" class="text-[22px] font-bold text-gray-800 leading-snug min-h-[64px]" style="text-wrap:balance">再生を押すと順に流れます</div>
        <div id="ls-ja" class="text-sm text-gray-500 mt-2 min-h-[20px]"></div>
        <div class="flex items-center justify-center gap-5 mt-5">
          <button id="ls-prev" class="w-12 h-12 rounded-full bg-gray-100 text-gray-700 text-xl" aria-label="前へ">${window.App.icon('prev')}</button>
          <button id="ls-play" class="w-20 h-20 rounded-full brand-grad text-white text-3xl shadow-lg" aria-label="再生">${window.App.icon('patterns')}</button>
          <button id="ls-next" class="w-12 h-12 rounded-full bg-gray-100 text-gray-700 text-xl" aria-label="次へ">${window.App.icon('next')}</button>
        </div>
        <div class="playback-quick"><label>再生速度<select id="ls-speed" data-speech-rate>${window.Speech.rateOptions()}</select></label><label>文と文の間<select id="ls-gap">${[[0,'なし'],[0.1,'0.1秒'],[0.25,'0.25秒'],[0.5,'0.5秒'],[1,'1秒']].map(([v,label])=>`<option value="${v}" ${settings.gap === v ? 'selected' : ''}>${label}</option>`).join('')}</select></label></div>
        <details class="listen-options"><summary>再生設定 <span>速度・和訳・繰り返し</span></summary>${extra || ''}</details>
      </div>`;
  }

  function settingsRow() {
    const seg = (name, opts, cur) => `
      <div class="flex rounded-xl bg-gray-100 p-0.5">
        ${opts.map((o) => `<button data-set="${name}" data-val="${o.v}" class="flex-1 rounded-lg py-1.5 text-xs font-bold ${String(cur) === String(o.v) ? 'bg-white text-brand shadow-sm' : 'text-gray-500'}">${o.l}</button>`).join('')}
      </div>`;
    return `
      <div class="mt-4 text-xs">
        <div class="text-gray-400 mb-1">再生のしかた</div>
        ${seg('pattern', [{ v: 'std', l: '英語 → 和訳' }, { v: 'study', l: '英語 → ゆっくり → 和訳 → 英語' }], settings.pattern)}
      </div>
      <div class="grid grid-cols-2 gap-2 mt-3 text-xs">
        <div><div class="text-gray-400 mb-1">和訳の読み上げ</div>${seg('ja', [{ v: true, l: 'あり' }, { v: false, l: 'なし' }], settings.ja)}</div>
        <div><div class="text-gray-400 mb-1">開いたら自動で再生</div>${seg('auto', [{ v: true, l: 'する' }, { v: false, l: 'しない' }], settings.auto)}</div>
        <div><div class="text-gray-400 mb-1">1文の繰り返し</div>${seg('repeat', [{ v: 1, l: '1回' }, { v: 2, l: '2回' }, { v: 3, l: '3回' }], settings.repeat)}</div>
      </div>
      ${voiceRow()}`;
  }

  // 英語の声の選択（端末に入っている音声から）
  function voiceRow() {
    const vs = window.Speech.listVoices ? window.Speech.listVoices() : [];
    const src = window.Speech.getSource ? window.Speech.getSource() : 'clip';
    const srcRow = `
      <div class="mt-3 text-xs">
        <div class="text-gray-400 mb-1">声の種類</div>
        <div class="grid grid-cols-2 gap-1 bg-gray-100 rounded-xl p-1">
          <button data-src="clip" class="ls-src rounded-lg py-2 font-bold ${src === 'clip' ? 'bg-white text-brand shadow-sm' : 'text-gray-500'}">自然な声</button>
          <button data-src="device" class="ls-src rounded-lg py-2 font-bold ${src === 'device' ? 'bg-white text-brand shadow-sm' : 'text-gray-500'}">iPad の声</button>
        </div>
      </div>`;
    if (src === 'clip' && window.Speech.clipsLoaded) return srcRow + `<div class="mt-2 text-xs text-gray-400">🎧 英語・和訳を自然な声で再生します。未収録の文には端末の声を使います。</div>`;
    if (!vs.length) return srcRow;
    const good = vs.some((v) => v.score >= 20);
    return srcRow + `
      <div class="mt-3 text-xs">
        <div class="flex items-center justify-between mb-1">
          <span class="text-gray-400">英語の声</span>
          <button id="ls-voicetest" class="text-brand font-bold">🔊 試聴</button>
        </div>
        <select id="ls-voice" class="w-full rounded-xl bg-gray-100 px-3 py-2 text-sm font-semibold text-gray-700">
          ${vs.map((v) => `<option value="${window.App.escapeHtml(v.name)}" ${v.current ? 'selected' : ''}>${window.App.escapeHtml(v.name)}（${window.App.escapeHtml(v.lang)}）${v.score >= 20 ? ' ★' : ''}</option>`).join('')}
        </select>
        ${good ? '' : `<div class="text-gray-400 mt-1 leading-relaxed">★の自然な声がありません。iPad の「設定 → アクセシビリティ → 読み上げコンテンツ → 声 → 英語」で、Ava・Zoe などの「プレミアム」版をダウンロードすると、ここに出てきます。</div>`}
      </div>`;
  }
  function bindVoice(root) {
    root.querySelectorAll('.ls-src').forEach((b) => {
      b.onclick = () => { stop(); window.Speech.setSource(b.dataset.src); window.App.toast(b.dataset.src === 'device' ? 'iPad の声にしました' : '自然な声にしました'); window.App.navigate('listen'); };
    });
    const sel = root.querySelector('#ls-voice');
    if (!sel) return;
    sel.onchange = () => { window.Speech.setVoice(sel.value); window.App.toast('声を変えました'); };
    root.querySelector('#ls-voicetest').onclick = () => { stop(); window.Speech.speak("Hi! Let's get started. How's your day going?", { rate: window.Speech.getRate() }); };
  }

  function bindSettings(root, onChange) {
    bindVoice(root);
    root.querySelectorAll('[data-set]').forEach((b) => {
      b.onclick = () => {
        const n = b.dataset.set, v = b.dataset.val;
        settings[n] = (n === 'ja' || n === 'auto') ? v === 'true' : (isNaN(Number(v)) ? v : Number(v));
        saveSettings();
        stop();
        onChange();
      };
    });
  }

  function bindPlayer(root, buildQueue) {
    root.querySelector('#ls-gap').onchange = (e) => { settings.gap = Number(e.target.value); saveSettings(); };
    root.querySelector('#ls-play').onclick = () => { if (playing) pause(); else play(buildQueue); };
    root.querySelector('#ls-next').onclick = () => jump(1, buildQueue);
    root.querySelector('#ls-prev').onclick = () => jump(-1, buildQueue);
  }

  // ---- フレーズ画面 ----
  function drawPhrase(body) {
    const all = sitCount('all');
    const recovery = !numberSelection && settings.sit === 'health' ? recoveryItems() : [];
    body.innerHTML = `
      ${numberSelection ? `<div class="number-selection"><span>No. ${numberSelection.number} を選択中</span><button id="ls-number-clear" class="notes-secondary">場面別に戻る</button></div>` : ""}
      <div ${numberSelection ? "hidden" : ""}>
      <label class="situation-label" for="ls-situation">練習する場面</label>
      <select id="ls-situation" class="situation-select"><option value="all" ${settings.sit === 'all' ? 'selected' : ''}>すべての場面 · ${all}件</option>${SITS.map(s=>`<option value="${s.key}" ${settings.sit === s.key ? 'selected' : ''}>${s.label} · ${sitCount(s.key)}件</option>`).join('')}</select>
      <div class="flex gap-2 mb-4">
        ${[['all', '文も単語も'], ['sentence', '文だけ'], ['word', '単語だけ']].map(([v, l]) => `<button data-kind="${v}" class="chip ${settings.kind === v ? 'bg-violet-100 text-brand' : 'bg-gray-50 text-gray-500'}">${l}</button>`).join('')}
      </div>
      </div>
      ${recovery.length ? `<section class="listen-recovery" aria-labelledby="ls-recovery-title">
        <h2 id="ls-recovery-title">体調が良くなったとき</h2>
        <p>I'm on the mend. など、回復を伝える${recovery.length}つの表現。</p>
        <button id="ls-recovery-play" class="studio-primary">回復の${recovery.length}文を聞く</button>
      </section>` : ''}
      ${player(settingsRow())}
      <div id="ls-list" class="space-y-1"></div>
    `;
    const clearNumber = body.querySelector('#ls-number-clear');
    if (clearNumber) clearNumber.onclick = () => { numberSelection = null; numberResult = null; numberQuery = ''; draw(); };
    body.querySelector('#ls-situation').onchange = (e) => { const resume = playing; numberSelection = null; settings.sit = e.target.value; saveSettings(); draw(); if (resume) play(); };
    body.querySelectorAll('[data-sit]').forEach((b) => { b.onclick = () => { settings.sit = b.dataset.sit; saveSettings(); draw(); }; });
    body.querySelectorAll('[data-kind]').forEach((b) => { b.onclick = () => { numberSelection = null; settings.kind = b.dataset.kind; saveSettings(); draw(); }; });
    const recoveryButton = body.querySelector('#ls-recovery-play');
    if (recoveryButton) recoveryButton.onclick = () => {
      window.App.drill = { mode: 'listen', title: '体調が良くなったとき', back: 'listen', items: recovery };
      window.App.navigate('drill');
    };
    bindSettings(body, () => drawPhrase(body));

    queue = numberSelection ? numberedQueue(numberSelection) : phraseItems(settings.sit);
    idx = 0;
    const list = body.querySelector('#ls-list');
    list.innerHTML = queue.map((q, i) => `
      <button data-i="${i}" data-key="${q.key}" data-number="${q.number || window.StudyNumbers.of(q.key) || ''}" class="ls-row w-full text-left rounded-xl px-3 py-2 bg-white border border-gray-100">
        <span class="study-number">${q.number ? "No. " + q.number : numberLabel(q.key)}</span><div class="text-sm font-semibold text-gray-800">${window.App.escapeHtml(q.en)}</div>
        <div class="text-xs text-gray-400">${window.App.escapeHtml(q.ja)}</div>
      </button>`).join('');
    list.querySelectorAll('[data-i]').forEach((b) => { b.onclick = () => { idx = Number(b.dataset.i); play(); }; });
    const sitLabel = settings.sit === 'all' ? 'すべて' : (SITS.find((s) => s.key === settings.sit) || {}).label;
    body.querySelector('#ls-sub').textContent = numberSelection ? '番号で選択' : sitLabel;
    if (queue.length) { body.querySelector('#ls-en').textContent = queue[0].en; body.querySelector('#ls-ja').textContent = queue[0].ja; }
    updatePos();
    bindPlayer(body);
  }

  // ---- 長文画面 ----
  function drawText(body) {
    const mats = materials();
    if (!settings.matKey || !mats.find((m) => m.key === settings.matKey)) settings.matKey = mats[0] && mats[0].key;
    const groups = [];
    mats.forEach((m) => { let g = groups.find((x) => x.name === m.group); if (!g) { g = { name: m.group, items: [] }; groups.push(g); } g.items.push(m); });
    body.innerHTML = `
      ${groups.map((g) => `
        <div class="text-xs font-bold text-gray-400 mb-1 mt-2">${g.name}</div>
        <div class="flex gap-2 mb-2 overflow-x-auto pb-1 -mx-1 px-1">
          ${g.items.map((m) => `<button data-mat="${m.key}" class="chip whitespace-nowrap ${m.key === settings.matKey ? 'brand-grad text-white' : 'bg-gray-100 text-gray-600'}">${window.App.escapeHtml(m.title)}</button>`).join('')}
        </div>`).join('')}
      <div class="mt-2">${player(settingsRow())}</div>
      <div class="text-xs text-gray-400 mb-2">最後まで読むと、次の章へ自動で進みます</div>
      <div id="ls-translation-note" class="text-xs text-gray-400 mb-2" hidden>一部の和訳は、対応する段落の英語のあとにまとめて読み上げます。</div>
      <div id="ls-text" class="bg-white border border-gray-100 rounded-2xl p-4 shadow-sm leading-relaxed text-[15px] text-gray-800"></div>
      <button id="ls-jatoggle" class="text-xs text-gray-400 underline mt-3">和訳を表示</button>
      <div id="ls-jatext" class="hidden-x text-sm text-gray-600 bg-gray-50 rounded-lg px-3 py-2 mt-2"></div>
    `;
    body.querySelectorAll('[data-mat]').forEach((b) => { b.onclick = () => { settings.matKey = b.dataset.mat; saveSettings(); draw(); }; });
    bindSettings(body, () => drawText(body));
    body.querySelector('#ls-jatoggle').onclick = (e) => {
      const t = body.querySelector('#ls-jatext');
      t.classList.toggle('hidden-x');
      e.target.textContent = t.classList.contains('hidden-x') ? '和訳を表示' : '和訳を隠す';
    };
    loadMaterial(body, settings.matKey);
    bindPlayer(body);
  }

  function loadMaterial(body, key) {
    const mats = materials();
    const mat = mats.find((m) => m.key === key);
    if (!mat) return;
    settings.matKey = key; saveSettings();
    body.querySelectorAll('[data-mat]').forEach((b) => {
      const on = b.dataset.mat === key;
      b.classList.toggle('brand-grad', on); b.classList.toggle('text-white', on);
      b.classList.toggle('bg-gray-100', !on); b.classList.toggle('text-gray-600', !on);
    });
    // Keep the existing sentence/audio IDs. Some translations combine sentences
    // (and the original clip boundaries split "Mr."). Read those at the end of
    // their source paragraph, rather than shifting translations onto wrong lines.
    queue = [];
    let groupedTranslation = false;
    mat.parts.forEach((part) => {
      const sents = splitSentences(part.en);
      const translations = (part.ja || '').match(/[^。！？!?]+[。！？!?]*/g) || [];
      const paired = sents.length === translations.length;
      if (!paired && part.ja) groupedTranslation = true;
      sents.forEach((en, i) => queue.push({ en, key: mat.key + '_' + queue.length,
        ja: paired ? translations[i].trim() : (i === sents.length - 1 ? part.ja : '') }));
    });
    const sents = queue.map((q) => q.en);
    body.querySelector('#ls-translation-note').hidden = !settings.ja || !groupedTranslation;
    idx = 0;
    const tx = body.querySelector('#ls-text');
    tx.innerHTML = sents.map((s, i) => `<span data-i="${i}" class="ls-sent rounded px-0.5">${window.App.escapeHtml(s)}</span>`).join(' ');
    tx.querySelectorAll('[data-i]').forEach((el) => { el.onclick = () => { idx = Number(el.dataset.i); play(); }; });
    body.querySelector('#ls-jatext').textContent = mat.ja;
    body.querySelector('#ls-sub').textContent = mat.title;
    body.querySelector('#ls-en').textContent = sents[0] || '';
    body.querySelector('#ls-ja').textContent = queue[0] ? queue[0].ja : '';
    updatePos();
  }

  // 長文: 章の最後まで来たら次の章へ
  function nextMaterial() {
    const mats = materials();
    const i = mats.findIndex((m) => m.key === settings.matKey);
    if (i < 0 || i + 1 >= mats.length) return false;
    loadMaterial(container.querySelector('#ls-body'), mats[i + 1].key);
    return true;
  }

  // ---- 再生制御 ----
  function updatePos() {
    const pos = container.querySelector('#ls-pos');
    const bar = container.querySelector('#ls-bar');
    const number = container.querySelector('#ls-number'), current = queue[idx];
    if (number) number.textContent = current ? (current.number ? 'No. ' + current.number : numberLabel(current.key)) : '';
    if (pos) pos.textContent = queue.length ? `${idx + 1} / ${queue.length}` : '0 / 0';
    if (bar) bar.style.width = queue.length ? `${((idx + 1) / queue.length) * 100}%` : '0%';
    container.querySelectorAll('.ls-row, .ls-sent').forEach((el) => el.classList.toggle('ls-now', Number(el.dataset.i) === idx));
  }
  function showCurrent() {
    const q = queue[idx];
    if (!q) return;
    const en = container.querySelector('#ls-en'), ja = container.querySelector('#ls-ja');
    if (en) en.textContent = q.en;
    if (ja) ja.textContent = q.ja || '';
    updatePos();
    const now = container.querySelector('.ls-now');
    if (settings.tab === 'text' && now && now.scrollIntoView) now.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
  function setPlayBtn() {
    const b = container.querySelector('#ls-play');
    if (b) { b.innerHTML = window.App.icon(playing ? 'pause' : 'patterns'); b.setAttribute('aria-label', playing ? '一時停止' : '再生'); }
  }

  async function play() {
    if (!queue.length) { window.App.toast('再生するものがありません'); return; }
    if (!window.Speech.ttsSupported && !window.Speech.clipsLoaded) { window.App.toast('この端末は音声読み上げに対応していません'); return; }
    window.Speech.unlockAudio();
    const my = ++session;
    playing = true;
    setPlayBtn();
    while (playing && my === session) {
      if (idx >= queue.length) {
        // 長文は次の章へ、フレーズは先頭へ戻って続ける
        if (settings.tab === 'text' && nextMaterial()) { /* loadMaterial が idx=0 にした */ }
        else idx = 0;
      }
      const q = queue[idx];
      showCurrent();
      if (settings.ja && q.ja) window.Speech.prefetchJapanese(q.ja);
      if (queue[idx + 1] && window.Speech.prefetchClip) window.Speech.prefetchClip(queue[idx + 1].key);
      const alive = () => playing && my === session;
      const say = async (text, opts) => {
        const ok = await window.Speech.speak(text, opts);
        if (ok === false && alive()) {
          pause();
          window.App.toast('音声を再生できませんでした。再生ボタンでもう一度お試しください。');
        }
      };
      for (let r = 0; r < settings.repeat && alive(); r++) {
        await say(q.en, { rate: window.Speech.getRate(), key: q.key });
        if (r + 1 < settings.repeat && alive()) await sleep(100);
      }
      if (settings.pattern === 'study' && alive()) {
        // 学習パターン: 英語 → ゆっくり → 和訳（あれば）→ 英語
        await sleep(150);
        if (alive()) await say(q.en, { rate: window.Speech.getRate(), key: q.key, slow: true });
      }
      if (settings.ja && q.ja && alive()) {
        await say(q.ja, { lang: 'ja', rate: Math.min(2, 1.1 * window.Speech.getRate()) });
      }
      if (settings.pattern === 'study' && alive()) {
        await sleep(150);
        if (alive()) await say(q.en, { rate: window.Speech.getRate(), key: q.key });
      }
      if (!(playing && my === session)) break;
      listenedThisRun++;
      if (listenedThisRun % 5 === 0) { window.Store.recordActivity(1); window.App.refreshHeader(); }
      if (settings.gap > 0) await sleep(settings.gap * 1000);
      if (!(playing && my === session)) break;
      idx++;
    }
  }
  function pause() {
    playing = false;
    session++;
    window.Speech.stopSpeaking();
    if (window.Speech.releaseAudio) window.Speech.releaseAudio();
    setPlayBtn();
  }
  function stop() { pause(); }
  function jump(d) {
    if (!queue.length) return;
    idx = (idx + d + queue.length) % queue.length;
    if (playing) { session++; window.Speech.stopSpeaking(); playing = false; play(); }
    else showCurrent();
  }

  // 音声一覧は端末によって後から届くので、届いたら設定欄だけ描き直す
  window.addEventListener('speak:voices', () => {
    if (!container || !container.closest('.view.active') || playing) return;
    if (container.querySelector('#ls-voice')) return;
    draw();
  });

  function onLeave() { numberRequest++; stop(); }

  window.ListenView = { render, onLeave, SITS, onRateChange() { if (playing) { pause(); play(); } } };
})();
