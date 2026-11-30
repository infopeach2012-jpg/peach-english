import json, sys, subprocess, hashlib, pathlib, collections, re, time, urllib.request, concurrent.futures
ROOT=pathlib.Path.cwd()
sys.path.insert(0,str(ROOT/'for_chatgpt'))
from import_note_batch import import_batch, normalize
read=lambda p:json.loads((ROOT/p).read_text())
write=lambda p,v:(ROOT/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
BASE='bcabd5c74c414f36f40e0dfa1c2ba709da6d65d2'
IDS=['2026-11-30-01']
CATS={"At the beach, it's 80 degrees out today.":"greet","Can I have some hand sanitizer, please?":"health","Her monthly gym fee is sixty dollars.":"shop","Is that the conference room?":"work","How was the weather?":"greet","How was the food?":"food","No need to apologize. I understand.":"greet","Did you try the hotpot?":"food","How was it?":"greet","It's a good time to visit.":"travel","The best time for skiing is in winter.":"hobby","The best time for hot springs is in winter.":"travel","The camping spots are the best in fall.":"hobby","The flowers are the best.":"hobby","He tore something in his hamstring sprinting yesterday.":"health","I won't lend him money ever again.":"shop","How's this T-shirt with these jeans?":"shop","I used to love going out.":"hobby","I used to party all night.":"hobby","But not anymore!":"feel","I used to stay up all night.":"home","I used to go to the gym every day.":"health","You used to be strong.":"people","I used to be young.":"people","I miss the good old days.":"feel","Okay, how about going to a movie together?":"hobby","Wanna have a picnic together?":"hobby","Tonight's flight is cancelled, so we are driving.":"travel","Her doctor appointment is cancelled without notice.":"health","The concert is cancelled due to bad weather.":"plan","I started freelancing two years ago.":"work","That new intern's really organized.":"work","Our neighbor's really generous.":"people","She heard the news, and she felt it.":"feel","We saw the results, and we felt it.":"feel","We hate getting stuck in traffic.":"travel"}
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
    assert sum(r['added'] for r in results)==20, results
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
    ja['new_audio_generated_on']='2026-11-30'
    report={'checked_on':'2026-11-30','batches':read('work/import-results.json'),'english_engine':'Kokoro v1.0 / af_sarah',
        'new_english_files':len(ei)-len(before['audio/audio_index.json']),
        'new_japanese_files':len(ji)-len(before['audio/ja_index.json']['clips']),
        'english':en,'japanese':ja,'scope':'音声の全件機械検査。全件を人が試聴したという意味ではありません。既存音声・教材ID・提出履歴を保持。'}
    write('docs/audio-audit/2026-11-30-additions.json',report)
    for file,old,new in [('js/app.js',"APP_VERSION = 'v61'","APP_VERSION = 'v62'"),('sw.js',"'speak-studio-v61'","'speak-studio-v62'")]:
        path=ROOT/file;s=path.read_text();assert old in s;path.write_text(s.replace(old,new))
    cat=read('docs/catalog/audit.json'); count=len(read('data/notes.json'))
    text=(ROOT/'README.md').read_text().replace('# レッスンノート 1438件',f'# レッスンノート {count}件')
    text+='\n\n## 11月30日受領の画像（2026-11-30 / v62）\n\n'
    text+='[今回の36項目](https://infopeach2012-jpg.github.io/peach-english/?v=62&batch=2026-11-30-01#notes) を追加。画像39枚から「訪れるのにいい時期」「スキー」「キャンプ」の重複3枚を整理し、新規20件（n1439〜n1458）と既存16件を収録しました。既存ID・本文・音声・提出履歴・端末の学習記録を保持しています。学習日は記載なし、受領日は11月30日です。\n\n'
    text+='天気・お願い・料金、場所の確認・感想、季節のおすすめ、けが、誘い、中止・予定変更、仕事を収録。英文と画像の和訳を保持し、文法説明は「補足」と明記。英文のみの No need to apologize. I understand. には補足訳を付けました。80度は画像に単位がないため、米国式の気温表現なら華氏80°F（約26.7°C）と考えられることを補足しています。英文と和訳の時制が異なるキャンセルの2文も原文を保持しています。\n\n'
    text+=f'聞き流しの各場面に新規20件を加え、合計1,917件。ノートは{count:,}件、全教材・原資料は{cat["catalog_records"]:,}記録（重複を含む）。[転記・和訳・説明](docs/lesson-notes/2026-11-30-01.md)、全件検索・CSV・文章一覧を更新しました。\n\n'
    text+=f'英語Kokoro v1.0 / af_sarahで{report["new_english_files"]}ファイル（20文×5速度）、日本語Open JTalk / MMDAgent Mei normalで{report["new_japanese_files"]}ファイルを追加。標準0.75倍。全英語{en["file_count"]:,}ファイル・日本語{ja["file_count"]:,}ファイルを機械検査し、問題・警告0件。[検査結果](docs/audio-audit/2026-11-30-additions.json)。人による全件試聴を意味しません。\n\n'
    text+='検証対象は全36件の表示・場面分類・英語→和訳72音声の実再生、英語5速度、既存分類・お気に入り・SRS・320〜1024px表示、全件検索、Python・音声制御の回帰テストです。公開後は公開ファイルのSHA-256と代表5文の英日再生を照合します。\n'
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
