"""Read the frozen CPU result and extract a known-result fixture; no model calls."""
import hashlib
import json
import math
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent
BASE = Path("/workspace/scratch/c072924da547/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/full_forward_cpu_v2")
PINS = {
    "RESULT.public.json": "ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf",
    "PROTOCOL.declared.public.json": "2f13472b9dfe2212b3e8519e8ee3b09fbf93c84f3a3de27a29a24b9c2e96c9a1",
    "EXECUTION.public.json": "b6d58356fa22b312a1029f679f7d13c5a43a9367eaaf83049cc3a51dd70996ca",
}
original = {}
for name, expected in PINS.items():
    data = (BASE / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError("source identity mismatch: " + name)
    original[name] = json.loads(data)
groups = {}
for name in ["child", "unprotected_direct_guarded_ball"]:
    selected = sorted([r for r in original["RESULT.public.json"]["records"]
                       if r["configuration"] == name and r["order_index"] == 0],
                      key=lambda r: r["measurement_index"])
    if [r["measurement_index"] for r in selected] != [0, 15, 31]:
        raise RuntimeError("fixed row selection differs")
    rows = []
    for r in selected:
        values, label = r["raw_slot_logits"], r["target_semantic_class"]
        if len(values) != 7 or r["slot_to_semantic"] != list(range(7)):
            raise RuntimeError("original-order seven-candidate contract differs")
        if type(label) is not int or not 0 <= label < 7:
            raise RuntimeError("label range")
        words = []
        for value in values:
            if type(value) is not float or not math.isfinite(value):
                raise RuntimeError("finite JSON floating point required")
            encoded = struct.pack("<f", value)
            back = struct.unpack("<f", encoded)[0]
            if back != value or math.copysign(1, back) != math.copysign(1, value):
                raise RuntimeError("FP32 round-trip changes original value or zero sign")
            words.append(struct.unpack("<I", encoded)[0])
        rows.append({"measurement_index":r["measurement_index"], "label":label,
                     "logits_decimal":values, "logits_u32":words,
                     "original_record_logits_sha256":r["logits_sha256"],
                     "original_record_correct":r["correct"]})
    groups[name] = rows
if [r["label"] for r in groups["child"]] != [r["label"] for r in groups["unprotected_direct_guarded_ball"]]:
    raise RuntimeError("label sequences differ")
fixture = {
    "schema":"hepta.price-argmax.known-full-CPU-fixture.v1",
    "source_directory":str(BASE), "source_sha256":PINS,
    "candidate_sha256":"39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68",
    "child_sha256":"94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0",
    "rows":3, "classes":7, "order_index":0, "measurement_indices":[0,15,31],
    "all_seven_contiguous_candidates_valid":True, "sparse_mask_support_claimed":False,
    "groups":groups, "expected_known_counts":{"child":0,"unprotected_direct_guarded_ball":0},
    "expected_known_decision":"reject_no_strict_classification_improvement",
    "all_historical_TRAIN_and_selection_exposed":True,
    "known_result_integration_replay":True, "new_model_calls":0,
    "new_fitting_steps":0, "new_observations":0,
}
with (ROOT / "KNOWN_PRICE_FIXTURE.json").open("x") as stream:
    json.dump(fixture,stream,ensure_ascii=False,indent=2)
    stream.write("\n")
print(ROOT / "KNOWN_PRICE_FIXTURE.json")
