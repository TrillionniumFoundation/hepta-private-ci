"""Check finite premises and exact arithmetic; no HCSN or new-panel evaluation."""
from fractions import Fraction as F
import hashlib,json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "quadratic_readout_fp32_20270101"
records = json.loads((ROOT / "DEVELOPMENT_DIAGNOSTIC.json").read_text())["records"]
w = next(r for r in records if r["panel"] == "exposed_old768" and r["index"] == 44)
with np.load(BASE / "frozen_inputs/LP_INPUT_ARRAYS.npz", allow_pickle=False) as a:
    m = F(float(a["all_terminal_native_margin"][44]))
    assert m == F(w["parent_margin"]) and int(a["all_terminal_truth"][44]) == 1
with np.load(BASE / "frozen_inputs/PARENT.npz", allow_pickle=False) as a:
    assert np.count_nonzero(a["input_projection.weight"][:, 1:]) == 0
raw = (ROOT / "PRIOR_RAW_POLYNOMIAL_RESULT.json").read_bytes()
assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == "946ccf42b77e599640c363703233587abdbbc45c"
prior = json.loads(raw)
assert prior["producer_replay"]["passed"] and 44 in prior["evaluation"]["two_word"]["repaired_indices"]
r, tau = F(1, 8), F(float.fromhex("0x1.47b248p-6"))
gap = r - abs(m) - tau
assert gap > 0
prototypes = [v for v in records if v["panel"] == "exposed_old768" and v["index"] in (0, 490)]
hamming = [sum(a != b for a, b in zip(w["observations"], p["observations"])) for p in prototypes]
assert all(v > 0 for v in hamming)
difference = int(w["belief"]["difference"])
gain = F(difference, 6 * 40**64)
assert difference > 0 and 6 * 40**64 < 2**387 and gain > F(1, 2**5950)
assert F(1984, 2**49) < F(1, 2)
out = dict(status="PASS_FINITE_PREMISES_AND_EXACT_ARITHMETIC_ONLY", model_calls=0,
    new512_panel_evaluations=0, parent_margin=str(m), radius_gap=str(gap),
    prototype_signal_hamming=hamming, signed_joint_mass=str(gain), signed_joint_mass_display=float(gain),
    rounded_ideal_uniform_bad_mass_strict_upper="2^-5950",
    no_rounding_ideal_uniform_bad_mass_upper="2^-5951",
    net_expected_gain_strict_lower_expression=str(gain) + " - 2^-5950",
    net_expected_gain_bound_strictly_positive=True,
    actual_PRNG_probability_bound=False, new_candidate_full_qualification=False)
print(json.dumps(out, sort_keys=True))
