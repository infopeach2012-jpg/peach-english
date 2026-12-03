from pathlib import Path
import concurrent.futures,hashlib,io,json,time,urllib.request,urllib.error,zipfile
import fitz
root=Path.cwd()
report=json.loads((root/"work/numbered-audit.json").read_text())
site="https://infopeach2012-jpg.github.io/peach-english/"
pending=dict(report["files"])
verified={}
deadline=time.monotonic()+1800
pdfs={b["file"]:b for b in report["books"]+[report["complete"]]}
def fetch(item):
    path,digest=item
    try:
        req=urllib.request.Request(site+path+"?v=64&check="+str(int(time.time())),headers={"Cache-Control":"no-cache"})
        with urllib.request.urlopen(req,timeout=25) as response:data=response.read()
        if hashlib.sha256(data).hexdigest()!=digest:return None
        if path in pdfs:
            doc=fitz.open(stream=data,filetype="pdf")
            assert len(doc)==pdfs[path]["pages"]
        if path.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                assert archive.testzip() is None
                assert len([n for n in archive.namelist() if n.endswith(".pdf")])==11
        return path
    except (urllib.error.URLError,TimeoutError):return None
while pending and time.monotonic()<deadline:
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for path in pool.map(fetch,list(pending.items())):
            if path:
                verified[path]=pending.pop(path)
                print("PUBLIC VERIFIED "+path,flush=True)
    if pending:time.sleep(15)
assert not pending,"Public verification timed out: "+str(list(pending))
(root/"work/public-audit.json").write_text(json.dumps({"site":site,"sha256":verified},indent=2))
print("ALL PUBLIC SOURCE FILES, REGISTRY, EXPORTS, TWELVE PDFS AND ZIP VERIFIED",flush=True)
