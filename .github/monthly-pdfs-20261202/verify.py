from pathlib import Path
import hashlib,json,time,urllib.request,urllib.error
import fitz
root=Path(__file__).resolve().parents[2]
report=json.loads((root/"work/monthly-reviews/audit.json").read_text())
site="https://infopeach2012-jpg.github.io/peach-english/"
pending={b["file"]:b for b in report["books"]}
deadline=time.monotonic()+1200
while pending and time.monotonic()<deadline:
    for path,b in list(pending.items()):
        url=site+path+"?review="+b["sha256"][:16]+"&check="+str(int(time.time()))
        try:
            with urllib.request.urlopen(url,timeout=25) as r:
                data=r.read()
                content_type=r.headers.get("Content-Type","")
            if hashlib.sha256(data).hexdigest()!=b["sha256"]:continue
            assert data.startswith(b"%PDF-"),path
            doc=fitz.open(stream=data,filetype="pdf")
            assert len(doc)==b["pages"]
            assert "10月" in doc[0].get_text() if b["month"]=="2026-10" else "11月" in doc[0].get_text()
            b["public_verified"]={"url":site+path,"content_type":content_type,"sha256":hashlib.sha256(data).hexdigest(),"pages":len(doc)}
            print("PUBLIC PDF VERIFIED "+json.dumps(b["public_verified"],ensure_ascii=False),flush=True)
            del pending[path]
        except (urllib.error.URLError,TimeoutError) as e:
            print("Waiting for Pages: "+path+" "+str(e)[:100],flush=True)
    if pending:time.sleep(10)
assert not pending,"Public PDF verification timed out: "+str(list(pending))
(root/"work/monthly-reviews/public-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print("BOTH PUBLIC PDF DOWNLOADS MATCH THE VALIDATED BUILD",flush=True)
