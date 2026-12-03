/* Shared permanent numbers for catalog records, PDFs and listening. */
(function () {
  'use strict';
  let request = null;
  function parse(value) {
    const text = String(value ?? '').normalize('NFKC').trim().replace(/^(?:no\.?\s*|#\s*)/i, '');
    if (!/^\d+$/.test(text)) return null;
    const number = Number(text);
    return Number.isSafeInteger(number) ? number : null;
  }
  function of(key) {
    const registry = window.Store.content.studyNumbers || {};
    return (registry.numbers || {})[key] || (registry.audio_numbers || {})[key] || null;
  }
  async function load() {
    if (!request) {
      request = fetch('data/catalog.json', { cache: 'no-store' }).then(async response => {
        if (!response.ok) throw new Error('catalog unavailable');
        const catalog = await response.json();
        if (!Array.isArray(catalog.items) || catalog.items.some(r => !Number.isSafeInteger(r.number) || r.number < 1)) throw new Error('numbers unavailable');
        return catalog;
      }).catch(error => { request = null; throw error; });
    }
    return request;
  }
  async function find(number) { return (await load()).items.find(row => row.number === number) || null; }
  function label(key) { const number = of(key); return number ? 'No. ' + number : ''; }
  window.StudyNumbers = { parse, of, label, load, find };
})();
