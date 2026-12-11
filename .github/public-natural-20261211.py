import concurrent.futures,hashlib,json,subprocess,time,urllib.request
from pathlib import Path
base="https://infopeach2012-jpg.github.io/peach-english/"
expected=json.loads(Path("audio/natural-profile.json").read_text())
def fetch(path):
    req=urllib.request.Request(base+path+"?v=65-verify",headers={"Cache-Control":"no-cache"})
    with urllib.request.urlopen(req,timeout=30) as r:return r.read()
for attempt in range(60):
    try:
        if json.loads(fetch("audio/natural-profile.json"))==expected and b"APP_VERSION = 'v65'" in fetch("js/app.js"):break
    except Exception:pass
    time.sleep(10)
else:raise TimeoutError("Published v65 did not become available")
index=json.loads(Path("audio/audio_index.json").read_text())
ja=json.loads(Path("audio/ja_index.json").read_text())["clips"]
keys=["p1555"+suffix for suffix in ["","@gentle","@slow","@fast","@faster"]]
keys+=[next(k for k in index if k.startswith(prefix) and "@" not in k) for prefix in ["n","d","r","s","pt_","ft_"]]
paths=["js/app.js","js/speech.js","js/listen.js","sw.js","audio/audio_index.json","audio/ja_index.json","audio/natural-profile.json","data/study_numbers.json"]
paths+=["audio/"+index[k]+".mp3" for k in keys]
paths+=["audio/"+v+".mp3" for v in list(ja.values())[:5]]
def check(path):
    data=fetch(path)
    expected_sha=subprocess.check_output(["git","ls-tree","HEAD","--",path],text=True).split()[2]
    actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    assert expected_sha==actual,(path,expected_sha,actual)
    return {"path":path,"bytes":len(data),"sha":actual}
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:results=list(pool.map(check,paths))
Path("work/public-voice-verification.json").write_text(json.dumps(results,indent=2)+"\n")
print(json.dumps({"public_version":"v65","exact_file_matches":len(results),"audio_files":sum(p.endswith(".mp3") for p in paths)},ensure_ascii=False))
