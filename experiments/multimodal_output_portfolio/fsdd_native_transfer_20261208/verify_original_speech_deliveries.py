"""Recompute original paired text scores and decode every delivered media object."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import torch


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def softmax(value):
    z = value - value.max(axis=-1, keepdims=True)
    weights = np.exp(z)
    return weights / weights.sum(axis=-1, keepdims=True)


def close(one, two):
    difference = np.max(np.abs(np.asarray(one, dtype=np.longdouble) - np.asarray(two, dtype=np.longdouble)))
    check(difference <= 2e-11, "Independent score or target weight mismatch")
    return float(difference)


def evaluate(data_root, original_root, codec_path):
    check(sha(data_root / "DATA.json") == "bb1d44244adc7e8001ef5357630f096d3faa7b84fd4c873ca62f08777d554c73", "Original data")
    check(sha(original_root / "RESULT.json") == "b2d9554951b9dddf25184d97c98146d63383b0e4993b2d1116bd6435dc962270", "Original result")
    check(sha(codec_path) == "fbf7c0b0561d6cd0c38e606f3475b40f526e629dc8a17e1e7a02e090c512ca33", "Codec")
    spec = importlib.util.spec_from_file_location("retained_observable_codec", codec_path)
    codec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(codec)
    entries = read(original_root / "FILES.json")
    index = {r["path"]: r for r in entries}
    check(len(index) == len(entries), "Duplicate index")
    observed = set()
    for folder, dirs, files in os.walk(original_root, onerror=lambda e: (_ for _ in ()).throw(e), followlinks=False):
        for name in dirs:
            check(not (Path(folder) / name).is_symlink(), "Linked directory")
        for name in files:
            path = Path(folder) / name
            relative = path.relative_to(original_root).as_posix()
            check(path.is_file() and not path.is_symlink(), "Nonregular artifact")
            if relative == "FILES.json":
                continue
            check(path.stat().st_size == index[relative]["bytes"] and sha(path) == index[relative]["sha256"], "Original artifact bytes")
            observed.add(relative)
    check(observed == set(index), "Original exact set")
    cases = read(data_root / "DATA.json")["items"]
    rows = sum((sorted([r for r in cases if r["split"] == s], key=lambda r:r["git_blob"]) for s in ("train", "evaluation")), [])
    labels = np.asarray([r["digit"] for r in rows])
    result = read(original_root / "RESULT.json")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    rng = torch.get_rng_state().clone()
    outputs = {}
    inventory = Counter()
    q_error = p_error = 0.
    for arm in ("blind", "wave", "spectral"):
        folder = original_root / arm
        data = read(folder / "DELIVERIES.json")
        features = torch.load(folder / "NATIVE_FEATURES.pt", weights_only=True, map_location="cpu").numpy().astype(np.longdouble)
        states = torch.load(folder / "HEADS.pt", weights_only=True, map_location="cpu")
        check(features.shape == (420, 2, 64) and set(states) == set(data) == {"original","ce","ce_matched","proper"}, "Arm/stage population")
        for stage, state in states.items():
            w = state["weight"].numpy().astype(np.longdouble)
            b = state["bias"].numpy().astype(np.longdouble)
            logits = features @ w.T + b
            a, s = softmax(logits[:,:,:63]), softmax(logits[:,:,63:])
            target = np.stack([a[np.arange(420), j, labels] * s[:,j,0] for j in (0,1)],axis=1)
            overlap = (a[:,0]*a[:,1]).sum(axis=1) * (s[:,0]*s[:,1]).sum(axis=1)
            q = (5-target.sum(axis=1)+overlap)/6
            prediction = np.stack((logits[320:,0,:63].argmax(1), logits[320:,0,63:].argmax(1)),axis=1)
            rec = data[stage]
            check(len(rec["rows"]) == 100, "Missing original evaluation row")
            actual = greedy = 0
            for i, (stored, raw) in enumerate(zip(rec["rows"], rows[320:], strict=True)):
                check((stored["blob"],stored["speaker"],stored["digit"])==(raw["git_blob"],raw["speaker"],raw["digit"]), "Case mapping")
                q_error=max(q_error,close(q[320+i], stored["pair_q"]))
                p_error=max(p_error,close(target[320+i], stored["conditional_target_probs"]))
                check(stored["greedy"]==prediction[i].tolist(), "Native argmax")
                media = folder/"media"/stage/raw["git_blob"]
                check(set(codec.FILES.values())==set(stored["media_sha256"])=={v.name for v in media.iterdir()}, "Four actual files")
                obs, digests = codec.read_observation(media)
                check({codec.FILES[name]:value for name,value in digests.items()}==stored["media_sha256"], "Decoded file identities")
                lab = np.asarray(obs["text"]).astype(int).reshape(-1).tolist()
                check(lab==stored["delivered"], "Original physical text")
                actual += lab==[raw["digit"],0]
                greedy += stored["greedy"]==[raw["digit"],0]
                inventory.update(codec.FILES.keys())
            summary = result["arms"][arm][stage]
            check(greedy==rec["greedy_correct"]==summary["greedy_correct"] and actual==rec["actual_correct"]==summary["actual_correct"], "Physical/greedy score")
            for target_key, est in (("test_mean_q",q[320:].mean()),("test_H_plugin",1/q[320:].mean()),
                                    ("train_mean_q",q[:320].mean()),("mean_target_probability",target[320:].mean())):
                close(est,rec[target_key]);close(est,summary[target_key])
            outputs[arm+"_"+stage]={"train_q":float(q[:320].mean()),"test_q":float(q[320:].mean()),
                "test_H_plugin":float(1/q[320:].mean()),"actual_correct_of_100":actual,"greedy_correct_of_100":greedy}
    check(torch.equal(rng,torch.get_rng_state()),"Read-only verification consumed global RNG")
    check(dict(inventory)=={k:1200 for k in codec.FILES},"Physical media object count")
    return {"protocol_sha256":result["protocol_sha256"],"original_result_sha256":sha(original_root/"RESULT.json"),
            "whole_original_index_sha256":sha(original_root/"FILES.json"),"whole_original_file_count_including_index":len(index)+1,
            "whole_original_bytes_including_index":sum(e["bytes"] for e in entries)+(original_root/"FILES.json").stat().st_size,
            "actual_complete_four_modal_bundles_decoded":1200,"media_counts":dict(inventory),
            "all_paired_training_and_evaluation_scores_computed":5040,"individually_retained_evaluation_scores_checked":1200,
            "recorded_64_dimensional_readout_vectors_reapplied_to_recorded_heads":10080,
            "largest_pointwise_paired_q_difference":q_error,"largest_pointwise_target_probability_difference":p_error,
            "all_results":outputs,"new_physical_model_transitions":0,"new_asset_emissions":0,
            "new_optimizer_steps":0,"new_provider_calls":0,"verification_source_sha256":sha(Path(__file__))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("data", "original", "codec", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    report = evaluate(args.data, args.original, args.codec)
    with args.out.open("x") as handle:
        json.dump(report,handle,indent=2,sort_keys=True,allow_nan=False);handle.write("\n")
    print(json.dumps(report,sort_keys=True))
