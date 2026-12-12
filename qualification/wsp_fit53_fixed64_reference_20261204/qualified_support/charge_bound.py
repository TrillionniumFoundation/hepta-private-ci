"""Exact source-level charge bounds; no model, candidate, draw, or optimizer."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json


def as_json(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_display_only": float(value)}


def main():
    root = Path(__file__).resolve().parent
    packet = (root / "ENVIRONMENT_REFERENCE.json").read_bytes()
    assert hashlib.sha256(packet).hexdigest() == "776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7"
    domains = json.loads(packet)["public_domains"]
    u, eta = F(1, 2**53), F(1, 2**1074)
    gamma12 = 12*u/(1-12*u)
    result = {"schema": "hepta.fit53-native-charge-bound.v1", "domains": {},
        "source_semantic_lib_sha256": "c14eef36173d706a43b06245e3de6f787b4fc0914565c6543706185cc1179f0e",
        "original_joint_task_sha256": "51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5",
        "scope": "initial zero charges, six continuing steps, initial READ budget3; fixed IID/OOD public domains",
        "premises": ["nearest-even binary64 with gradual underflow", "nonnegative finite input fees",
                     "at most3 READ fees and conservatively at most6 REPAIR fees",
                     "six latency products and at most12 charge additions", "finite magnitude below2 excludes overflow"],
        "formula": "Bcharge=(1+gamma12)*(3R+6P+6*((1+u)*L*D+eta))+12eta; Bfee=(1+u)*Bcharge+6eta",
        "fee_scope": "exact sum of native represented RN(next.charges-state.charges) fee words; monotone charges telescope before the six subtraction roundings",
        "new_worlds_drawn": 0, "model_forwards": 0, "optimizer_calls": 0}
    for name, cap in [("iid", F(616,1000)), ("ood", F(1201,1000))]:
        d = domains[name]
        R = F.from_float(max(d["prices"]))
        P = F.from_float(d["repair_price"])
        L = F.from_float(d["latency_price"])
        D = F.from_float(max(d["durations"]))
        charge = (1+gamma12)*(3*R+6*P+6*((1+u)*L*D+eta))+12*eta
        fee = (1+u)*charge+6*eta
        assert charge < 2 and fee < cap
        result["domains"][name] = {"actual_F64_inputs": {k: as_json(v) for k,v in zip(("R","P","L","D"),(R,P,L,D))},
            "charge_upper": as_json(charge), "native_fee_sum_upper": as_json(fee),
            "fixed_cap": as_json(cap), "strict_slack": as_json(cap-fee), "verified": True}
    path = root / "evidence/CHARGE_BOUND_V1.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:{"charge_upper_display":v["charge_upper"]["approximate_display_only"],
                        "fee_upper_display":v["native_fee_sum_upper"]["approximate_display_only"],
                        "slack_display":v["strict_slack"]["approximate_display_only"]}
                      for k,v in result["domains"].items()},sort_keys=True))


if __name__ == "__main__":
    main()
