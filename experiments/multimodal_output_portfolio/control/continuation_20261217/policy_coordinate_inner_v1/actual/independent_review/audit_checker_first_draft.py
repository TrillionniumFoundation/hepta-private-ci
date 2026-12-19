#!/usr/bin/env python3
"""Audit saved policy-coordinate bytes/JSON only; no candidate imports or actor/core calls."""
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
from fractions import Fraction as F
from functools import lru_cache
import zipfile

BASE = Path("/tmp/hepta_ndu_20261217")
ROOT = BASE / "policy_coordinate_inner_originals_60"
ZIP = BASE / "policy_coordinate_inner_originals_60.zip"
OUT = BASE / "policy_coordinate_independent_actual_audit_v1"
OLD = BASE / "hildreth_slot_batch_490_originals/three_root_hildreth_slot_batch_v2/calculation/checkpoints/joint_gated_proposal_01.f32le"
PRIMARY = {
    "result.json": ("41cc00eeb4114dbbd632c24fd472c9888f13fb81", 10785, "bcb37d6f4c028c3f292bdad704e19670253a0c840dcdbb43ec204f7d64d121c3"),
    "ARTIFACT_MANIFEST.json": ("835e84ccf34e3716e31287fe39b1e36964955c2b", 8831, "b4e1b3cd0f485cf50fa85259691f9535ee62ecb48bb889f0775e0cba58c35117"),
    "selection.json": ("766ac9fd7e4d8ebb0f2f99ce34293cececfabb31", 22933, "9a11814583fd32104bdec5cdb1fbbae3f4491455eb62542fbe3eb06ae028eece"),
    "evaluation.json": ("eb246aec098e3dea2f159028dfcc0f48a10c74dc", 34271, "c430129827556ee6aa9b5c117da650a909722114e6f222b49045cf0600c80f1d"),
    "policy_word_diff.json": ("feb6b55e44e4ac65f0ae774f512a699ff2969585", 15606, "3a158a53e1afe0d90a0c730da61564c91a30dc9aaa472043c02e961e2f10c7a5"),
}
COUNTS = collections.Counter()
def need(ok, category, label):
    COUNTS[category] += 1
    if not ok:
        raise ValueError(category + ": " + label)
def digest(b):
    return hashlib.sha256(b).hexdigest()
def identity(b):
    return {"bytes": len(b), "sha256": digest(b),
            "git_blob": hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()}
def fp(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)
def read(p):
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "local_bytes", str(p))
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read()
        need(fp(before) == fp(os.fstat(fd)) == fp(p.lstat()), "local_bytes", "stable " + str(p))
        need(len(raw) == before.st_size, "local_bytes", "length " + str(p))
        return raw
    finally:
        os.close(fd)
def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
def parse(raw):
    return json.loads(raw)
def pair(v):
    return [str(v.numerator), str(v.denominator)]
def rat(v):
    return F(int(v["numerator"]), int(v["denominator"])) if isinstance(v, dict) else F(int(v[0]), int(v[1]))
def f32q(word):
    u = int.from_bytes(word, "little")
    e, m = (u >> 23) & 255, u & ((1 << 23) - 1)
    need(e != 255, "f32_data", "finite word")
    value = F(m, 1 << 149) if e == 0 else F((1 << 23) + m) * F(2) ** (e - 150)
    return -value if u >> 31 else value
def nearest_word(exact, word):
    u = int.from_bytes(word, "little")
    value = f32q(word)
    if value == 0:
        previous, following = -F(1, 1 << 149), F(1, 1 << 149)
    else:
        previous_u, following_u = (u+1, u-1) if u >> 31 else (u-1, u+1)
        previous, following = f32q(previous_u.to_bytes(4, "little")), f32q(following_u.to_bytes(4, "little"))
    twice, lo, hi = 2*exact, previous+value, value+following
    need(lo <= twice <= hi and ((twice != lo and twice != hi) or u % 2 == 0),
         "coordinate_words", "nearest-even F32 coordinate")
@lru_cache(maxsize=None)
def represented_counts(raw, legal):
    values = tuple(f32q(raw[4*j:4*j+4]) for j in range(5))
    need(len(raw) == 20 and all(v > 0 for v in values), "count_arithmetic", "positive five F32 words")
    denominator = sum(values[j] for j in legal)
    normalized = tuple(values[j]/denominator if j in legal else F(0) for j in range(5))
    quotas = [(16-len(legal))*v for v in normalized]
    floor = [q.numerator // q.denominator for q in quotas]
    remaining = 16-len(legal)-sum(floor)
    order = sorted(legal, key=lambda j: (-(quotas[j]-floor[j]), j))
    for j in order[:remaining]:
        floor[j] += 1
    result = tuple(floor[j] + int(j in legal) for j in range(5))
    need(sum(result) == 16 and all(result[j] > 0 for j in legal)
         and all(result[j] == 0 for j in range(5) if j not in legal),
         "count_arithmetic", "legal exact mass")
    return result, normalized
def leaf_counts(nodes):
    result = []
    for tree in range(8):
        local = nodes[9*tree:9*(tree+1)]
        k = local[0]
        row = [64*k[4]]
        for branch, ell in enumerate(local[1:]):
            a = branch // 2
            row.append(2*k[a]*ell[4])
            row.extend(k[a]*ell[b] for b in range(4) for _ in range(2))
        need(len(row) == 73 and sum(row) == 1024, "leaf_law", "73 paths/1024 mass")
        result.extend(row)
    return result
def verify_observed_policy(phex, observed_nodes, trees):
    raw = bytes.fromhex(phex)
    need(len(raw) == 1440 and len(observed_nodes) == 72, "saved_policy", "72 actual probability vectors")
    state_alias, history_alias, rebuilt = {}, {}, []
    for i, node in enumerate(n for t in trees for n in t["policy_nodes"]):
        remaining = 2 if i % 9 == 0 else 1
        legal = tuple([m for m in range(4) if remaining > 0] +
                      ([4] if all(node["completed_modalities"]) else []))
        need(legal == tuple(node["legal_actions"]) and remaining == node["remaining_refines"],
             "saved_policy", "complete legal menu")
        part = raw[20*i:20*i+20]
        counts, normalized = represented_counts(part, legal)
        need(list(counts) == observed_nodes[i], "saved_policy", "saved probabilities imply saved integer counts")
        key = (node["state_f32_hex"], remaining, legal)
        value = (part, counts)
        need(state_alias.setdefault(key, value) == value, "saved_policy", "same recorded NN input")
        need(history_alias.setdefault(node["public_history_sha256"], (key, value)) == (key, value),
             "saved_policy", "same saved public-history alias")
        rebuilt.append(list(counts))
    return leaf_counts(rebuilt)
def check_interval(report, leaf_mass, trees):
    leaves = [l for t in trees for l in t["leaves"]]
    atoms = [{"count": n, "reward_q32_raw": l["reward_q32_raw"],
              "continuation_f64_bits": "0000000000000000"}
             for n, l in zip(leaf_mass, leaves) if n > 0]
    raw = canonical({"eta_f64_bits": "3ff0000000000000", "atoms": atoms})
    need(report["input_sha256"] == digest(raw) and report["atom_count"] == len(atoms)
         and report["total_count"] == sum(leaf_mass) == 8192, "interval_binding", "complete count/reward law")
    center = min(F(a["reward_q32_raw"], 1 << 32) for a in atoms)
    maximum = max(F(a["reward_q32_raw"], 1 << 32) for a in atoms)
    lo, hi = (rat(report["ce_interval"][k]) for k in ("lower", "upper"))
    pl, pu = (rat(report["partition_interval"][k]) for k in ("lower", "upper"))
    need(rat(report["center"]) == center and rat(report["maximum"]) == maximum
         and center <= lo <= hi <= maximum and hi-lo <= F(1, 1 << 100)
         and F(1, 8192) <= pl <= pu <= 1, "interval_binding", "saved rational endpoints/domain/width")
    return raw
def expected_gain(old, new):
    lower = rat(new["ce_interval"]["lower"]) - rat(old["ce_interval"]["upper"])
    threshold = F(1, 1 << 32)
    return {"new_minus_old_quantized_ce_lower": pair(lower),
            "required_unquantized_margin": pair(threshold),
            "strictly_accepted": lower > threshold,
            "unquantized_ce_gain_lower": pair(lower-threshold)}
def pattern(nodes, baseline):
    freq = collections.Counter(sum(v*17**j for j, v in enumerate(row)) for row in nodes)
    return {"distinct_count_patterns": len(freq),
            "count_pattern_frequencies": [[k, freq[k]] for k in sorted(freq)],
            "changed_node_positions": [i for i, (a, b) in enumerate(zip(nodes, baseline)) if a != b]}
def pins_equal(raw, pin):
    return len(raw) == pin["bytes"] and digest(raw) == pin["sha256"]

def main():
    root_receipt_raw = read(BASE / "POLICY_COORDINATE_ARCHIVE_RECEPTION.json")
    root_receipt = parse(root_receipt_raw)
    zip_raw = read(ZIP)
    need(pins_equal(zip_raw, root_receipt["archive"]), "archive", "ROOT ZIP identity")
    raw = {p.name: read(p) for p in sorted(ROOT.iterdir())}
    manifest, result = parse(raw["ARTIFACT_MANIFEST.json"]), parse(raw["result.json"])
    names = set(manifest["files"]) | {"ARTIFACT_MANIFEST.json"}
    need(len(raw) == len(names) == 60 and set(raw) == names, "archive", "local exact 60 names")
    need(manifest["complete"] is True and manifest["manifest_excludes_itself"] is True,
         "archive", "manifest declaration")
    with zipfile.ZipFile(ZIP) as archive:
        need(len(archive.infolist()) == len(set(archive.namelist())) == 60
             and set(archive.namelist()) == names and archive.testzip() is None,
             "archive", "ZIP exact names/CRC")
        for name in names:
            need(archive.read(name) == raw[name], "archive", "ZIP/local byte equality " + name)
    for name, pin in manifest["files"].items():
        need(pins_equal(raw[name], pin), "archive", "manifest identity " + name)
    for name, (git, size, sha) in PRIMARY.items():
        need(identity(raw[name]) == {"bytes": size, "sha256": sha, "git_blob": git},
             "primary", "immutable original " + name)
    listed = result["completed_files"]
    need(len(listed) == 58 and len({v["name"] for v in listed}) == 58,
         "primary", "58 pre-result files")
    for entry in listed:
        need(entry["name"] in manifest["files"] and
             {k: entry[k] for k in ("bytes", "sha256")} == manifest["files"][entry["name"]],
             "primary", "completed list/manifest")
    need(set(v["name"] for v in listed) == names - {"ARTIFACT_MANIFEST.json", "result.json"}
         and result["file_count_including_result_and_manifest"] == 60,
         "primary", "result plus manifest self counting")
    selection, evaluation, word_diff = (parse(raw[n]) for n in ("selection.json", "evaluation.json", "policy_word_diff.json"))
    need(pins_equal(raw["selection.json"], result["selection"])
         and evaluation["selection_sha256"] == digest(raw["selection.json"]), "primary", "selection dependency")
    old, selected = read(OLD), raw["selected_checkpoint.f32le"]
    baseline_policy, selected_policy, bias_policy = (raw[n] for n in (
        "baseline_policy.f32le", "selected_policy.f32le", "bias_update_policy.f32le"))
    layout = parse(raw["baseline_layout.original.json"])
    need(len(old) == len(selected) == 3308492 and digest(old) == word_diff["baseline_checkpoint_sha256"]
         == layout["sha256"] == "dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e",
         "checkpoint", "old checkpoint/layout role")
    need(selected[:57088] == old[:57088] and selected[57548:] == old[57548:]
         and baseline_policy == old[57088:57548] and selected_policy == selected[57088:57548],
         "checkpoint", "all nonpolicy bytes identical")
    need(all(len(v) == 460 for v in (baseline_policy, selected_policy, bias_policy)),
         "checkpoint", "115 words")
    for row in word_diff["rows"]:
        i = row["coordinate"]
        need(row == {"coordinate": i, "checkpoint_byte_offset": 57088+4*i,
                     "baseline_word": baseline_policy[4*i:4*i+4].hex(),
                     "selected_word": selected_policy[4*i:4*i+4].hex(),
                     "bias_update_word": bias_policy[4*i:4*i+4].hex()},
             "checkpoint", "each word diff")
    need([r["coordinate"] for r in word_diff["rows"]] == list(range(115))
         and [i for i in range(115) if selected_policy[4*i:4*i+4] != baseline_policy[4*i:4*i+4]] == [106]
         and [i for i in range(115) if bias_policy[4*i:4*i+4] != baseline_policy[4*i:4*i+4]] == [114],
         "checkpoint", "exact one-word selected/bias changes")
    need(digest(selected) == word_diff["selected_checkpoint_sha256"]
         and digest(selected_policy) == selection["best_all_policy"]["policy_f32le_sha256"],
         "checkpoint", "selected binary/original role binding")
    trees = [parse(raw[f"train_{i:02d}.original.json"]) for i in range(8)]
    eval_trees = [parse(raw[f"eval_{i:02d}.original.json"]) for i in range(8)]
    baseline = selection["baseline"]
    base_nodes = baseline["node_counts"]
    base_counts = verify_observed_policy(baseline["node_policy_f32le_hex"], base_nodes, trees)
    need(base_counts == baseline["all_canonical_leaf_counts"]
         and baseline["node_policy_f32le_hex"] == "".join(n["policy_f32_hex"] for t in trees for n in t["policy_nodes"])
         and base_nodes == [n["integer_counts"] for t in trees for n in t["policy_nodes"]],
         "baseline", "saved baseline probabilities/counts unchanged")
    base_law = check_interval(baseline["interval"], base_counts, trees)
    need(base_law == raw["train_interval_input.original.json"], "baseline", "original strict input bytes")
    original_reference = parse(raw["train_interval.original.json"])
    need(all(original_reference[k] == v for k, v in baseline["interval"].items()),
         "baseline", "seven cached fields equal saved original reference")
    laws, rows, best, best_bias = {tuple(base_counts): baseline["interval"]}, [], baseline, baseline
    transitions, bias_transitions = [], []
    candidate_summaries = []
    for part in range(23):
        lines = raw[f"candidates_{part:02d}.jsonl"].splitlines(keepends=True)
        need(len(lines) == 40, "enumeration", "40 original rows per part")
        for line in lines:
            row = parse(line)
            i = len(rows); coordinate, rem = divmod(i, 8)
            step = (F(1, 64), F(1, 16), F(1, 4), F(1))[rem // 2]
            sign = (-1, 1)[rem % 2]
            need(line == canonical(row)+b"\n" and len(line) <= 8192,
                 "enumeration", "canonical retained record")
            need((row["index"], row["coordinate"], row["parameter"], row["step"], row["sign"],
                  row["bias_update_subset"], row["status"]) ==
                 (i, coordinate, "policy_w" if coordinate < 110 else "policy_b", pair(step), sign,
                  coordinate >= 110, "evaluated"), "enumeration", "fixed full order")
            old_word = baseline_policy[4*coordinate:4*coordinate+4]
            new_word = bytes.fromhex(row["new_f32le_hex"])
            need(row["old_f32le_hex"] == old_word.hex() and old_word != new_word
                 and abs(f32q(new_word)) <= 4, "coordinate_words", "original word/box/change")
            nearest_word(f32q(old_word)+sign*step, new_word)
            nodes = [row["node_counts_flat"][j:j+5] for j in range(0, 360, 5)]
            counts = verify_observed_policy(row["node_policy_f32le_hex"], nodes, trees)
            need(digest(canonical(counts)) == row["all_584_leaf_counts_sha256"],
                 "leaf_law", "complete counts hash")
            check_interval(row["interval"], counts, trees)
            key = tuple(counts)
            need(row["same_count_law_cache_hit"] is (key in laws),
                 "interval_binding", "exact cache key observation")
            if key in laws:
                need(laws[key] == row["interval"], "interval_binding", "same law exact endpoint equality")
            laws[key] = row["interval"]
            need(all(row[k] == v for k, v in pattern(nodes, base_nodes).items()),
                 "patterns", "72-node pattern statistics")
            all_gain = expected_gain(best["interval"], row["interval"])
            need(row["all_incumbent_gain"] == all_gain, "selection", "pre-update strict incumbent comparison")
            if all_gain["strictly_accepted"]:
                best = {"candidate_index": i, "interval": row["interval"]}
                transitions.append(i)
            if coordinate >= 110:
                bias_gain = expected_gain(best_bias["interval"], row["interval"])
                need(row["bias_incumbent_gain"] == bias_gain, "selection", "bias strict incumbent comparison")
                if bias_gain["strictly_accepted"]:
                    best_bias = {"candidate_index": i, "interval": row["interval"]}
                    bias_transitions.append(i)
            else:
                need(row["bias_incumbent_gain"] is None, "selection", "not bias subset")
            for k in ("candidate_cpu_f64_bits", "candidate_wall_f64_bits"):
                value = struct.unpack(">d", bytes.fromhex(row[k]))[0]
                need(math.isfinite(value) and value >= 0, "reported_cost", "finite observed duration")
            rows.append(row)
            candidate_summaries.append({"index": i, "law_sha256": row["all_584_leaf_counts_sha256"],
                                        "distinct_patterns": row["distinct_count_patterns"],
                                        "changed_nodes": len(row["changed_node_positions"]),
                                        "selected_as_all_incumbent": all_gain["strictly_accepted"]})
    need(len(rows) == 920 and best["candidate_index"] == 855 and best_bias["candidate_index"] == 919
         and result["candidates_completed"] == result["candidates_in_box"] == 920
         and result["bias_update_candidates_completed"] == 40
         and result["train_unique_count_laws"] == len(laws), "enumeration", "full scan counts/selected indices")
    for label, chosen, policy in (("best_all_policy", best, selected_policy), ("best_bias_update", best_bias, bias_policy)):
        s = selection[label]; row = rows[chosen["candidate_index"]]
        need(s["candidate_index"] == chosen["candidate_index"] and s["interval"] == row["interval"]
             and s["coordinate"] == row["coordinate"] and s["step"] == row["step"] and s["sign"] == row["sign"]
             and s["node_policy_f32le_hex"] == row["node_policy_f32le_hex"]
             and [v for n in s["node_counts"] for v in n] == row["node_counts_flat"],
             "selection", "selected summary exact record")
        counts = leaf_counts(s["node_counts"])
        need(counts == s["all_canonical_leaf_counts"] and digest(policy) == s["policy_f32le_sha256"]
             and s["versus_baseline"] == expected_gain(baseline["interval"], s["interval"])
             and s["versus_baseline"]["strictly_accepted"], "selection", "final direct baseline gate")
        patched = bytearray(baseline_policy); c = row["coordinate"]
        patched[4*c:4*c+4] = bytes.fromhex(row["new_f32le_hex"])
        need(bytes(patched) == policy, "checkpoint", "selected policy direct retained candidate")
    need(selection["all_versus_bias"] == expected_gain(selection["best_bias_update"]["interval"],
                                                      selection["best_all_policy"]["interval"]),
         "selection", "selected all versus bias arithmetic")
    eval_base = evaluation["methods"]["baseline"]
    for label in ("baseline", "best_bias_update", "best_all_policy"):
        e = evaluation["methods"][label]
        counts = verify_observed_policy(e["node_policy_f32le_hex"], e["node_counts"], eval_trees)
        law = check_interval(e["interval"], counts, eval_trees)
        need(counts == e["all_canonical_leaf_counts"] and
             e["selected_training_candidate_index"] == selection[label]["candidate_index"] and
             e["versus_eval_baseline"] == expected_gain(eval_base["interval"], e["interval"]),
             "evaluation_binding", "post-selection method/law/arithmetic")
        if label == "baseline":
            need(law == raw["eval_interval_input.original.json"]
                 and all(parse(raw["eval_interval.original.json"])[k] == v for k,v in e["interval"].items()),
                 "evaluation_binding", "saved original evaluation baseline")
    need(result["complete"] is True and result["exit_code"] == 0 and result["selection_frozen"] is True
         and selection["evaluation_used"] is False and evaluation["used_for_selection"] is False
         and result["strict_positive_B_passed"] is False and result["deployment_accepted"] is False
         and all(result[k] == 0 for k in ("encoder_calls", "head_calls", "decoder_calls", "flow_calls", "rng_calls")),
         "scope", "saved acceptance and execution roles")
    need(result["actor_node_calls"] == (920+5)*72 == 66600 and result["original_reference_calls"] == 6,
         "reported_cost", "reported fixed schedule arithmetic")
    pins = {name: identity(value) for name, value in sorted(raw.items())}
    report = {"schema": "hepta.policy-coordinate.independent-saved-data-audit.v1",
              "complete": True, "checks": sum(COUNTS.values()), "check_categories": dict(COUNTS),
              "archive": identity(zip_raw), "root_reception": identity(root_receipt_raw),
              "original_files": pins, "file_count": 60, "total_original_bytes": sum(map(len, raw.values())),
              "candidates": len(rows), "train_unique_count_laws": len(laws),
              "all_incumbent_transition_indices": transitions, "bias_incumbent_transition_indices": bias_transitions,
              "selected_checkpoint": identity(selected), "selected_policy": identity(selected_policy),
              "baseline_checkpoint": identity(old), "baseline_layout": identity(raw["baseline_layout.original.json"]),
              "original_layout_binds_old_checkpoint_not_new": True,
              "generator_bytes": 3308032, "generator_concat_sha256": digest(selected[:57088]+selected[57548:]),
              "selected_changed_coordinates": [106], "bias_changed_coordinates": [114],
              "selection": selection["best_all_policy"], "bias_selection": selection["best_bias_update"],
              "source_actor_or_model_executed": False, "interval_exp_log_or_core_executed": False,
              "media_or_target_scores_recomputed": False,
              "new_supervisor_status_authenticated_here": False,
              "remote_physical_extra_files_absence_proved": False,
              "snapshot_atomicity_or_lease_proved": False,
              "scope": "Saved bytes, exact F32 probability-to-count arithmetic, exact leaf mass and reported endpoint selection only; not an independent actor or analytic interval recomputation."}
    OUT.mkdir(exist_ok=False)
    for name, value in (("ACTUAL_DATA_AUDIT.json", report), ("CANDIDATE_LAW_INDEX.json", candidate_summaries)):
        (OUT/name).write_text(json.dumps(value, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print(json.dumps({"complete": True, "checks": report["checks"], "files": 60,
                      "bytes": report["total_original_bytes"], "candidates": len(rows), "unique_laws": len(laws),
                      "selected": best["candidate_index"], "bias": best_bias["candidate_index"],
                      "transitions": transitions, "bias_transitions": bias_transitions,
                      "output_root": str(OUT)}))
if __name__ == "__main__":
    main()
