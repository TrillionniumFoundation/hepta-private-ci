"""After-only saved action-label counts; no coefficients/lambda/gap/rank evaluation."""
from pathlib import Path
import json,hashlib,os,collections
C=Path("/home/agent/wsp601614-q147-multirow-ipm-closeout-20261221-v1")
src=C/"SUPPORT_99_SEMANTIC_COMPOSITION.json"
raw=src.read_bytes()
assert hashlib.sha256(raw).hexdigest()=="9421bbaaf9e1c36c47115a9e6a545e7322243c37f80c0b71f30415398adffaba"
value=json.loads(raw); rows=value["all_99_original_row_metadata"]
assert len(rows)==99 and len({r["original_row"] for r in rows})==99
pairs=collections.Counter()
counts=[]
for a in range(6):
 t=[r["original_row"] for r in rows if r["target_or_witness"]==a]
 o=[r["original_row"] for r in rows if r["opponent"]==a]
 roles={}
 for role in ("old_original","new_root"):
  selected=[r for r in rows if r["role"]==role]
  roles[role]={"target_rows":sum(r["target_or_witness"]==a for r in selected),
               "opponent_rows":sum(r["opponent"]==a for r in selected)}
 counts.append({"action":a,"target_rows":len(t),"opponent_rows":len(o),
                "any_role_rows":len(set(t)|set(o)),
                "target_original_rows":t,"opponent_original_rows":o,"by_role":roles})
for r in rows:
 assert r["role"] in ("old_original","new_root")
 assert r["target_or_witness"] in range(6) and r["opponent"] in range(6)
 assert r["target_or_witness"]!=r["opponent"]
 pairs[(r["role"],r["target_or_witness"],r["opponent"])]+=1
assert sum(x["target_rows"] for x in counts)==99
assert sum(x["opponent_rows"] for x in counts)==99
assert sum(x["any_role_rows"] for x in counts)==198
stored_pairs={(x["role"],x["target_or_witness"],x["opponent"]):x["rows"] for x in value["action_pair_rows"]}
assert dict(pairs)==stored_pairs
layout=Path("/workspace/scratch/601614ff46a5/neuron_q147_lp_preparation_v2/source/compile_action_rows.py")
layout_bytes=layout.read_bytes()
assert b"CONTINUATION = (1, 2, 3)" in layout_bytes
assert b"(target-1)*49+j" in layout_bytes and b"(opponent-1)*49+j" in layout_bytes
result={
 "schema":"Q147-IPM-saved-support-action-coverage-afteronly-v1",
 "source":{"path":str(src),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},
 "source_layout":{"path":str(layout),"bytes":len(layout_bytes),"sha256":hashlib.sha256(layout_bytes).hexdigest()},
 "rows":99,"actions":counts,"continuation_actions":[1,2,3],
 "terminal_actions":[0,4,5],
 "actions_absent_from_target_and_opponent":[x["action"] for x in counts if x["any_role_rows"]==0],
 "continuation_heads_absent_from_support":[x["action"] for x in counts if x["action"] in (1,2,3) and x["any_role_rows"]==0],
 "matches_saved_action_pair_counts":True,
 "scope":"Saved label coverage and already-bound action-to-Q row layout only; independent action3 readout edits leave these 99 comparisons unchanged under the fixed exact-linear contract. No assertion about new Actor/NDU or shared body changes.",
 "afteronly_coefficient_or_lambda_or_gap_or_rank_computation":0,
 "afteronly_solver_or_Actor_or_DP_or_native_or_target_import":0}
out=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
p=C/"SUPPORT_ACTION_COVERAGE.json"
if p.exists():
 assert p.read_bytes()==out,"different existing coverage"
else:
 with p.open("xb") as f:f.write(out);f.flush();os.fsync(f.fileno())
print(json.dumps({"path":str(p),"bytes":len(out),"sha256":hashlib.sha256(out).hexdigest(),
 "counts":[{k:x[k] for k in ("action","target_rows","opponent_rows","any_role_rows","by_role")} for x in counts],
 "absent":result["actions_absent_from_target_and_opponent"],
 "continuation_absent":result["continuation_heads_absent_from_support"]},sort_keys=True))

