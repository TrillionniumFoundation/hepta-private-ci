"""After training retention, bind all four checkpoints before evaluation."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
from checkpoint_bytes import inspect

PUBLIC_PREFIX = "research/ndu_completion_20261219/generative_controller/neural_adapter_v4/runtime_train/originals/"
SENTINEL = "CHECKPOINT_BINDING = None  # PHASE2_BINDING_SENTINEL\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def materialize(frozen, originals, commit, output):
    assert re.fullmatch("[0-9a-f]{40}",commit)
    plan = json.loads((frozen/"PLAN.json").read_text())
    bundle = json.loads((frozen/"BUNDLE_MANIFEST.json").read_text())
    for row in json.loads((originals/"ORIGINAL_ARTIFACT_MANIFEST.json").read_text())["files"]:
        raw=(originals/row["name"]).read_bytes()
        assert len(raw)==row["bytes"] and sha(raw)==row["sha256"]
    assert (frozen/"PLAN.json").read_bytes() == (originals/"PLAN.json").read_bytes()
    assert (frozen/"TRAIN_INPUTS.json").read_bytes() == (originals/"INPUTS.json").read_bytes()
    run = json.loads((originals/"RUN_MANIFEST.json").read_text())
    assert run["passed"] and run["phase"] == "train" and run["module_identities"] == bundle["modules"]
    assert run["plan"] == plan and run["frozen_parameter_identity_before"] == run["frozen_parameter_identity_after"]
    assert run["ledger"]["sampled_generation_calls"] == 256 and run["ledger"]["optimizer_updates"] == 56
    assert run["ledger"]["teacher_feature_paths"] == 32
    retained = json.loads((originals/"CHECKPOINTS.json").read_text())
    assert retained["complete"] and retained["eval_arms"] == plan["arms"]
    fixed = json.loads((originals/"OUTPUTS_FIXED.json").read_text())
    assert fixed["outputs_fixed"] and fixed["checkpoints_sha256"] == sha((originals/"CHECKPOINTS.json").read_bytes())
    assert fixed["outputs_sha256"] == sha((originals/"OUTPUTS.json").read_bytes())
    assert fixed["plan_sha256"] == sha((originals/"PLAN.json").read_bytes())
    arms = {}
    for arm in plan["arms"]:
        row = retained["checkpoints"][arm]
        assert row["file"] == "adapter_"+arm+".safetensors" and row["eligible_for_evaluation"]
        assert row["total_training_updates"] == (8 if arm == "warm_frozen" else 24)
        identity, arrays = inspect((originals/row["file"]).read_bytes())
        assert all(identity[k] == row[k] for k in ("bytes","sha256","tensor_state_sha256","shapes"))
        if arm != "warm_frozen":
            assert row["shared_warm_tensor_sha256"] == retained["checkpoints"]["warm_frozen"]["tensor_state_sha256"]
        arms[arm] = {**identity, "url":"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+commit+"/"+PUBLIC_PREFIX+row["file"]}
    binding = {"schema":"hepta.ndu.adapter-published-checkpoint-binding.v4", "commit":commit,"arms":arms,
        "arm_order":plan["arms"],
        "complete_four_arm_binding":True, "phase1_checkpoint_manifest_sha256":sha((originals/"CHECKPOINTS.json").read_bytes()),
        "phase1_run_manifest_sha256":sha((originals/"RUN_MANIFEST.json").read_bytes()),
        "phase1_source_sha256":bundle["files"]["train_task.py"]["sha256"],
        "materialized_after_training":True,"must_be_externally_frozen_before_eval":True}
    raw = (frozen/"eval_task.template.py").read_bytes()
    assert sha(raw) == bundle["files"]["eval_task.template.py"]["sha256"]
    source = raw.decode(); assert source.count(SENTINEL) == 1
    source = source.replace(SENTINEL,"CHECKPOINT_BINDING=json.loads("+repr(json.dumps(binding,sort_keys=True))+")\n")
    ast.parse(source); assert len(source.encode()) <= 262144
    output.mkdir(parents=True,exist_ok=False)
    (output/"CHECKPOINT_BINDING.json").write_text(json.dumps(binding,indent=2,sort_keys=True)+"\n")
    (output/"eval_task.py").write_text(source)
    receipt = {"template_sha256":sha(raw),"source_sha256":sha(source.encode()),"source_bytes":len(source.encode()),
               "binding_sha256":sha((output/"CHECKPOINT_BINDING.json").read_bytes()),"model_calls":0,
               "training_precedes_materialization":True,"source_must_be_externally_retained_before_eval":True}
    (output/"MATERIALIZATION.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    return receipt


if __name__ == "__main__":
    p=argparse.ArgumentParser();p.add_argument("--frozen",type=Path,required=True)
    p.add_argument("--originals",type=Path,required=True);p.add_argument("--commit",required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    print(json.dumps(materialize(a.frozen,a.originals,a.commit,a.output),sort_keys=True))
