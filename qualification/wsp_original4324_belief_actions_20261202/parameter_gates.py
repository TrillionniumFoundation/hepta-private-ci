"""The original Belief49-only patch, source radius, and exact inverse words."""
from fractions import Fraction as F
import copy
import json
import math
import numpy as np
import inputs as inp
import plan_math as pm
from lp_program import save_arrays

INDICES = np.asarray(list(range(4272,4320))+[4323],dtype="<i8")


def verify(original_checkpoint, candidate_checkpoint):
    before, after = inp.network_words(original_checkpoint),inp.network_words(candidate_checkpoint)
    assert np.isfinite(after).all() and np.all(np.abs(after[INDICES]) <= 8)
    assert np.all(np.abs(before[INDICES]) <= 8),"declared box must admit source Belief head"
    changed = np.flatnonzero(before.view("<u8") != after.view("<u8"))
    assert len(changed) <= 49 and set(changed) <= set(INDICES)
    assert {k:v for k,v in original_checkpoint.items() if k != "network"} == {k:v for k,v in candidate_checkpoint.items() if k != "network"}
    difference = [F(float(after[i]))-F(float(before[i])) for i in INDICES]
    square = sum((d*d for d in difference),F(0))
    source_square = sum((F(float(before[i]))**2 for i in INDICES),F(0))
    radius, radius_square = pm.radius(before[INDICES])
    assert square <= F(radius)**2
    report = {"changed_words":len(changed),"maximum_changed_words":49,"fixed_family_support_exact":True,
        "joint_squared_exact":str(square),"belief_original_squared_exact":str(source_square),
        "joint_l2_approx":math.sqrt(float(square)),
        "belief_relative_l2_approx":math.sqrt(float(square/source_square)) if source_square else None,
        "l1_displacement_exact":str(sum(map(abs,difference),F(0))),
        "linfinity_displacement_exact":str(max(map(abs,difference))),
        "radius_source_square_exact":str(radius_square),"radius_word":pm.words([radius]),
        "source_only_minimal_outward_radius":True,"radius":radius,"joint_norm_pass":True,
        "body_and_all_Q_words_identical":True,"coefficient_box_and_declared_joint_norm_passed":True}
    return before,after,changed,report


def materialize(data, proposed, out):
    assert proposed.shape == (49,) and np.isfinite(proposed).all()
    candidate = copy.deepcopy(data["checkpoint"])
    candidate["network"]["w2"][3] = [float(v) for v in proposed[:48]]
    candidate["network"]["b2"][3] = float(proposed[48])
    before, after, changed, report = verify(data["checkpoint"],candidate)
    assert after[INDICES].tobytes() == np.asarray(proposed,dtype="<f8").tobytes()
    raw = (json.dumps(candidate,separators=(",",":"),allow_nan=False)+"\n").encode()
    assert inp.network_words(inp.loads(raw)).tobytes() == after.tobytes()
    inverse = after.copy()
    patch = []
    for i in changed:
        patch.append({"index":int(i),"original_word_le_hex":before[i].tobytes().hex(),"candidate_word_le_hex":after[i].tobytes().hex()})
        inverse[i] = before[i]
    assert inverse.tobytes() == before.tobytes()
    inp.write_bytes(out / "CANDIDATE_CHECKPOINT.private.json",raw)
    inp.write_json(out / "PATCH_AND_EXACT_NORM.private.json",{"proof":report,"patch":patch,"exact_inverse_words":True})
    save_arrays(out / "PARAMETER_WORDS.private.npz",original=before,candidate=after,inverse=inverse)
    return report,{"path":str(out / "CANDIDATE_CHECKPOINT.private.json"),"bytes":len(raw),"sha256":inp.sha(raw)}
