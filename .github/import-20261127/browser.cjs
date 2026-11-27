const {chromium}=require('playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const ids=['2026-11-25-01','2026-11-27-01'];
const batches=read('data/note_batches.json').filter(b=>ids.includes(b.id));
const manifests=Object.fromEntries(ids.map(id=>[id,read('data/imports/'+id+'.json')]));
const sits=read('data/situations.json'),en=read('audio/audio_index.json'),ja=read('audio/ja_index.json').clips;
const base=process.env.PEACH_BASE_URL||'http://127.0.0.1:8025/';
const pub=!!process.env.PUBLIC_CHECK;
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--no-sandbox','--autoplay-policy=no-user-gesture-required']});
 try{
  const ctx=await browser.newContext({viewport:{width:390,height:844},serviceWorkers:'block'});
  await ctx.route('https://cdn.jsdelivr.net/**',r=>r.fulfill({path:'work/chart.js',contentType:'text/javascript'}));
  await ctx.addInitScript(()=>{
   localStorage.setItem('speak.playbackRate.v1','0.75');
   localStorage.setItem('speak.drill.v1',JSON.stringify({ja:true,gap:0,repeat:1}));
   localStorage.setItem('speak.listen.v3',JSON.stringify({tab:'phrase',sit:'all',kind:'all',auto:false,ja:true,repeat:1,gap:0,pattern:'std',playbackRevision:1,translationRevision:1,timingRevision:1}));
   window.ends=[];window.nativeCalls=0;
   Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[],speak(){nativeCalls++;},cancel(){},resume(){}}});
   const play=HTMLMediaElement.prototype.play;
   HTMLMediaElement.prototype.play=function(...args){
    if(!this.testSeen){this.testSeen=true;this.addEventListener('ended',()=>ends.push(this.src),{capture:true});}
    return play.apply(this,args);
   };
  });
  const page=await ctx.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  for(const b of batches){
   await page.goto(base+'?v=61&batch='+b.id+'#notes');await page.waitForSelector('#notes-batch');
   assert.equal(await page.evaluate(()=>APP_VERSION),'v61');
   assert.equal(await page.locator('.note-entry').count(),b.items.length);
   for(let i=0;i<b.items.length;i++){
    const row=page.locator('[data-note-key="'+b.items[i].key+'"]'),src=manifests[b.id].entries[i];
    assert.equal(await row.locator('.note-en').textContent(),src.en);
    assert.equal(await row.locator('.note-ja').textContent(),src.ja);
    assert.equal(await row.locator('.note-explanation').textContent(),src.note);
   }
   if(!pub){
    const expected=b.items.flatMap(i=>[en[i.key+'@slow']+'.mp3',ja[i.ja.trim().toLowerCase().replace(/\s+/g,' ')]+'.mp3']);
    await page.evaluate(()=>{ends=[];});
    await page.locator('#notes-listen').click();
    await page.waitForSelector('.sp-done',{timeout:600000});
    const actual=await page.evaluate(()=>ends.map(s=>s.split('/audio/')[1]));
    assert.deepEqual(actual,expected);
    console.log('PASS all bilingual pairs:',b.id,actual.length);
   }
  }
  for(const sit of new Set(batches.flatMap(b=>b.items.map(i=>sits[i.key])))){
   await page.goto(base+'?v=61&listen='+sit+'#listen');await page.waitForSelector('#ls-situation');
   for(const i of batches.flatMap(b=>b.items).filter(i=>sits[i.key]===sit))assert.equal(await page.locator('.ls-row[data-key="'+i.key+'"]').count(),1);
  }
  await page.locator('#ls-situation').selectOption('all');
  assert.equal(await page.locator('.ls-row').count(),1897);
  if(pub){
   for(const key of ['n1415','n1416','n1424','n1430','n1438']){
    const item=batches.flatMap(b=>b.items).find(i=>i.key===key);
    await page.locator('#ls-situation').selectOption(sits[key]);await page.evaluate(()=>{ends=[];});
    await page.locator('.ls-row[data-key="'+key+'"]').click();
    await page.waitForFunction(()=>ends.length>=2,{},{timeout:60000});
    assert.deepEqual(await page.evaluate(()=>ends.slice(0,2).map(s=>s.split('/audio/')[1])),[en[key+'@slow']+'.mp3',ja[item.ja.trim().toLowerCase().replace(/\s+/g,' ')]+'.mp3']);
    if(await page.locator('#ls-play').getAttribute('aria-label')==='一時停止')await page.locator('#ls-play').click();
   }
  }else{
   await page.goto(base+'?batch=2026-11-27-01#notes');await page.waitForSelector('#notes-batch');
   for(const [rate,suffix] of [[.6,'@gentle'],[.75,'@slow'],[1,''],[1.25,'@fast'],[1.5,'@faster']]){
    await page.evaluate(r=>{Speech.setRate(r);ends=[];},rate);
    await page.locator('[data-note-play="n1438"]').click();
    await page.waitForFunction(()=>ends.length>=1,{},{timeout:30000});
    assert.equal(await page.evaluate(()=>ends[0].split('/audio/')[1]),en['n1438'+suffix]+'.mp3');
   }
  }
  for(const width of [320,390,768,1024]){await page.setViewportSize({width,height:844});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));}
  assert.equal(await page.evaluate(()=>nativeCalls),0);assert.deepEqual(errors,[]);
  console.log('PASS',pub?'PUBLIC':'LOCAL','34 texts, categories, real audio, versions and mobile layout');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
