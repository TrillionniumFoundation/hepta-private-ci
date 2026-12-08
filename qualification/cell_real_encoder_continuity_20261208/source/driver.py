import hashlib,importlib.util,json,os,pathlib,shutil,subprocess,sys,time,traceback
BASE=pathlib.Path("/home/qian-qi/.local/share/hepta-cell-audit-043f/real-encoder-closure-v1")
ROOT=BASE/"rog-v5"; PAYLOAD=BASE/"cloud-payload"
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def write(p,x):pathlib.Path(p).write_text(json.dumps(x,sort_keys=True,indent=2)+"\n")
def run(label,args,timeout=180):
 t=time.perf_counter()
 try:
  p=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
 except subprocess.TimeoutExpired as e:
  for k in ("stdout","stderr"):
   b=getattr(e,k) or b"";(ROOT/(label+"."+k)).write_bytes(b if isinstance(b,bytes) else b.encode())
  write(ROOT/(label+".command.json"),dict(args=args,timed_out=True,wall_seconds=time.perf_counter()-t,timeout_seconds=timeout));raise
 (ROOT/(label+".stdout")).write_text(p.stdout);(ROOT/(label+".stderr")).write_text(p.stderr)
 write(ROOT/(label+".command.json"),dict(args=args,returncode=p.returncode,wall_seconds=time.perf_counter()-t))
 print(json.dumps(dict(stage=label,returncode=p.returncode,wall_seconds=time.perf_counter()-t)),flush=True)
 if p.returncode:raise RuntimeError(label+" failed; raw logs retained")
def verify():
 manifest=PAYLOAD/"PAYLOAD_MANIFEST.json"
 assert sha(manifest)=="2fba7e637128ef44a75c9a22c8ed98ae84b399e01e75399c9924174778461eba"
 for name,digest in json.loads(manifest.read_text()).items():
  if sha(PAYLOAD/name)!=digest:raise ValueError("frozen payload differs "+name)
 assert sha(PAYLOAD/"historical-native-transport-originals-v2.tar.gz")=="08754d0cf9a9d624333228e742a17840497873773a1f27c961bd11dbf1f4f068"
 for name,digest in json.loads((ROOT/"source-pin.json").read_text()).items():
  if sha(ROOT/name)!=digest:raise ValueError("Rog wrapper/plan differs "+name)
def module():
 s=importlib.util.spec_from_file_location("frozen_encoder_runner",ROOT/"runner.py");m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
mode=sys.argv[1];start=time.perf_counter()
try:
 verify()
 if mode=="prepare-environment":
  env=ROOT/"venv";run("venv",["/usr/bin/python3.12","-m","venv","--without-pip",str(env)],30)
  python=str(env/"bin/python");installer=BASE/"bootstrap-fix-v4/get-pip.py"
  assert sha(installer)=="356e0d0de21cdc348c3394084d90939b85e4246c4d14c76aee6ca4f46646ea98"
  run("seed-pip",[python,str(installer),"pip==25.3","--disable-pip-version-check","--isolated","--index-url","https://pypi.org/simple"],90)
  run("pip-cpu-torch",[python,"-m","pip","--isolated","install","--disable-pip-version-check","--index-url","https://download.pytorch.org/whl/cpu","torch==2.11.0+cpu"],300)
  run("pip-frozen-backend",[python,"-m","pip","--isolated","install","--disable-pip-version-check","--index-url","https://pypi.org/simple","transformers==4.57.3","numpy==2.1.3","tokenizers==0.22.2","safetensors==0.8.0","huggingface-hub==0.36.0"],180)
  run("environment",[python,"-c","import importlib.metadata,json,sys; print(json.dumps({'python':sys.version,'dependencies':{k:importlib.metadata.version(k) for k in ['torch','transformers','numpy','tokenizers','safetensors','huggingface-hub','pip']}}))"],30)
 elif mode=="prepare-assets":
  m=module();manifest,cost=m.prepare_assets(ROOT,PAYLOAD/"historical")
  shutil.copyfile(ROOT/"asset-preparation-cost.json",ROOT/"asset-preparation-initial-cost.json")
  print(json.dumps(dict(stage="assets-complete",manifest_sha256=sha(manifest),cost=cost)),flush=True)
 elif mode=="execute":
  with (ROOT/"execute-started.json").open("x") as f:json.dump(dict(plan_sha256=sha(ROOT/"PLAN.json"),started_unix=time.time(),forward_budget=2),f)
  m=module();report=m.run_stage(ROOT,PAYLOAD,ROOT)
  print(json.dumps(dict(stage="scientific_finished",status=report["status"],error=report.get("error"))),flush=True)
 else:raise ValueError("unknown fixed phase")
 write(ROOT/(mode+"-result.json"),dict(status="RETURNED",mode=mode,wall_seconds=time.perf_counter()-start))
except BaseException as e:
 write(ROOT/(mode+"-result.json"),dict(status="FAILED",mode=mode,wall_seconds=time.perf_counter()-start,error=dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc())))
 raise
