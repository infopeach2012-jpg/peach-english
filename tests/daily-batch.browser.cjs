const {chromium}=require('playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const base=process.env.PEACH_BASE_URL||'http://127.0.0.1:8023/';
const batchId=process.env.PEACH_BATCH_ID||'2026-12-17-01';
const read=p=>JSON.parse(fs.readFileSync(p));
const batch=read('data/note_batches.json').find(b=>b.id===batchId);
const manifest=read('data/imports/'+batchId+'.json');
const numbers=read('data/study_numbers.json').numbers;
const index=read('audio/audio_index.json'),ja=read('audio/ja_index.json').clips;
const expected=Object.fromEntries(batch.items.map((i,n)=>[i.key,manifest.entries[n]]));
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
 try{
  const ctx=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,serviceWorkers:'block'});
  if(process.env.PEACH_TEST_ASSETS)await ctx.route('https://cdn.jsdelivr.net/**',r=>r.fulfill({path:process.env.PEACH_TEST_ASSETS+'/chart.js',contentType:'text/javascript'}));
  await ctx.addInitScript(()=>{
   localStorage.setItem('speak.listen.v3',JSON.stringify({auto:false,ja:true,repeat:1,gap:0,pattern:'std',playbackRevision:1,translationRevision:1,timingRevision:1}));
   localStorage.setItem('speak.progress.v1',JSON.stringify({xp:123,favorites:{p1555:true,n1463:true},srs:{n1463:{reps:3,ease:2.5,due:'2026-12-25'}}}));
   window.media=[];window.ends=[];window.nativeCalls=0;
   Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[],speak(){nativeCalls++},cancel(){},resume(){}}});
   const play=HTMLMediaElement.prototype.play;
   HTMLMediaElement.prototype.play=function(...args){if(!media.includes(this)){media.push(this);this.addEventListener('ended',()=>ends.push(this.src),{capture:true});}return play.apply(this,args)};
  });
  const page=await ctx.newPage(),errors=[],bad=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.url().startsWith(base)&&r.status()>=400)bad.push(r.url());});
  await page.goto(base+'?v=67&batch='+batchId+'#notes');await page.waitForSelector('.note-entry');
  assert.equal(await page.evaluate(()=>APP_VERSION),'v67');
  assert.equal(await page.locator('#notes-count').textContent(),batch.items.length+'件');
  assert.equal(await page.locator('#notes-date').inputValue(),'all');
  const saved=await page.evaluate(()=>({favorites:Store.progress.favorites,srs:Store.progress.srs}));
  assert.deepEqual(await page.locator('.note-entry').evaluateAll(es=>es.map(e=>e.dataset.noteKey)),batch.items.map(i=>i.key));
  for(const item of batch.items){
   assert.equal(await page.locator('[data-note-key="'+item.key+'"] .note-en').textContent(),expected[item.key].en);
   assert.equal(await page.locator('[data-note-key="'+item.key+'"] .note-ja').textContent(),item.ja);
   assert((await page.locator('[data-note-key="'+item.key+'"] .note-explanation').textContent()).startsWith('補足'));
  }
  const noun=(batch.items.find(i=>expected[i.key].en==='resume')||batch.items[1]).key;
  for(const [rate,suffix] of [['.6','_gentle'],['.75','_slow'],['1',''],['1.25','_fast'],['1.5','_faster']]){
   await page.locator('#global-speed').selectOption(String(Number(rate)));
   await page.locator('[data-note-play="'+noun+'"]').click();
   await page.waitForFunction(({key,suffix})=>media.some(a=>a.src.endsWith('/'+key+suffix+'.mp3')&&!a.paused&&a.currentTime>0),{key:noun,suffix});
   assert.equal(await page.evaluate(()=>media.find(a=>!a.paused).playbackRate),1);
  }
  await page.evaluate(()=>{Speech.stopSpeaking();ends=[];});
  await page.locator('#notes-listen').click();await page.waitForSelector('.sp-done',{timeout:300000});
  const files=batch.items.flatMap(i=>[index[i.key+'@faster'],ja[i.ja.toLowerCase().trim().replace(/\s+/g,' ')]]);
  assert.deepEqual(await page.evaluate(()=>ends.map(s=>s.split('/audio/')[1])),files.map(s=>s+'.mp3'));
  assert.equal(await page.evaluate(()=>nativeCalls),0);
  await page.locator('#dr-back').click();
  await page.evaluate(()=>App.navigate('listen'));await page.waitForSelector('#ls-situation');
  for(const sit of [...new Set(manifest.entries.map(e=>e.situation))]){
   await page.locator('#ls-situation').selectOption(sit);
   for(const item of batch.items.filter(i=>expected[i.key].situation===sit))assert.equal(await page.locator('.ls-row[data-key="'+item.key+'"]').count(),1);
  }
  for(const item of batch.items){
   await page.locator('#ls-number-input').fill(String(numbers[item.key]));
   await page.locator('#ls-number-form button[type=submit]').click();
   await page.waitForSelector('[data-number-result="'+numbers[item.key]+'"]');
   assert((await page.locator('#ls-number-result').textContent()).includes(expected[item.key].en));
  }
  await page.evaluate(()=>{ends=[];});
  await page.locator('#ls-number-select').click();
  await page.waitForFunction(()=>ends.some(s=>s.includes('/audio/ja/')),{},{timeout:30000});
  await page.locator('#ls-play').click();
  const progress=await page.evaluate(()=>({favorites:Store.progress.favorites,srs:Store.progress.srs}));
  assert.deepEqual(progress.favorites,saved.favorites);
  for(const [key,value] of Object.entries(saved.srs))assert.deepEqual(progress.srs[key],value);
  for(const item of batch.items)assert.equal(progress.srs[item.key].reps,1);
  await page.evaluate(()=>App.navigate('notes'));await page.waitForSelector('.note-entry');
  for(const width of [320,390,768,1024]){await page.setViewportSize({width,height:844});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));}
  await page.setViewportSize({width:390,height:844});
  if(process.env.PEACH_TEST_ASSETS)await page.screenshot({path:process.env.PEACH_TEST_ASSETS+'/batch-v67.png',fullPage:true,animations:'disabled'});
  assert.deepEqual(errors,[]);assert.deepEqual(bad,[]);assert.equal(await page.evaluate(()=>nativeCalls),0);
  console.log(JSON.stringify({batch:batchId,passed:true,items:batch.items.length,bilingualClips:batch.items.length*2,englishRates:5,numbers:batch.items.map(i=>numbers[i.key])}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
