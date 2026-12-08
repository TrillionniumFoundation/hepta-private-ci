#!/usr/bin/env python3
"""New numerical recovery run; previously frozen native heads must not change."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from export_router_data import ENCODER
from margin_edit_math import Q, solve_margin
from native_inference_port import strict_action, write_new
from router_math import native_outputs, numerical_head
from run_editability import quantize_exact, retention_bound, sha

FROZEN_SHA = "1d8731c227612211261376f9d23c9566dc1d01516f0d03013937bbac228098fc"


def main():
    parser = argparse.ArgumentParser()
    for name in ("geometry", "frozen", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    source = Path(__file__).parent
    frozen_raw = args.frozen.read_bytes()
    if hashlib.sha256(frozen_raw).hexdigest() != FROZEN_SHA:
        raise ValueError("original frozen numerical payload changed")
    frozen = json.loads(frozen_raw)
    geometry = json.loads((args.geometry / "INTENT.json").read_bytes())
    paths = {}
    for path, expected in geometry["source_sha256"].items():
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("original source changed")
        paths[Path(path).name] = json.loads(raw)
    rows = paths["NATIVE_COMMON_VALID_ROWS.json"]["rows"] + paths["NATIVE_RETENTION_ROWS.json"]["rows"]
    if len(rows) != 119 or [r["observation_digest"] for r in rows] != frozen["observation_order"]:
        raise ValueError("original observation order changed")
    q = np.asarray([r["features_q24"] for r in rows], dtype=np.int64)
    designs = [np.c_[np.full(119, Q, dtype=np.int64), q[:,512*a:512*(a+1)]] for a in range(4)]
    intent = {"reconstruction_run": True, "original_run_bytes_recovered": False,
              "source_sha256": geometry["source_sha256"], "frozen_native_payload_sha256": FROZEN_SHA,
              "final_data": False, "new_semantic_samples": 0, "new_encoder_forwards": 0,
              "native_executions": 0, "protocol_sha256": sha(source/"MARGIN_EDIT_RECONSTRUCTION_v2.md"),
              "code_sha256": {n:sha(source/n) for n in ("reconstruct_margin_edit.py","margin_edit_math.py","run_editability.py","router_math.py")}}
    write_new(args.output/"INTENT.json", intent)
    outcomes = []
    for parent, target in (("A","B"),("B","A")):
        name = parent+"-to-"+target+"-bounded_margin"
        original = paths["hybrid_"+parent+"_ridge_lambda0.01.json"]
        weights = np.asarray(original["weights_q24"],dtype=np.int64).reshape(6,3072)
        parent_q = [np.r_[original["bias_q24"][a],weights[a,512*a:512*(a+1)]] for a in range(4)]
        labels = ["ABCD".index(r["teacher_actions"][("A","B").index(target)]) for r in rows[:111]]
        coefficients, receipt = solve_margin(designs,parent_q,labels)
        value = {"name":name,"parent":parent,"target":target,"fit":receipt,"actual_native_execution":False,"reconstruction_run":True}
        if coefficients is None:
            write_new(args.output/(name+".json"),value)
            raise ValueError("reconstruction solver failed; frozen heads retained")
        if not np.isfinite(coefficients).all() or np.any(np.abs(coefficients)>8):
            raise ValueError("out-of-range coefficients; no clipping")
        integers = [quantize_exact(r) for r in coefficients]
        new_weights,bias = [0]*(6*3072),[0,0,0,0,0,Q//2]
        for a in range(4):
            bias[a]=integers[a][0]; start=a*3072+a*512; new_weights[start:start+512]=integers[a][1:]
        head = numerical_head("cell:exposed-editability-"+name,ENCODER,4,new_weights,bias)
        value["head"],value["continuous_parameters"] = head,coefficients.tolist()
        evaluations,expected = [],[]
        old_head=frozen["heads"]["parent-"+parent]["head"]
        for i,row in enumerate(rows):
            logits,abstain=native_outputs(head,row["features_q24"])
            old,old_u=native_outputs(old_head,row["features_q24"])
            action,before=strict_action(logits,abstain,tuple("ABCD")),strict_action(old,old_u,tuple("ABCD"))
            item={"observation_digest":row["observation_digest"],"logits_q24":logits,"action":action,"parent_action":before,"parent_logits_q24":old,"split":"train" if i<111 else "retention"}
            if i<111:
                item["target_teacher_action"]="ABCD"[labels[i]]
                item["target_margin_q24"]=logits[labels[i]]-max(v for a,v in enumerate(logits) if a!=labels[i])
            else:
                bounds=[retention_bound(designs[a][i],coefficients[a],parent_q[a]) for a in range(4)]
                difference=[abs(x-y) for x,y in zip(logits,old)]
                if any(v>b[0] for v,b in zip(difference,bounds)):
                    raise ValueError("exact protection bound violated")
                item.update(selected_action_preserved=before==action,native_logit_differences=difference,proved_per_logit_integer_bounds=[b[0] for b in bounds])
            evaluations.append(item);expected.append({"logits_q24":logits,"abstain":abstain})
        value.update(evaluations=evaluations,training_teacher_agreement=sum(r["action"]==r["target_teacher_action"] for r in evaluations[:111]),minimum_training_native_margin_q24=min(r["target_margin_q24"] for r in evaluations[:111]),protected_actions_preserved=sum(r["selected_action_preserved"] for r in evaluations[111:]))
        value["exactly_matches_pre_loss_frozen_head_and_outputs"] = head==frozen["heads"][name]["head"] and expected==frozen["heads"][name]["expected"]
        write_new(args.output/(name+".json"),value)
        if not value["exactly_matches_pre_loss_frozen_head_and_outputs"]:
            raise ValueError("reconstruction differs; frozen heads retained")
        outcomes.append({k:v for k,v in value.items() if k not in ("head","continuous_parameters","evaluations")})
    # Copy the already verified historical bytes, not a re-serialized replacement.
    with (args.output/"NATIVE_QUALIFICATION_INPUT.json").open("xb") as stream:
        stream.write(frozen_raw)
    result={**intent,"outcomes":outcomes,"wall_ns":time.perf_counter_ns()-started,"numerical_fits":2,"status":"completed"}
    write_new(args.output/"RESULT.json",result)
    print(json.dumps({k:v for k,v in result.items() if k not in ("code_sha256","source_sha256")},indent=2))


if __name__=="__main__":
    main()
