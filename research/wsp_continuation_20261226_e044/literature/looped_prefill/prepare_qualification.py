"""Freeze source, inputs and resource limits without importing model code."""
from pathlib import Path
import ast
import datetime
import difflib
import hashlib
import json

HERE=Path(__file__).resolve().parent
if (HERE/"PROTOCOL.json").exists():
    raise RuntimeError("protocol already frozen; no source overwrite or implicit rerun")
source=HERE/"upstream/new/weights/run.py"
raw=source.read_text()
tree=ast.parse(raw)
node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="attend")
lines=raw.splitlines(True)
replacement=("def attend(q, k, v, causal):\n"
             "    \"\"\"Hepta research copy: all-key softmax with two-axis score tiles.\"\"\"\n"
             "    return bounded_attend(q, k, v, causal, max_scores=MAX_SCORES)\n")
copy="".join(lines[:node.lineno-1])+replacement+"".join(lines[node.end_lineno:])
copy=copy.replace("import numpy as np\n","import numpy as np\nfrom bounded_attention import attend as bounded_attend\n",1)
copy=copy.replace("MAX_SCORES = 2 ** 20  # at most 8 MiB per float64 score matrix", "MAX_SCORES = 2 ** 20  # per-score-tile bound; not total KV, temporary storage or RSS")
target=HERE/"hepta_copy"
target.mkdir(exist_ok=True)
(target/"run.py").write_text(copy)
(target/"bounded_attention.py").write_bytes((HERE/"bounded_attention.py").read_bytes())
(target/"LICENSE").write_bytes((HERE/"upstream/new/LICENSE").read_bytes())
(HERE/"hepta_run.diff").write_text("".join(difflib.unified_diff(raw.splitlines(True),copy.splitlines(True),
                                                       fromfile="upstream/8b97f86/weights/run.py",tofile="hepta_copy/run.py")))
inputs=json.loads((HERE/"INPUTS.json").read_text())
files=[HERE/x for x in ("INPUTS.json","bounded_attention.py","qualify.py","run_qualification.py","prepare_qualification.py",
                       "upstream/old/weights/run.py","upstream/new/weights/run.py","upstream/new/weights/test_run.py",
                       "upstream/new/LICENSE","hepta_copy/run.py","hepta_copy/bounded_attention.py","hepta_copy/LICENSE")]
for p in sorted((HERE/"upstream/new/weights/networks").iterdir()):
    if p.suffix in (".json",".npz") and not p.name.endswith(".fetch.json"):
        files.append(p)
pins={}
for p in files:
    data=p.read_bytes()
    if p.suffix==".py": ast.parse(data)
    pins[p.relative_to(HERE).as_posix()]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
protocol={"schema":"hepta.looped-prefill-functional-protocol.v1","frozen_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "status":"FROZEN_BEFORE_QUALIFICATION","official_repository":"mbzuai-oryx/LoopedWSP",
          "old_commit":"ced6af4f31c0d603ac51f739b59ab1c23e9a724b","new_commit":"8b97f86fd85db7d6cb9da4a80ef93d75098a9b17",
          "latest_main_observed":"faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd",
          "files":pins,"resource_limits":inputs["resource_limits"],
          "acceptance":{"generated_ids_same_as_old_on_fixed_tasks":True,"same_released_weight_bytes":True,
                        "logits_tolerance":inputs["official_logit_tolerance"],"helper_tolerance":inputs["helper_reference_tolerance"],
                        "research_score_tile_elements_le_cap":True,"source_modified_after_freeze":False},
          "scope":{"cap_scaled_cases_separate_from_default":True,"full_model_benchmark_reproduction":False,
                   "million_move_hanoi_executed":False,"model_weights_edited":False,"training_or_gradient":False,
                   "Hepta_Actor_or_native_call":False,"total_memory_bound_claimed":False,
                   "universal_F64_bitwise_equivalence_claimed":False},
          "execution":"one local isolated Python process after official CPU Colab/Kaggle zero-ready receipts; no network during run"}
with (HERE/"PROTOCOL.json").open("x") as stream:
    json.dump(protocol,stream,sort_keys=True,indent=2);stream.write("\n")
payload=(HERE/"PROTOCOL.json").read_bytes()
print(json.dumps({"protocol_sha256":hashlib.sha256(payload).hexdigest(),"bytes":len(payload),"pinned_files":len(pins),
                  "frozen_at_utc":protocol["frozen_at_utc"],"science_or_qualification_executed":False}))
