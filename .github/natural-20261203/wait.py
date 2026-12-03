import json,subprocess,time
for i in range(360):
    value=json.loads(subprocess.check_output(["gh","api","repos/infopeach2012-jpg/peach-english/actions/runs/47073125514"],text=True))
    if value["status"]=="completed":
        assert value["conclusion"]=="success",value["conclusion"]
        print("All 20 voice shards passed.");break
    if i%3==0:print("Voice generation is still running.",flush=True)
    time.sleep(20)
else:raise TimeoutError("Voice generation did not complete")
