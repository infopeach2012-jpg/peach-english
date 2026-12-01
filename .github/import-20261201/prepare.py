import json, sys, subprocess, hashlib, pathlib, collections, re, time, urllib.request, concurrent.futures
ROOT=pathlib.Path.cwd()
sys.path.insert(0,str(ROOT/'for_chatgpt'))
from import_note_batch import import_batch, normalize
read=lambda p:json.loads((ROOT/p).read_text())
write=lambda p,v:(ROOT/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
BASE='5cf0b6b243b771ea809de1313f08bcb3407c1f4a'
IDS=['2026-12-01-01']
CATS={"I'm glad you found it helpful.":"greet","I'm glad you liked the day trip.":"greet","Come back sometime soon!":"greet","I'm glad you came.":"greet","I'm glad you had a good time.":"greet","I'm glad you liked it.":"greet","I'm glad you had fun.":"greet","Come back anytime!":"greet"}
def prepare():
    (ROOT/'work').mkdir(exist_ok=True)
    before={p:read(p) for p in ['data/notes.json','data/note_batches.json','data/situations.json','audio/audio_index.json','audio/ja_index.json']}
    write('work/before.json',before)
    results=[import_batch(ROOT/f'data/imports/{b}.json') for b in IDS]
    batches={b['id']:b for b in read('data/note_batches.json')}
    sit=read('data/situations.json')
    for bid in IDS:
        for e,i in zip(read(f'data/imports/{bid}.json')['entries'],batches[bid]['items']):
            if i['key'] not in sit: sit[i['key']]=CATS[e['en']]
    write('data/situations.json',sit)
    assert read('data/notes.json')[:len(before['data/notes.json'])]==before['data/notes.json']
    assert all(sit[k]==v for k,v in before['data/situations.json'].items())
    assert sum(r['added'] for r in results)==8, results
    write('work/import-results.json',results)
    print(json.dumps(results),flush=True)
def finish():
    before=read('work/before.json'); en=read('work/english-audit.json'); ja=read('work/japanese-audit.json')
    assert not en['problems'] and not en['duration_warnings'] and not en['edge_warnings'], 'English audit warnings'
    assert not ja['problems'], 'Japanese audit problems'
    ei=read('audio/audio_index.json'); ji=read('audio/ja_index.json')['clips']
    assert all(ei[k]==v for k,v in before['audio/audio_index.json'].items())
    assert all(ji[k]==v for k,v in before['audio/ja_index.json']['clips'].items())
    changed=subprocess.check_output(['git','diff','--name-only',BASE,'--','audio/clips','audio/ja']).decode().splitlines()
    assert not changed, 'Existing audio modified: '+str(changed)
    en.pop('metrics',None)
    ja['initial_generation_on']=ja.pop('generated_on')
    ja['new_audio_generated_on']='2026-12-01'
    report={'checked_on':'2026-12-01','batches':read('work/import-results.json'),'english_engine':'Kokoro v1.0 / af_sarah',
        'new_english_files':len(ei)-len(before['audio/audio_index.json']),
        'new_japanese_files':len(ji)-len(before['audio/ja_index.json']['clips']),
        'english':en,'japanese':ja,'scope':'音声の全件機械検査。全件を人が試聴したという意味ではありません。既存音声・教材ID・提出履歴を保持。'}
    write('docs/audio-audit/2026-12-01-additions.json',report)
    for file,old,new in [('js/app.js',"APP_VERSION = 'v62'","APP_VERSION = 'v63'"),('sw.js',"'speak-studio-v62'","'speak-studio-v63'")]:
        path=ROOT/file;s=path.read_text();assert old in s;path.write_text(s.replace(old,new))
    cat=read('docs/catalog/audit.json'); count=len(read('data/notes.json'))
    text=(ROOT/'README.md').read_text().replace('# レッスンノート 1458件',f'# レッスンノート {count}件')
    text+='\n\n## 相手の体験を喜ぶ・次回の訪問を歓迎する（2026-12-01 / v63）\n\n'
    text+='[今回の8項目](https://infopeach2012-jpg.github.io/peach-english/?v=63&batch=2026-12-01-01#notes) を新規追加（n1459〜n1466）。画像10枚のうち came / had fun のピリオド・感嘆符違いをそれぞれ1項目にまとめ、両方の英文・和訳をメモに保存しました。既存教材との重複はありません。学習日は記載なし、受領日は12月1日です。\n\n'
    text+='英文・和訳を保持し、文法説明は「補足」と明記。found it helpful（役に立つと感じた）、day trip（日帰り旅行）、had a good time / had fun、sometime soon / anytime の違いを補足しました。途中までしか写っていない別カードや端末の通知は教材に含めていません。\n\n'
    text+=f'全8項目を[聞き流しの「あいさつ・雑談」](https://infopeach2012-jpg.github.io/peach-english/?v=63&listen=greet#listen)に分類。聞き流しは合計1,925件、ノートは{count:,}件、全教材・原資料は{cat["catalog_records"]:,}記録（重複を含む）。[転記・和訳・説明](docs/lesson-notes/2026-12-01-01.md)、全件検索・CSV・文章一覧も更新しました。既存ID・本文・音声・提出履歴・学習記録を保持しています。\n\n'
    text+=f'英語Kokoro v1.0 / af_sarahで{report["new_english_files"]}ファイル（8文×5速度）、日本語Open JTalk / MMDAgent Mei normalで{report["new_japanese_files"]}ファイルを追加。標準0.75倍。全英語{en["file_count"]:,}ファイル・日本語{ja["file_count"]:,}ファイルを機械検査し、問題・警告0件。[検査結果](docs/audio-audit/2026-12-01-additions.json)。人による全件試聴を意味しません。\n\n'
    text+='検証対象は全8件の表示・場面分類・英語→和訳16音声の実再生、英語5速度、既存分類・お気に入り・SRS・320〜1024px表示、全件検索、Python・音声制御の回帰テストです。公開後は公開ファイルのSHA-256と代表5文の英日再生を照合します。\n'
    (ROOT/'README.md').write_text(text)
    print(json.dumps({k:v for k,v in report.items() if k not in ['english','japanese']},ensure_ascii=False),flush=True)
def public():
    changed=subprocess.check_output(['git','diff','--name-only',BASE,'HEAD']).decode().splitlines()
    sources=list(read('docs/catalog/audit.json')['source_sha256'])
    files=sorted({p for p in changed+sources if not p.startswith('.github/') and (ROOT/p).is_file()})
    expected={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in files}
    head=subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()
    base='https://infopeach2012-jpg.github.io/peach-english/'
    def fetch(p):
        from urllib.parse import quote
        req=urllib.request.Request(base+quote(p)+'?verify='+head,headers={'Cache-Control':'no-cache'})
        with urllib.request.urlopen(req,timeout=40) as r: return r.read()
    for attempt in range(120):
        try:
            if hashlib.sha256(fetch('js/app.js')).hexdigest()==expected['js/app.js']: break
        except Exception: pass
        if attempt%6==0: print('Waiting for reviewed candidate to appear on Pages',attempt,flush=True)
        time.sleep(10)
    else: raise RuntimeError('Public candidate was not published before verification timeout')
    def check(p):
        for retry in range(6):
            try:
                assert hashlib.sha256(fetch(p)).hexdigest()==expected[p],p
                return p
            except Exception:
                if retry==5: raise
                time.sleep(5)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        checked=list(pool.map(check,files))
    write('work/public-verification.json',{'commit':head,'files':len(checked),'problems':[]})
    print('PASS public SHA-256:',len(checked),'files;',head,flush=True)
if __name__=='__main__':
    {'prepare':prepare,'finish':finish,'public':public}[sys.argv[1]]()
