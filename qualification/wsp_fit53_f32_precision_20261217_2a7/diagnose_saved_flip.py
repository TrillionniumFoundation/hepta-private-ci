"""Post-result arithmetic attribution; no Actor.predict or new data/fit."""
import ast
from fractions import Fraction as F
import gzip
import json
from pathlib import Path
import sys
import numpy as np
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "source"))
from tensor_io import active_profile, read_json, from_safetensors, canonical, sha
from original import definitions

def dot(a,b):
    return sum((F(float(x))*F(float(y)) for x,y in zip(a,b)),F(0))

def main():
    if active_profile() != read_json(ROOT / "NUMERIC_PROFILE_FROZEN.json"):
        raise ValueError("diagnostic numerical profile")
    source = ROOT / "inputs/original_sources"
    legacy = definitions((source/"legacy_task.py").read_bytes(), ("public_features",), {"np":np}, str(source/"legacy_task.py"))["public_features"]
    feature = definitions((source/"joint_task.py").read_bytes(), ("public_features",), {"np":np,"legacy_public_features":legacy}, str(source/"joint_task.py"))["public_features"]
    original = read_json(ROOT/"inputs/models/v2_fp64.json.gz")
    f32 = from_safetensors(original, ROOT/"artifacts/v2_f32.safetensors", "33408beb3050899eda03d4cf531ce9d1c8b1ff71b4c08432463a0384b8ec24fe")
    flips = read_json(ROOT/"F32_FLIP_DIAGNOSTIC.private.json")
    rows = []
    for flip in flips:
        prefix, i = flip["world"], flip["index"]
        world = read_json(ROOT/("inputs/worlds/"+prefix+".json.gz"))
        with np.load(ROOT/("output/worlds.private/"+prefix+".npz"),allow_pickle=False) as data:
            x = np.r_[feature(world["public"],world["states"][i]),data["mass"][i],data["bank"][i]]
        weights = [{k:np.asarray(v) for k,v in m["network"].items()} for m in (original,f32)]
        hidden = [np.tanh(n["w1"] @ x+n["b1"]) for n in weights]
        scores = [n["w2"] @ h+n["b2"] for n,h in zip(weights,hidden)]
        old_head = weights[0]["w2"][0]-weights[0]["w2"][1]
        new_head = weights[1]["w2"][0]-weights[1]["w2"][1]
        # Preserve differences as rational subtraction of the stored words,
        # rather than rounding w_wait-w_read before taking the dot.
        a0 = [F(float(x))-F(float(y)) for x,y in zip(weights[0]["w2"][0],weights[0]["w2"][1])]
        a1 = [F(float(x))-F(float(y)) for x,y in zip(weights[1]["w2"][0],weights[1]["w2"][1])]
        h0,h1 = [list(map(lambda x:F(float(x)),h)) for h in hidden]
        b0 = F(float(weights[0]["b2"][0]))-F(float(weights[0]["b2"][1]))
        b1 = F(float(weights[1]["b2"][0]))-F(float(weights[1]["b2"][1]))
        dotf=lambda a,b:sum((x*y for x,y in zip(a,b)),F(0))
        m0,m1=dotf(a0,h0)+b0,dotf(a1,h1)+b1
        hidden_effect=dotf(a0,[y-x for x,y in zip(h0,h1)])
        weight_effect=dotf([y-x for x,y in zip(a0,a1)],h0)+(b1-b0)
        interaction=dotf([y-x for x,y in zip(a0,a1)],[y-x for x,y in zip(h0,h1)])
        assert m1-m0 == hidden_effect+weight_effect+interaction
        actual0=F(flip["old_q"][1])-F(flip["old_q"][2])
        actual1=F(flip["new_q"][1])-F(flip["new_q"][2])
        assert scores[0][:3].tolist()==flip["old_q"][1:4]
        assert scores[1][:3].tolist()==flip["new_q"][1:4]
        components={"hidden_effect":hidden_effect,"head_and_bias_effect":weight_effect,
            "cross_term":interaction,"exact_linear_margin_old":m0,"exact_linear_margin_new":m1,
            "actual_fp64_output_margin_old":actual0,"actual_fp64_output_margin_new":actual1,
            "old_dot_rounding_residual":actual0-m0,"new_dot_rounding_residual":actual1-m1}
        rows.append({**flip,"hidden_max_abs_change":float(np.max(np.abs(hidden[1]-hidden[0]))),
            "hidden_changed_words":int(np.count_nonzero(hidden[0].view(np.uint64)!=hidden[1].view(np.uint64))),
            "reconstructed_continuation_outputs_bit_match_both_saved_arms":True,
            "components":{k:{"exact":str(v),"float":float(v)} for k,v in components.items()}})
    result={"status":"completed","rows":rows,"new_original_actor_predict_calls":0,
        "new_worlds":0,"new_seed_draws":0,"optimizer_calls":0,
        "scope":"post-result deterministic hidden and exact readout arithmetic attribution from already saved representation and matrices"}
    (ROOT/"F32_FLIP_ATTRIBUTION.private.json").write_bytes(canonical(result)+b"\n")
    print(json.dumps({"status":result["status"],"rows":[{"world":r["world"],"state":r["index"],
        "hidden_max_abs_change":r["hidden_max_abs_change"],"components":{k:v["float"] for k,v in r["components"].items()}} for r in rows]},indent=2))

if __name__=="__main__":main()
