const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const base=process.env.PEACH_BASE_URL||'http://127.0.0.1:8023/';
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
 try {
  const context=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,serviceWorkers:'block'});
  if(process.env.PEACH_TEST_ASSETS)await context.route('https://cdn.jsdelivr.net/**',r=>r.fulfill({path:process.env.PEACH_TEST_ASSETS+'/chart.js',contentType:'text/javascript'}));
  await context.addInitScript(()=>{
   localStorage.setItem('speak.listen.v3',JSON.stringify({auto:false,ja:true,repeat:1,gap:0,playbackRevision:1,translationRevision:1,timingRevision:1}));
   localStorage.setItem('speak.voiceSource','device');
   localStorage.setItem('speak.playbackRate.v1','.75');
   localStorage.setItem('speak.progress.v1',JSON.stringify({xp:123,favorites:{p1555:true}}));
   window.mediaStarts=[];window.nativeCalls=0;
   Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[],speak(){nativeCalls++},cancel(){},resume(){}}});
   const play=HTMLMediaElement.prototype.play;
   HTMLMediaElement.prototype.play=function(...args){mediaStarts.push({src:this.src,rate:this.playbackRate});return play.apply(this,args)};
  });
  const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(base+'#listen');await page.waitForFunction(()=>window.Speech?.clipsLoaded);
  assert.equal(await page.evaluate(()=>Speech.getSource()),'clip');
  assert.equal(await page.evaluate(()=>Speech.getRate()),.75);
  assert.equal(await page.evaluate(()=>JSON.parse(localStorage.getItem('speak.progress.v1')).favorites.p1555),true);
  const index=JSON.parse(fs.readFileSync('audio/audio_index.json'));
  const ja=JSON.parse(fs.readFileSync('audio/ja_index.json')).clips;
  const keys=['p1555',...['n','d','r','s','pt_','ft_'].map(prefix=>Object.keys(index).find(k=>k.startsWith(prefix)&&!k.includes('@')))];
  const cases=[];
  for(const rate of [.6,.75,1,1.25,1.5])cases.push({key:keys[0],rate});
  for(const key of keys.slice(1))cases.push({key,rate:1});
  for(const text of ['回復してきています。','昔は外出するのが大好きでした。',...Object.keys(ja)].filter(t=>ja[t]).slice(0,3))cases.push({text,lang:'ja',rate:1});
  await page.locator('body').click({position:{x:4,y:4}});
  for(const sample of cases){
   const result=await page.evaluate(async o=>{
    Speech.stopSpeaking();
    const ok=await Speech.speak(o.text||o.key,o);
    return {ok,start:mediaStarts.at(-1),nativeCalls};
   },sample);
   assert.equal(result.ok,true,JSON.stringify(sample));
   assert.match(result.start.src,/\/natural-v1\//);
   assert.equal(result.start.rate,1);assert.equal(result.nativeCalls,0);
  }
  await page.route('**/audio/clips/natural-v1/p1555_slow.mp3',r=>r.fulfill({status:503,body:'retry'}));
  const failed=await page.evaluate(async()=>({ok:await Speech.speak('I am on the mend',{key:'p1555',rate:.75}),nativeCalls}));
  assert.equal(failed.ok,false);assert.equal(failed.nativeCalls,0);
  assert.deepEqual(errors,[]);
  fs.mkdirSync('work/browser',{recursive:true});
  await page.screenshot({path:'work/browser/natural-listen.png',fullPage:true});
  console.log(JSON.stringify({passed:true,realAudioCases:cases.length,version:await page.evaluate(()=>APP_VERSION)}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
