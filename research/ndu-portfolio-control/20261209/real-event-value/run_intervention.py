"""Generate paired real interventions and score delivered media under the fixed target law."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import sys

import numpy as np
import torch
from portfolio_statistics import heldout, minimize, polynomial, to_dyadic
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import configure
from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
from history_only_controller_v1.forward import complete_history_path, file_sha, write_json
from history_only_controller_v1.policy import FrozenHistoryPolicy, POLICY_DENOMINATOR, all_histories
from proper_joint_data_v1.contract import array_key, array_sha
from proper_joint_data_v1.frozen.joint_kernel_v4 import kernel
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from proper_joint_training_v1.data import TargetTable, fraction


def seed(plan, fold, block, replicate, label):
    address = f"{plan['seed_domain']}|{fold}|{block}|{replicate}|{label}"
    return int.from_bytes(hashlib.sha256(address.encode()).digest()[:8], 'big') >> 1


def seeds(plan, fold, block, replicate):
    return {"policy_seed":seed(plan,fold,block,replicate,"policy"),
            "core_seeds":[seed(plan,fold,block,replicate,f"core-{i}") for i in range(3)],
            "emission_seed":seed(plan,fold,block,replicate,"emission")}


def target_law(data, public, mask):
    group = data.by_public[(mask, array_key(public))]
    target, weights = [], []
    for entry in group["observable_law"]:
        stem = f"templates/config-{entry['representative_config_id']:03d}"
        reference = data.npz(stem + "/OBSERVATION.npz")
        decoded, pins = read_observation(data.root / stem / "media")
        assert array_key(reference) == array_key(decoded)
        assert array_sha(decoded) == entry["observation_sha256"]
        target.append(decoded)
        weights.append(fraction(entry["weight"]))
    assert sum(weights) == 1
    return target, weights, group["group_id"]


def make_policy(model_input, action):
    rows = {}
    for h in all_histories():
        chosen = ('shared', action, 'stop', 'stop')[len(h.word)]
        rows[h.key] = {a:str(POLICY_DENOMINATOR*int(a==chosen)) for a in h.legal_actions()}
    return FrozenHistoryPolicy(tensor_digest(model_input), rows, {"study":"hepta.real-event-value.two-intervention.v1","second_action":action})


def configure_model(retained, plan):
    ancestors = json.loads((retained/"fixed-inputs/inputs/CHECKPOINTS.json").read_bytes())["checkpoints"]
    entry = next(row for row in ancestors if row["label"] == plan["ancestor"])
    model, provenance = load_sampled_ancestor(retained/"ancestors", entry)
    checkpoint = retained/"qualification/slot-00/FINAL.pt"
    assert file_sha(checkpoint) == plan["checkpoint_sha256"]
    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    assert saved["completed_updates"] == 3
    assert saved["bindings"]["ancestor"] == plan["ancestor"]
    model.load_state_dict(saved["model"], strict=True)
    configure(model)
    assert tensor_digest(model.state_dict()) == tensor_digest(saved["model"])
    return model, provenance


def paired_draw(model, model_input, policies, paths, root, stream, owner):
    receipts, observations = [], []
    for policy, policy_path, action in zip(policies,paths,("text","audio"),strict=True):
        where = root/action
        with torch.no_grad():
            observation, receipt = complete_history_path(model, model_input, policy, policy_path, stream, where, owner)
        assert receipt["status"] == "delivered" and receipt["service_account"]["spent_service_credits"] == 130
        assert [edge[0] for edge in receipt["history_word"]] == ["shared",action]
        media, hashes = read_observation(where/"media")
        assert array_key(observation) == array_key(media) and hashes == receipt["media_sha256"]
        assert len(hashes)==4
        receipts.append(receipt)
        observations.append(media)
    left, right = receipts
    assert left["history_word"][0] == right["history_word"][0]
    for key in ("before_state_sha256","after_state_sha256","event_bit","core_seed"):
        assert left["core_transitions"][0][key] == right["core_transitions"][0][key]
    return left["history_word"][0][1], observations


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "retained", "output"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    plan_file = Path(__file__).parent/"PLAN.json"
    plan = json.loads(plan_file.read_bytes())
    source = args.source.resolve()
    manifest = source/"HISTORY_CONTROLLER_SOURCE_MANIFEST.json"
    assert file_sha(manifest) == plan["effective_history_source_manifest_sha256"]
    pinned = json.loads(manifest.read_bytes())["files"]
    assert set(pinned) | {manifest.name} == {p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()}
    assert all(file_sha(source/k)==digest for k,digest in pinned.items())
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    retained = args.retained.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    assert shutil.disk_usage(output).free > plan["storage_cap_bytes"]
    data = TargetTable(retained/"original-data/qualification")
    public_path = "public/mask-15/config-000.npz"
    public = data.npz(public_path)
    tensors = {k:torch.from_numpy(v.copy()).unsqueeze(0) for k,v in public.items()}
    with (output/"PUBLIC.npz").open("xb") as f:
        f.write(data.bytes(public_path))
    model, provenance = configure_model(retained, plan)
    model_before = tensor_digest(model.state_dict())
    owner = {"plan_sha256":file_sha(plan_file),"source_manifest_sha256":file_sha(manifest),
             "checkpoint_sha256":plan["checkpoint_sha256"],"state_sha256":model_before,
             "public_sha256":array_sha(public),"model_import":provenance}
    write_json(output/"BINDING.json", owner)
    write_json(output/"ENVIRONMENT.json",{"python":sys.version,"torch":str(torch.__version__),
               "numpy":str(np.__version__),"deterministic":torch.are_deterministic_algorithms_enabled(),
               "threads":torch.get_num_threads(),"interop":torch.get_num_interop_threads()})
    policies = [make_policy(tensors,a) for a in plan["actions"]]
    policy_paths = [output/f"POLICY-{a}.json" for a in plan["actions"]]
    for policy, path in zip(policies,policy_paths,strict=True):
        write_json(path,policy.payload())
    all_seeds = [s for fold in ("fit","test") for n in range(plan[fold+"_blocks"]) for k in range(2)
                 for s in [seed(plan,fold,n,k,label) for label in ("policy","core-0","core-1","core-2","emission")]]
    assert len(set(all_seeds)) == len(all_seeds) == 960
    target = None
    for fold in ("fit","test"):
        records = []
        for n in range(plan[fold+"_blocks"]):
            root = output/fold/f"block-{n:03d}"
            draws = [paired_draw(model,tensors,policies,policy_paths,root/f"rep-{k}",seeds(plan,fold,n,k),owner) for k in range(2)]
            if target is None:
                target, weights, group_id = target_law(data,public,plan["input"]["mask"])
                write_json(output/"TARGET.json",{"group_id":group_id,"weights":[str(w) for w in weights],
                           "decoded_target_shas":[array_sha(y) for y in target]})
            (b0,y0),(b1,y1) = draws
            target_scores = [[math.fsum(float(w)*kernel(y,t) for w,t in zip(weights,target,strict=True)) for y in ys] for ys in (y0,y1)]
            record = {"block":n,"bits":[b0,b1],"cross_kernel":[kernel(y,z) for y in y0 for z in y1],
                      "target_expectations":target_scores}
            write_json(root/"KERNEL.json",record)
            records.append(record)
        write_json(output/f"{fold.upper()}_RECORDS.json",records)
        if fold=="fit":
            coeff = polynomial(records)
            deployed = to_dyadic(minimize(coeff))
            fit = {"coefficient":[str(c) for c in coeff],"audio_probability_by_bit":[str(a) for a in deployed],
                   "training_best_static":[str(a) for a in minimize(coeff,static=True)],
                   "fit_bits":[sum(row["bits"].count(b) for row in records) for b in (0,1)]}
            write_json(output/"FIT_POLICY.json",fit)
        else:
            test_result = heldout(records,deployed)
    assert tensor_digest(model.state_dict())==model_before
    raw = {p.relative_to(output).as_posix():{"bytes":p.stat().st_size,"sha256":file_sha(p)} for p in sorted(output.rglob("*")) if p.is_file()}
    assert sum(v["bytes"] for v in raw.values()) < plan["storage_cap_bytes"]
    assert sum(name.endswith("/PATH.json") for name in raw)==384
    assert sum("/media/" in name for name in raw)==1536
    assert sum(name.endswith(("/CORE-00.json","/CORE-01.json")) for name in raw)==768
    write_json(output/"ORIGINAL_FILES.json",raw)
    write_json(output/"RESULT.json",{"study":plan["study"],"status":"complete","retained_input_model_same":True,
               "paths":384,"media_files":1536,"core_steps":768,"credits_per_path":130,
               "number_of_raw_files":len(raw),"raw_bytes":sum(v["bytes"] for v in raw.values()),
               "all_files_sha":file_sha(output/"ORIGINAL_FILES.json"),"fitted_policy":fit,"heldout":test_result})


if __name__ == "__main__":
    main()
