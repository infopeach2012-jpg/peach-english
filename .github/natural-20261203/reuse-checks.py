import json,shutil,subprocess
from pathlib import Path
tested="9f60c19f4947ac570dcd3baeec7d36634044ea6b"
job=json.loads(subprocess.check_output(["gh","api","repos/infopeach2012-jpg/peach-english/actions/jobs/149755780250"],text=True))
for name in ["Prepare checks","Install and audit every recording","Decode and play the real files in the mobile player"]:
    assert next(s for s in job["steps"] if s["name"]==name)["conclusion"]=="success",name
subprocess.run(["git","fetch","--depth=1","origin",tested],check=True)
paths=["js","tests","sw.js","data","for_chatgpt","index.html","css","audio/audio_index.json","audio/ja_index.json"]
# Compare committed input files (working indexes are regenerated deterministically).
changed=subprocess.check_output(["git","diff","--name-only",tested,"HEAD","--",*paths],text=True)
assert not changed,changed
oldhashes=json.loads(Path("work/prior-validation/natural-file-hashes.json").read_text())
newhashes=json.loads(Path("work/natural-file-hashes.json").read_text())
assert newhashes==oldhashes,"Audio changed since browser checks"
for file in Path("work/prior-validation/browser").glob("*"):shutil.copyfile(file,Path("work/browser")/file.name)
report={"run":48717579396,"job":149755780250,"tested_commit":tested,"checks":"22 audio control tests, 13 Python tests, all four real-audio mobile browser suites","same_app_and_audio":True}
Path("work/reused-checks.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report),flush=True)
