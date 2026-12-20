import hashlib,json,os,subprocess,sys
from pathlib import Path
os.umask(0o077)
data=json.load(sys.stdin)
source=data["source"].encode()
assert hashlib.sha256(source).hexdigest()==data["sha256"]
root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-generative-text-ec2b-20261219-v1")
root.mkdir(parents=True,exist_ok=False)
path=root/"cloud_task.py";path.write_bytes(source)
(root/"SOURCE_ADMISSION.json").write_text(json.dumps({k:v for k,v in data.items() if k!="source"},indent=2)+"\n")
args=["/home/qian-qi/.local/bin/hepta-compute","plan","--request-id","ndu-generative-text-ec2b-20261219-v1","--source",str(path),"--provider","colab","--account","sunfo","--accelerator","T4","--timeout","600","--json"]
for name in ("INPUTS.json","PLAN.json","dependencies.log","MODEL_MANIFEST.json","OUTPUTS.json","RUN_MANIFEST.json","PREDICTIONS_FIXED_BEFORE_SCORING.json"):
 args.extend(["--artifact","ndu_text_pilot/"+name])
result=subprocess.run(args,capture_output=True,timeout=210)
(root/"plan.stdout").write_bytes(result.stdout);(root/"plan.stderr").write_bytes(result.stderr)
(root/"PLAN_EXIT.json").write_text(json.dumps({"exit_code":result.returncode,"allocation_executed":False})+"\n")
sys.stdout.buffer.write(result.stdout);sys.stderr.buffer.write(result.stderr)
raise SystemExit(result.returncode)

