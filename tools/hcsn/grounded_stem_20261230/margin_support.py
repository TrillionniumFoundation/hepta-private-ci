"""Supplementary audit of the real input counts behind Cartesian task counts."""
from pathlib import Path
from hashlib import sha256
import json
import numpy as np

HERE = Path(__file__).resolve().parent


def inspect(z):
    v,a = [np.array(z[k]["true_by_pred_then_reject"])[:, :10] for k in ("visual","audio")]
    C = v.sum(0)*a.sum(0) - (v*a).sum(0)
    hit = np.diag(v)*np.diag(a)
    mistakes = (v*a).sum(0)-hit
    active = (v.sum(0)>0) & (a.sum(0)>0)
    pure = active & (v.sum(0) == v.diagonal()) & (a.sum(0) == a.diagonal())
    if not np.array_equal(hit,z["same"]["per_digit_correct"]):
        raise ValueError("same count")
    if int(C.sum()) != z["conflict"]["false_release"] or int(mistakes.sum()) != z["same"]["wrong"]:
        raise ValueError("collision count")
    if not np.array_equal(pure, active & (C == 0) & (mistakes == 0)):
        raise ValueError("purity equivalence")
    return dict(visual_matching_output=v.sum(0).tolist(), audio_matching_output=a.sum(0).tolist(),
                distinct_image_inputs_in_releases=int(v.sum(0)[active].sum()),
                distinct_audio_inputs_in_releases=int(a.sum(0)[active].sum()),
                supported_digits=np.flatnonzero(active).tolist(),
                empirically_pure_digits=np.flatnonzero(pure).tolist(),
                same_wrong_by_written_digit=mistakes.tolist(),
                conflict_by_written_digit=C.tolist(),
                additional_conflicts_if_one_other_sound_reaches_each_pure_output=np.where(
                    pure, v.sum(0), 0).tolist())


def run(name):
    raw = (HERE/f"margin_{name}_results.json").read_bytes()
    rows = json.loads(raw)["routes"]
    return dict(results_sha256=sha256(raw).hexdigest(),routes={
        k:inspect(v) for k,v in rows.items() if "zero_conflict_goal" in v})


if __name__=="__main__":
    print(json.dumps({k: run(k) for k in ("dev","transfer")},sort_keys=True,indent=1))
