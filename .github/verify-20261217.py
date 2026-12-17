import concurrent.futures,hashlib,json,subprocess,time,urllib.request
from pathlib import Path
BASE="https://infopeach2012-jpg.github.io/peach-english/"
report=json.loads(Path("docs/audio-audit/2026-12-17-additions.json").read_text())
def get(path):
    req=urllib.request.Request(BASE+path+"?v=67",headers={"Cache-Control":"no-cache","User-Agent":"Speak-Studio-validation"})
    with urllib.request.urlopen(req,timeout=60) as r:
        assert r.status==200,(path,r.status)
        return r.read()
for attempt in range(30):
    try:
        assert b"APP_VERSION = 'v67'" in get("js/app.js")
        break
    except Exception:
        if attempt==29:raise
        time.sleep(10)
paths=["index.html","js/app.js","js/speech.js","sw.js","data/notes.json","data/note_batches.json","data/situations.json","data/study_numbers.json","data/catalog.json","data/imports/2026-12-17-01.json","audio/audio_index.json","audio/ja_index.json","audio/natural-profile.json","audio/pronunciations.json","docs/lesson-notes/2026-12-17-01.md","docs/catalog/all-numbered.pdf","docs/catalog/all-numbered.txt","docs/catalog/study-numbered.txt"]
def verify(path):
    expected=subprocess.check_output(["git","ls-tree","HEAD","--",path],text=True).split()[2]
    for attempt in range(5):
        data=get(path)
        actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        if path.endswith(".txt") and actual==expected:
            body=data.decode("utf-8")
            for row in report["numbered_items"]:
                assert row["en"] in body and "No. "+str(row["number"]) in body
            print("PUBLIC_TXT_OK",path,len(data),flush=True)
        if actual==expected:return {"path":path,"bytes":len(data),"git_sha1":actual}
        time.sleep(5)
    raise AssertionError((path,expected,actual))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    checked=list(pool.map(verify,paths))
def verify_audio(item):
    path,digest=item
    data=get("audio/"+path+".mp3")
    assert hashlib.sha256(data).hexdigest()==digest,path
    return path
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    clips=list(pool.map(verify_audio,report["new_file_sha256"].items()))
result={"public_site":BASE,"version":"v67","files_matched":len(checked),"new_audio_matched":len(clips),"items":report["numbered_items"],"pdf":report["pdf"],"files":checked}
Path("work/public-check.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print("PUBLIC_CHECK="+json.dumps({k:v for k,v in result.items() if k not in ["pdf","files"]},ensure_ascii=False),flush=True)
