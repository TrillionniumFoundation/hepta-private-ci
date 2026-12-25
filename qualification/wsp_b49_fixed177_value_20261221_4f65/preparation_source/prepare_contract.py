"""Metadata and numerical environment preparation only; no Actor or DP."""
import ast, hashlib, json, os, sys, time, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent;WORKSPACE=ROOT.parents[1]
sys.path.insert(0,str(ROOT/"source"));start=time.process_time();wall=time.monotonic()
from contract import KEY, ARMS, LAWS, PAIRS, EXPECTED, WATCH_EXPECTED
from numeric_environment import THREAD_ENV, profile
def pin(path):
 p=Path(path).resolve();raw=p.read_bytes()
 return {"path":str(p),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
for name in THREAD_ENV:os.environ[name]="1"
import numpy as np
import threadpoolctl
numeric=profile(np);numpy_root=Path(np.__file__).resolve().parent
deps={p.resolve() for p in numpy_root.rglob("*") if p.is_file() and (p.suffix in {".py",".pyc",".so"} or ".so." in p.name)}
deps.add(Path(threadpoolctl.__file__).resolve())
deps.update(Path(x["filepath"]).resolve() for x in numeric["native_pools"])
cache=Path(threadpoolctl.__cached__) if getattr(threadpoolctl,"__cached__",None) else None
if cache and cache.exists():deps.add(cache.resolve())
for line in Path("/proc/self/maps").read_text().splitlines():
 pieces=line.split();name=pieces[-1]
 if len(pieces)>5 and name.startswith("/") and any(t in Path(name).name for t in ("libm.so","libc.so","libpython")):
  deps.add(Path(name).resolve())
dependencies=[pin(p) for p in sorted(deps)]
source_pins={p.name:pin(p) for p in sorted((ROOT/"source").glob("*.py"))}
for p in (ROOT/"source").glob("*.py"):ast.parse(p.read_bytes(),filename=str(p))
base=WORKSPACE/"neuron_audit/e6_alias_preflight/inputs"
bundle=pin(base/"INPUTS_FROZEN.zip");binding_pin=pin(base/"INPUT_BYTES_BINDING.json")
binding=json.loads(Path(binding_pin["path"]).read_bytes())
with zipfile.ZipFile(bundle["path"]) as z:cases=json.loads(z.read("CASES_FROZEN.json"))["cases"]
groups={}
for rec in cases:
 key="/".join(rec[k] for k in ("cohort","source_group","stratum"));groups[key]=groups.get(key,0)+1
identity_pin=pin(ROOT/"identity_v2/RESULT.json");identity=json.loads(Path(identity_pin["path"]).read_bytes())
models={r["arm"]:pin(ROOT/"identity_v2"/r["artifact"]["path"]) for r in identity["models"]}
inputs={}
def add(x):inputs[x["path"]]=x
for x in [bundle,binding_pin,identity_pin,*models.values(),pin(ROOT/"identity_v1/RESULT.json"),pin(ROOT/"METHOD_FOR_REVIEW_ZH.md")]:add(x)
for x in identity["input_pins"]:
 if "path" in x:
  q=pin(WORKSPACE/x["path"])
  assert q["bytes"]==x["bytes"] and q["sha256"]==x["sha256"];add(q)
for name in ("qualify_model_context_once.py","qualify_model_context_v2_once.py","IDENTITY_AMENDMENT_FROZEN.json","REUSED_SOURCE_PROVENANCE.json"):
 add(pin(ROOT/name))
for name in ("REUSED_SOURCE_PROVENANCE_V2.json","BP4_R3_REPRESENTATION_COMPARISON.json","HIDDEN_CAPTURE_AMENDMENT_ZH.md"):
 add(pin(ROOT/name))
protocol={"schema":"wsp.existing-b49-three-arm.fixed177.value.protocol.v2","scientific_key":KEY,
 "review_complete":False,"workspace_root":str(WORKSPACE),"execution_root":str(ROOT/"execution_v1"),
 "scientific_output_root":str(ROOT/"execution_v1/worker"),"arms":list(ARMS),"laws":list(LAWS),
 "pairs":[list(x) for x in PAIRS],"expected_counts":EXPECTED,"source_groups":groups,
 "input_bundle":bundle,"input_binding":binding_pin,"original_binding_bundle_path":binding["bundle"]["path"],
 "identity_result":identity_pin,"models":models,"all_input_pins":list(inputs.values()),
 "source_pins":source_pins,"Python_binary":pin(sys.executable),"numeric_profile":numeric,
 "numeric_dependency_pins":dependencies,"numeric_inventory_scope":"all installed NumPy py/pyc/shared objects plus observed native BLAS, libc, libm, libpython and threadpoolctl; not an entire operating-system image",
 "limits":{"CPU_soft_hard_seconds":[180,185],"address_space_bytes":1610612736,"file_bytes":16777216,
  "child_output_bytes":167772160,"CPU_affinity":[8],"nice":15,
  "worker_process_cpu_stop_seconds":160,"worker_wall_stop_seconds":240,
  "parent_wall_timeout_seconds":300,"TERM_grace_seconds":2,"KILL_reap_seconds":5},
 "baseline_hidden_capture":"same original tanh return; H48 only; zero additional Actor/head calls",
 "baseline_observer_expected_counts":WATCH_EXPECTED,
 "all_worlds_already_exposed":True,"historical_B49_protection_rejections_retained":True,
 "deployment_admission":False,"new_parameter_candidates":0,"automatic_retry":False,
 "evaluation_law_claimed_candidate_own":False,"cloud_note":"05:00 EST inventory had two authenticated ready Colab T4s; this fixed original NumPy/Fraction DAG experiment is CPU-only",
 "acceptance":"calculation complete and preserved; never deployment acceptance or an unexposed generalization claim"}
raw=(json.dumps(protocol,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
with (ROOT/"PROTOCOL_FOR_REVIEW_V2.json").open("xb") as f:f.write(raw)
receipt={"status":"PREPARED_NOT_EXECUTED","protocol":{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},
 "source_files_AST_parsed":len(source_pins),"numeric_dependency_files":len(dependencies),"numeric_dependency_bytes":sum(x["bytes"] for x in dependencies),
 "input_pins":len(inputs),"source_groups":groups,"preparation_CPU_seconds":time.process_time()-start,
 "preparation_wall_seconds":time.monotonic()-wall,"model_JSON_parses":0,"Actor_calls":0,"DP_calls":0,"parameter_candidates":0}
with (ROOT/"PREPARATION_V2_RECEIPT.json").open("x") as f:json.dump(receipt,f,indent=2);f.write("\n")
print(json.dumps(receipt))
