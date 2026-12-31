"""Metadata-only freeze; no candidate/reference import or execution."""
import ast,hashlib,json
from pathlib import Path
P=Path("/tmp/a053-markov-box-qualification-v1")
V=Path("/workspace/scratch/a05362eb1284/markov_interval_review_v1")
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(n,x):
 b=(json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
 with (P/n).open("xb")as f:f.write(b)
 return pin(b)
old=json.loads((V/"RUN_PLAN_V1.json").read_bytes())
spec=json.loads((P/"BOX_INPUTS_V1.json").read_bytes())
names=["markov_parameter_box_q30_v1.py","PARAMETER_BOX_PROOF_AND_SCOPE_V1_ZH.md","box_reference_v1.py",
"qualify_markov_box_v1.py","run_box_qualification_supervised_v1.py","owned_children_v3.py",
"BOX_INPUTS_V1.json","EXPANDED_BOX_INPUTS_V1.jsonl","V1_SELECTED_TRANSITIONS.original.jsonl",
"V1_SELECTED_ROWS_INDEX_V1.json","INPUT_FREEZE_RECEIPT_V1.json","QUALIFICATION_PROTOCOL_V1_ZH.md",
"freeze_box_inputs_v1.py","prepare_box_supervisor_v1.py","qualifier_body_v1.py.parts",
"SUPERVISOR_FROM_QUALIFIED_V1.diff","freeze_box_plan_v1.py"]
inputs={n:pin((P/n).read_bytes())for n in names}
for n in names:
 assert inputs[n]["bytes"]<=2*1024*1024
 if n.endswith(".py"):ast.parse((P/n).read_text())
assert inputs["markov_parameter_box_q30_v1.py"]=={"bytes":4387,"sha256":"20418e7606520fb0dfba994288b8578051c4669c6e20a67baaf26609df7551a5"}
assert inputs["PARAMETER_BOX_PROOF_AND_SCOPE_V1_ZH.md"]=={"bytes":11813,"sha256":"5b871c7cf9c9374e762d893e43831d964e1fcc716f977efa05e5423fd853a398"}
assert inputs["owned_children_v3.py"]==old["inputs"]["owned_children_v3.py"]
ip=old["interpreter"];assert pin(Path(ip["path"]).read_bytes())=={"bytes":ip["bytes"],"sha256":ip["sha256"]}
expanded=[json.loads(b)for b in (P/"EXPANDED_BOX_INPUTS_V1.jsonl").read_bytes().splitlines()]
want=[dict(track=t["id"],step=i,cursor=t["initial_cursor"]+i,observation=o,box=t["box"])for t in spec["tracks"]for i,o in enumerate(t["observations"],1)]
assert expanded==want and len(want)==116
assert not Path("/tmp/a053-markov-box-first-v1").exists()
limits=old["limits"].copy()
limits.pop("maximum_reference_rational_bits",None)
limits.update(transition_output_bytes=8388608,reference_integer_bits=4096,
 maximum_original_row_bytes=65536,derived_transition_serialization_maximum=116*65536,
 maximum_true_parameter_bits=17,maximum_history_plus_updates=9,derived_true_weight_fraction_bits=307)
plan={k:old[k]for k in ["interpreter","child_environment","controller_outputs","maximum_candidate_launches","retries","fixed_input_seal_precedes_import","post_all_input_pin_checks","on_failure"]}
plan.update(schema="a053.markov-box.qualification-plan.v1",attempt="a053-markov-parameter-box-finite-functional-v1",
 status_at_freeze="SOURCE_ONLY_NOT_IMPORTED_OR_RUN",input_root=str(P),
 output_root="/tmp/a053-markov-box-first-v1",child_output="/tmp/a053-markov-box-first-v1/child",
 inputs=inputs,limits=limits,expected_counts=spec["counts"],
 child_argv_without_plan_hash=[ip["path"],"-I","-B",str(P/"qualify_markov_box_v1.py"),"--plan",str(P/"RUN_PLAN_V1.json"),"--plan-sha256"],
 child_outputs=["INPUT_SEAL.json","INITIAL_STATES.original.json","TRANSITIONS.original.jsonl","CONTROLS.original.json","RESULT.json","FINAL_EVENT.json"],
 reference_order="per step candidate first; independent references retain their own state",
 V1_algorithm_calls=0,parameter_coverage_calibrated=False,
 qualifies=["fixed finite box implementation","exact rational true parameters","MIB1 layout","declared restoration","same-information risk","20 retained point-state comparisons"],
 does_not_qualify=["true parameter calibration","extra-information baselines","arbitrary restored histories","fixed-point logit bound for boxes","Owner/native/B05","performance benchmark","cryptanalysis"])
pp=put("RUN_PLAN_V1.json",plan)
argv=[ip["path"],"-I","-B",str(P/"run_box_qualification_supervised_v1.py"),"--plan",str(P/"RUN_PLAN_V1.json"),"--plan-sha256",pp["sha256"]]
put("EXECUTION_ARGUMENTS_V1.json",dict(argv=argv,cwd=str(P),external_tool_observation_seconds=90,status="NOT_AUTHORIZED_TO_EXECUTE_YET"))
def funcs(p):return {x.name:ast.dump(x,include_attributes=False)for x in ast.parse(p.read_text()).body if isinstance(x,ast.FunctionDef)}
a=funcs(V/"run_qualification_supervised_v1.py");b=funcs(P/"run_box_qualification_supervised_v1.py")
same=[n for n in a if n!="main"and a[n]==b[n]];assert set(same)==set(a)-{"main"}
put("METADATA_FREEZE_REVIEW_V1.json",dict(plan_pin=pp,input_files=len(inputs),expanded_rows=116,
 supervisor_unchanged_functions=same,owned_helper_identical=True,candidate_and_proof_unchanged=True,
 interpreter_full_pin_same=True,candidate_imports=0,reference_imports=0,scientific_calls=0))
print(json.dumps(dict(plan_pin=pp,input_files=len(inputs),expected_counts=spec["counts"],scientific_calls=0)))

