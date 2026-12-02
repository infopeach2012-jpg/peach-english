from pathlib import Path
import hashlib,json,time,urllib.request,urllib.error,io,zipfile
import fitz
root=Path(__file__).resolve().parents[2]
report=json.loads((root/"work/monthly-reviews/audit.json").read_text())
site="https://infopeach2012-jpg.github.io/peach-english/"
pending={b["file"]:b for b in report["books"]}
pending[report["bundle"]["file"]]=report["bundle"]
deadline=time.monotonic()+1200
while pending and time.monotonic()<deadline:
    for path,b in list(pending.items()):
        url=site+path+"?review="+b["sha256"][:16]+"&check="+str(int(time.time()))
        try:
            with urllib.request.urlopen(url,timeout=25) as r:
                data=r.read()
                content_type=r.headers.get("Content-Type","")
            if hashlib.sha256(data).hexdigest()!=b["sha256"]:continue
            if path.endswith(".pdf"):
                assert data.startswith(b"%PDF-"),path
                doc=fitz.open(stream=data,filetype="pdf")
                assert len(doc)==b["pages"]
                assert str(int(b["month"][-2:]))+"月" in doc[0].get_text()
                assert b["month"][:4] in doc[0].get_text()
            else:
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    assert archive.testzip() is None
                    assert len([n for n in archive.namelist() if n.endswith(".pdf")])==b["pdf_count"]
            b["public_verified"]={"url":site+path,"content_type":content_type,"sha256":hashlib.sha256(data).hexdigest()}
            print("PUBLIC PDF VERIFIED "+json.dumps(b["public_verified"],ensure_ascii=False),flush=True)
            del pending[path]
        except (urllib.error.URLError,TimeoutError) as e:
            print("Waiting for Pages: "+path+" "+str(e)[:100],flush=True)
    if pending:time.sleep(10)
assert not pending,"Public PDF verification timed out: "+str(list(pending))
(root/"work/monthly-reviews/public-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print("ALL ELEVEN PUBLIC PDF DOWNLOADS AND ZIP MATCH THE VALIDATED BUILD",flush=True)
