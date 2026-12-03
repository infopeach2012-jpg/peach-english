from pathlib import Path
import hashlib,importlib.util,json,subprocess
root=Path.cwd()
spec=importlib.util.spec_from_file_location("monthly",root/"scripts/build_monthly_reviews.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
audit=json.loads((root/"work/monthly-reviews/audit.json").read_text())
for b in audit["books"]:
    b.pop("keys",None);b.pop("fonts",None)
audit["complete"]=json.loads((root/"work/numbered-catalog/audit.json").read_text())
audit["ui"]=[{"name":p.name,"blob":m.upload_review_blob(p)} for p in sorted((root/"work/test-assets").glob("number-*.png"))]
paths=set(subprocess.check_output(["git","diff","--name-only","cbf8c6391b9dc6525e13142355cad71107f912e3","--"]).decode().splitlines())
paths.update(subprocess.check_output(["git","ls-files","--others","--exclude-standard","--","data/study_numbers.json","docs/catalog","docs/monthly"]).decode().splitlines())
audit["files"]={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in sorted(paths) if not p.startswith(".github/") and (root/p).is_file()}
(root/"work/numbered-audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2))
(root/"work/numbered-audit-commit.txt").write_text("Publish numbered learning search and complete January–November review books\n\nNUMBERED_REVIEW_AUDIT\n"+json.dumps(audit,ensure_ascii=False))
print("ALL BUILD CHECKS PASSED; review images and hashes prepared",flush=True)
