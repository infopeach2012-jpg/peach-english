const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const base = process.env.PEACH_BASE_URL || 'http://127.0.0.1:8023/';
const catalog = JSON.parse(fs.readFileSync('data/catalog.json'));
const numbers = JSON.parse(fs.readFileSync('data/study_numbers.json'));
const byId = Object.fromEntries(catalog.items.map(r => [r.id,r]));
(async () => {
 const browser = await chromium.launch({headless:true,args:['--no-sandbox']});
 try {
  const context = await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,serviceWorkers:'block'});
  if(process.env.PEACH_TEST_ASSETS) await context.route('https://cdn.jsdelivr.net/**',r=>r.fulfill({path:process.env.PEACH_TEST_ASSETS+'/chart.js',contentType:'text/javascript'}));
  await context.addInitScript(() => {
   localStorage.setItem('speak.listen.v3',JSON.stringify({tab:'phrase',sit:'health',kind:'all',auto:false,ja:true,repeat:1,gap:0,pattern:'std',playbackRevision:1,translationRevision:1,timingRevision:1}));
   if(!localStorage.getItem('speak.progress.v1'))localStorage.setItem('speak.progress.v1',JSON.stringify({xp:123,favorites:{p1555:true,n1:true},srs:{n1:{reps:4,due:'2026-12-15',ease:2.5}}}));
   window.starts=[];window.ends=[];window.media=[];window.nativeCalls=0;
   Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[],speak(){nativeCalls++;},cancel(){},resume(){}}});
   const original=HTMLMediaElement.prototype.play;
   HTMLMediaElement.prototype.play=function(...args){if(!media.includes(this)){media.push(this);this.addEventListener('ended',()=>ends.push(this.src));}starts.push(this.src);return original.apply(this,args);};
  });
  const page=await context.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  let fail=true;
  await page.route('**/data/catalog.json',r=>{if(fail){fail=false;return r.fulfill({status:503,body:'retry'});}return r.continue();});
  await page.goto(base+'#listen');await page.waitForSelector('#ls-number-input');
  const initialProgress=await page.evaluate(()=>({favorites:Store.progress.favorites,srs:Store.progress.srs}));
  async function search(value){
   await page.locator('#ls-number-input').fill(String(value));
   await page.locator('#ls-number-form button[type=submit]').click();
  }
  await search(1555);
  await page.waitForFunction(()=>document.querySelector('#ls-number-result').textContent.includes('もう一度'));
  await search('０１５５５');
  await page.waitForSelector('[data-number-result="1555"]');
  assert((await page.locator('#ls-number-result').textContent()).includes(byId.p1555.en));
  await page.locator('#ls-number-select').click();
  await page.waitForFunction(()=>ends.some(s=>s.endsWith('/p1555_slow.mp3')),{},{timeout:30000});
  await page.waitForFunction(()=>ends.some(s=>s.includes('/audio/ja/')),{},{timeout:30000});
  await page.locator('#ls-play').click();
  assert.equal((await page.locator('#ls-number').textContent()).trim(),'No. 1555');
  assert.equal(await page.locator('#ls-list .ls-row').count(),1);
  assert.equal(await page.locator('#ls-list .ls-row').getAttribute('data-key'),'p1555');
  // A past note outside the scene-based queue is still selectable by its number.
  await search(byId.n1.number);
  await page.waitForSelector('[data-number-result="'+byId.n1.number+'"]');
  await page.locator('#ls-number-select').click();
  await page.waitForFunction(()=>ends.some(s=>s.endsWith('/n1_slow.mp3')),{},{timeout:30000});
  await page.locator('#ls-play').click();
  assert.equal(await page.locator('#ls-en').textContent(),byId.n1.en);
  assert.equal(await page.locator('#ls-number').textContent(),'No. '+byId.n1.number);
  // Restore scene browsing without changing speed, language or saved progress.
  await page.locator('#ls-number-clear').click();
  assert.equal(await page.locator('#ls-situation').inputValue(),'health');
  await page.locator('#ls-situation').selectOption('all');
  const shown=await page.locator('#ls-list .ls-row').evaluateAll(es=>es.map(e=>({key:e.dataset.key,number:Number(e.dataset.number)})));
  assert(shown.length>1900);
  for(const item of shown)assert.equal(item.number,numbers.numbers[item.key]);
  const pNumber=shown.find(r=>r.key==='p1555').number;
  await page.locator('#ls-situation').selectOption('health');
  assert.equal(Number(await page.locator('[data-key="p1555"]').getAttribute('data-number')),pNumber);
  for(const bad of ['0','-1','1.5','1e3','abc']){
   await search(bad);assert((await page.locator('#ls-number-result').textContent()).includes('1以上'));
  }
  await search(999999);await page.waitForFunction(()=>document.querySelector('#ls-number-result').textContent.includes('見つかりません'));
  // Source documents retain their own numbers, with reading instead of speech.
  const raw=byId['ocr:1'];
  await search(raw.number);await page.waitForSelector('[data-number-result="'+raw.number+'"]');
  assert.equal(await page.locator('#ls-number-select').count(),0);
  assert((await page.locator('#ls-number-result').textContent()).includes('全文'));
  // Multi-sentence materials keep the original audio keys and order.
  await search(byId.r1.number);await page.waitForSelector('[data-number-result="'+byId.r1.number+'"]');
  await page.evaluate(()=>{ends=[];Speech.setRate(1.5);});
  await page.locator('#ls-number-select').click();
  await page.waitForFunction(()=>ends.filter(x=>x.includes('/audio/clips/')).length>=2,{},{timeout:30000});
  const english=await page.evaluate(()=>ends.filter(x=>x.includes('/audio/clips/')).slice(0,2).map(x=>x.split('/').pop()));
  assert.deepEqual(english,['r1_0_faster.mp3','r1_1_faster.mp3']);
  await page.locator('#ls-play').click();
  assert.deepEqual(await page.evaluate(()=>({favorites:Store.progress.favorites,srs:Store.progress.srs})),initialProgress);
  // Numeric catalog queries are exact, including leading zeroes and full-width digits.
  await page.evaluate(()=>App.navigate('dict'));await page.waitForSelector('#dict-q');
  for(const value of ['1','0001','１','#1','No. 1']){
   await page.locator('#dict-q').fill(value);
   assert.equal(await page.locator('[data-catalog-id]').count(),1);
   assert.equal(await page.locator('[data-catalog-id]').getAttribute('data-catalog-id'),'p1');
  }
  await page.locator('#dict-q').fill(String(byId.n1.number));
  assert.equal(await page.locator('[data-catalog-id]').getAttribute('data-catalog-id'),'n1');
  assert.equal(await page.locator('[data-catalog-id="n1"] a[href*="#listen"]').getAttribute('href'),'?number='+byId.n1.number+'#listen');
  await page.goto(base+'?number='+byId.n1.number+'#listen');await page.waitForSelector('#ls-number-clear');
  assert.equal(await page.locator('#ls-en').textContent(),byId.n1.en);
  assert.equal(await page.locator('#ls-number').textContent(),'No. '+byId.n1.number);
  for(const width of [320,390,768,1024]){
   await page.setViewportSize({width,height:844});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+width);
  }
  await page.setViewportSize({width:390,height:844});
  if(process.env.PEACH_TEST_ASSETS)await page.screenshot({path:process.env.PEACH_TEST_ASSETS+'/number-selection.png'});
  await page.locator('#ls-number-clear').click();
  await search(1555);await page.waitForSelector('[data-number-result="1555"]');
  if(process.env.PEACH_TEST_ASSETS)await page.screenshot({path:process.env.PEACH_TEST_ASSETS+'/number-search.png'});
  // A late failed deep-link lookup cannot redraw or start playback after leaving.
  const race=await context.newPage();
  let release;
  await race.route('**/data/catalog.json',route=>{release=()=>route.fulfill({status:503,body:'late failure'});});
  await race.goto(base+'?number=1555#listen');
  await race.waitForFunction(()=>window.App&&window.Store&&Store.content.phrases.length>0);
  while(!release)await new Promise(r=>setTimeout(r,10));
  await race.evaluate(()=>App.navigate('home'));
  const before=await race.locator('#view-listen').innerHTML();
  await release();await race.waitForTimeout(150);
  assert.equal(await race.locator('#view-listen').innerHTML(),before);
  assert.equal(await race.evaluate(()=>document.documentElement.dataset.view),'home');
  assert.equal(await race.evaluate(()=>starts.length),0);
  await race.close();
  assert.equal(await page.evaluate(()=>nativeCalls),0);
  assert.deepEqual(errors,[]);
  console.log('PASS: permanent number coverage, exact lookup, failed-load retry, full-width input, scene independence, older notes, raw sources, real bilingual and long-text audio, deep links, preserved progress and mobile widths');
  await context.close();
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exit(1);});
