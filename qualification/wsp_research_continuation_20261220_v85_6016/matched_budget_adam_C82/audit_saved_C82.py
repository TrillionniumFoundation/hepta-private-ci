"""After-only independent checks of retained C82 words, trajectories and scoring.

This program neither imports model/optimizer code nor executes a new target call.
It checks saved observations, not the correctness of the underlying derivatives.
"""
from pathlib import Path
from fractions import Fraction
from collections import Counter, defaultdict
import argparse
import csv
import hashlib
import json
import math
import os
import re
import struct
import time
import unicodedata


def need(value, label):
    if not value:
        raise ValueError(label)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def rat(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def units(raw):
    out = []
    for (word,) in struct.iter_unpack("<I", raw):
        e, f = (word >> 23) & 255, word & 0x7fffff
        need(e != 255, "finite stored F32")
        v = f if e == 0 else ((1 << 23) + f) << (e - 1)
        out.append(-v if word >> 31 else v)
    need(len(out) == 2688, "fixed support")
    return out


def normalize(text, first_line):
    text = "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c)).strip().lower()
    if first_line:
        text = text.split("\n")[0].strip()
    text = re.sub(r'[\.,;:!?"“”‘’]+$', "", text).strip()
    return text.strip("'\"")


def save(path, raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    start_wall, start_cpu = time.monotonic(), time.process_time()
    p, out = args.input, args.output
    out.mkdir(mode=0o700)
    manifest = json.loads((p.parent / "EXPORT_INDEX.json").read_bytes())
    for item in manifest["files"]:
        path = p.parent / item["name"]
        raw = path.read_bytes()
        need(len(raw) == item["bytes"] and digest(raw) == item["sha256"], "original file identity")
    result = json.loads((p / "RESULT.json").read_bytes())
    costs = json.loads((p / "COSTS.json").read_bytes())
    teacher = [json.loads(s) for s in (p / "TEACHER.jsonl").read_text().splitlines()]
    state = (p / "TRAINING_STATE.bin").read_bytes()
    slices = (p / "EDIT_SLICES.bin").read_bytes()
    need(len(slices) == 32256 and slices[:10752] == slices[21504:], "support restored exactly")
    parent, endpoint = slices[:10752], slices[10752:21504]
    parent_u = units(parent)
    parent_f = struct.unpack("<2688f", parent)
    raw_rows = [r for r in teacher if r["event"] == "RAW_TRAINING_STATE"]
    need(len(raw_rows) == 256, "all saved state records")
    by_step = defaultdict(dict)
    offset = 0
    for r in raw_rows:
        need(r["offset"] == offset and r["artifact"] == "TRAINING_STATE.bin", "contiguous state stream")
        n = 10752 if r["dtype"] == "f32le" else 21504
        need(r["dtype"] in ("f32le", "f64le") and r["bytes"] == n, "state dtype and extent")
        b = state[offset:offset+n]
        need(len(b) == n and digest(b) == r["sha256"], "state segment hash")
        need(r["stage"] not in by_step[r["step"]], "unique state stage")
        by_step[r["step"]][r["stage"]] = b
        need(all(math.isfinite(x[0]) for x in struct.iter_unpack("<f" if n == 10752 else "<d", b)), "state finite")
        offset += n
    need(offset == len(state) == 3096576 and set(by_step) == set(range(1, 33)), "complete 32-step stream")
    stages = {"parameters_before", "gradient_before_clip", "gradient_used", "parameters_unprojected",
              "projected_delta_before_RN32", "parameters_after_projection", "adam_first_moment", "adam_second_moment"}
    admissions = {r["stage"]: r for r in teacher if r["event"] == "ACTUAL_F32_ADMISSION"}
    projections = {r["step"]: r for r in teacher if r["event"] == "PROJECTION_COMPLETE"}
    steps = {r["step"]: r for r in teacher if r["event"] == "STEP_COMPLETE"}
    need(len(admissions) == 34 and len(projections) == len(steps) == 32, "exact event cardinalities")
    previous = parent
    trajectory = []
    u = Fraction(1, 1 << 53)
    gamma = ((2*2688+4)*u) / (1-(2*2688+4)*u)
    for step in range(1, 33):
        s, rec = by_step[step], projections[step]
        need(set(s) == stages and s["parameters_before"] == previous, "parameter continuity across projected steps")
        candidate = s["parameters_after_projection"]
        deltas = [v-w for v, w in zip(units(candidate), parent_u)]
        square = Fraction(sum(d*d for d in deltas), 1 << 298)
        linf = Fraction(max(abs(d) for d in deltas), 1 << 149)
        need(square <= 4 and linf <= Fraction(1, 4), "actual global and coordinate budgets")
        proof = admissions["step_"+str(step)]["proof"]
        need(proof["l2_squared_exact"] == rat(square) and proof["max_abs_delta_exact"] == rat(linf), "independent exact budget equality")
        need(rec["actual_l2_squared_exact"] == rat(square) and rec["actual_linf_exact"] == rat(linf), "projection event exact budget equality")
        need(digest(candidate) == rec["candidate_sha256"] == proof["candidate_sha256"], "actual projected word identity")
        cap, radius = .25*(1-2.0**-12), 2*(1-2.0**-12)
        need(rec["coordinate_cap_F64_hex"] == cap.hex() and rec["radius_F64_hex"] == radius.hex(), "fixed inner margins")
        proposed = struct.unpack("<2688f", s["parameters_unprojected"])
        clipped = [min(cap, max(-cap, x-y)) for x, y in zip(proposed, parent_f)]
        norm = float.fromhex(rec["clipped_F64_norm_hex"])
        exact_dot = sum((Fraction.from_float(x)**2 for x in clipped), Fraction())
        need(abs(Fraction.from_float(norm)**2-exact_dot) <= gamma*exact_dot, "saved norm within explicit scalar-rounding envelope")
        scale = radius/norm if norm > radius else 1.0
        need(scale.hex() == rec["scale_F64_hex"], "fixed radial scale")
        expected_delta = [d*scale for d in clipped]
        need(struct.pack("<2688d", *expected_delta) == s["projected_delta_before_RN32"], "scalar clip and scale reproduce all saved F64 deltas")
        rounded = b"".join(struct.pack("<f", w+d) for w, d in zip(parent_f, expected_delta))
        need(rounded == candidate, "independent scalar RN32 equals all actual projected words")
        need(struct.unpack("<f", bytes.fromhex(steps[step]["loss_f32_hex"]))[0] == steps[step]["loss_before_update"], "loss word agrees")
        trajectory.append({"step":step, "loss_before_update":steps[step]["loss_before_update"],
                           "actual_l2":math.sqrt(float(square)), "actual_linf":float(linf),
                           "radial_scale":scale, "candidate_sha256":digest(candidate)})
        previous = candidate
    need(previous == endpoint, "fixed step32 endpoint")
    need(admissions["final_endpoint"]["proof"] == result["candidate_budget"], "final budget original report binding")
    need(admissions["original_parent_zero_edit"]["proof"]["sum_squared_units"] == "0", "zero-edit parent")
    event_counts = Counter(r["event"] for r in teacher)
    for ev in ("BACKWARD_BEGIN", "BACKWARD_RETURN", "OPTIMIZER_BEGIN", "OPTIMIZER_RETURN"):
        need(event_counts[ev] == 32, "complete update events")
    generations = []
    for i in range(3):
        generations.extend(json.loads(s) for s in (p/f"GENERATIONS_{i}.jsonl").read_text().splitlines())
    need(len(generations) == 1026, "all 9x114 generations")
    grouped = defaultdict(dict)
    for row in generations:
        key = row["condition"]+"/"+row["template"]
        need(row["row"] not in grouped[key] and row["split"] == "test", "unique evaluated row")
        g = normalize(row["decoded_raw"], True)
        f = normalize(row["decoded_raw"], False)
        answers = [normalize(a, True) for a in row["answers"]]
        primary = bool(g) and any(g == a or g.startswith(a+" ") or g.startswith(a+",") for a in answers)
        need((g, f, primary, g in answers, f in answers) ==
             (row["normalized"], row["full_normalized"], row["correct"], row["strict_firstline_exact"], row["strict_fullgeneration_exact"]), "independent complete-string scoring")
        grouped[key][row["row"]] = row
    scores = {}
    for key, rows in grouped.items():
        need(set(rows) == set(range(114)), "all fixed114 per template")
        a = {"rows":114, "primary":sum(r["correct"] for r in rows.values()),
             "strict_firstline":sum(r["strict_firstline_exact"] for r in rows.values()),
             "strict_fullgeneration":sum(r["strict_fullgeneration_exact"] for r in rows.values())}
        need(a["primary"] == result["primary_scores"][key]["correct"] and
             a["strict_firstline"] == result["strict_secondary_scores"][key]["strict_firstline_exact"] and
             a["strict_fullgeneration"] == result["strict_secondary_scores"][key]["strict_fullgeneration_exact"], "reported aggregate equality")
        scores[key] = a
    for i in range(114):
        before, restored = grouped["baseline/train"][i], grouped["restored/train"][i]
        need(all(before[k] == restored[k] for k in ("input", "answers", "input_ids", "generated_suffix_ids", "decoded_raw")), "all restored generation bytes and token lists")
    teacher_batch = next(r for r in teacher if r["event"] == "FROZEN_TEACHER_BATCH")
    train_inputs = {r["input"] for r in teacher_batch["rows"]}
    test_inputs = {r["input"] for r in grouped["baseline/train"].values()}
    need(len(train_inputs) == 16 and len(test_inputs) == 114 and not train_inputs & test_inputs, "disjoint16 country inputs and114 evaluated country inputs")
    model = {name:json.loads((p/f"MODEL_{name}.json").read_bytes()) for name in ("BEFORE","CANDIDATE","RESTORED","FINAL")}
    need(model["BEFORE"] == model["RESTORED"] == model["FINAL"], "retained whole-model manifests identical")
    old = {x["name"]:x for x in model["BEFORE"]["parameters"]}
    new = {x["name"]:x for x in model["CANDIDATE"]["parameters"]}
    changed = sorted(k for k in old if old[k] != new[k])
    expected = sorted(f"model.layers.14.mlp.{kind}_proj.weight" for kind in ("gate","up","down"))
    need(old.keys() == new.keys() and changed == expected and model["BEFORE"]["buffers"] == model["CANDIDATE"]["buffers"], "only declared parameter tensors change in retained manifests")
    fw = [json.loads(s) for s in (p/"FORWARDS.jsonl").read_text().splitlines()]
    begin, returned = [r for r in fw if r["event"] == "BEGIN"], [r for r in fw if r["event"] == "RETURN"]
    need([r["ordinal"] for r in begin] == [r["ordinal"] for r in returned] == list(range(1,373)), "all372 forward pairs")
    need(sum(r["input_shape"][0] for r in begin) == costs["operations"]["root_sequence_rows"] == 8832, "actual root row count")
    need(sum(r["input_token_slots"] for r in begin) == costs["operations"]["input_token_slots"], "actual forward token slots")
    need(sum(r["attention_mask_slots"] for r in begin) == costs["operations"]["attention_mask_slots"], "actual mask slots")
    wikitext = [json.loads(s) for s in (p/"WIKITEXT.jsonl").read_text().splitlines()]
    ppl_records = {r["condition"]:r for r in wikitext if r["event"] == "PPL"}
    need(len(ppl_records) == 2, "two PPL aggregates")
    for condition, row in ppl_records.items():
        need(len(row["losses"]) == 24 and sum(row["losses"]) == row["sum_loss"], "PPL loss sum")
        mean32 = struct.pack("<f", row["sum_loss"]/24)
        need(mean32.hex() == row["mean_tensor_f32_hex"], "PPL mean RN32")
        expected_ppl = struct.pack("<f", math.exp(struct.unpack("<f", mean32)[0]))
        actual_ppl = bytes.fromhex(row["ppl_tensor_f32_hex"])
        need(abs(struct.unpack("<I",expected_ppl)[0]-struct.unpack("<I",actual_ppl)[0]) <= 1, "independent exp within one F32 ulp")
        need(struct.unpack("<f",actual_ppl)[0] == row["perplexity"] == result["WikiText_PPL"][condition]["perplexity"], "actual PPL output word")
    with (out/"TRAINING_TRAJECTORY.csv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(trajectory[0]));w.writeheader();w.writerows(trajectory)
    save(out/"SCORES.json", (json.dumps(scores,sort_keys=True)+"\n").encode())
    report = {"schema":"C82-independent-saved-evidence-audit-v1", "passed":True,
        "input_RESULT_sha256":digest((p/"RESULT.json").read_bytes()), "original_files_verified":34,
        "raw_training_records_verified":256, "raw_training_bytes_verified":len(state),
        "exact_projected_states_checked":32, "exact_F32_budget_squared_terms":32*2688,
        "all_steps_parent_relative_budget_passed":True, "scalar_F64_clip_scale_and_RN32_words_match":True,
        "norm_comparison_envelope":"relative squared-norm gamma_(2*2688+4), binary64 unit roundoff 2^-53",
        "parameter_continuity_passed":True, "step32_endpoint_sha256":digest(endpoint),
        "all1026_saved_strings_independently_scored":True, "scores":scores,
        "train16_and_test114_country_inputs_disjoint":True, "evaluation_exposure":"all114 previously exposed; no blind claim",
        "all114_restored_generation_strings_and_tokens_equal":True,
        "retained_full_model_manifests_restored":True, "changed_parameter_tensors":changed,
        "unchanged_parameter_manifest_entries":len(old)-len(changed),
        "complete_forward_pairs":372, "reported_root_rows":8832,
        "PPL_aggregation_independently_checked":True,
        "new_model_calls":0, "new_optimizer_steps":0, "new_candidates":0,
        "scope":"Saved observation consistency, exact stored-word feasibility, rounding path, and scoring; not an independent derivative or model-loss recomputation, hardware attestation, or proof of no hidden calls.",
        "wall_seconds":time.monotonic()-start_wall, "own_cpu_seconds":time.process_time()-start_cpu}
    save(out/"RESULT.json",(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps({k:v for k,v in report.items() if k not in ("scores","scope")},ensure_ascii=False))


if __name__ == "__main__":
    main()
