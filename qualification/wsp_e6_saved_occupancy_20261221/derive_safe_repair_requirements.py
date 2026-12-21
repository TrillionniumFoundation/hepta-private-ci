"""Post hoc constraints from saved exact attribution; no policy/model execution."""
import argparse, csv, gzip, hashlib, json, time
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ARCHIVE_SHA = "18bf8e07972d60f225094c40d30e3954806b1e9a370519cf9e0cad5fcb218f69"
RESULT_SHA = "960198caefb0da072ce4281bd8dd83cd097b387b7969176c44061a9f65222245"
LAWS = ("independent", "learned")


def f32_positive(word):
    if not 0 <= word <= 0x7f7fffff:
        raise ValueError("positive finite F32 word")
    exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
    if exponent:
        mantissa |= 1 << 23
        shift = exponent - 150
    else:
        shift = -149
    return F(mantissa << shift) if shift >= 0 else F(mantissa, 1 << -shift)


def smallest_f32_correction(margin, strict, count):
    """Magnitude of a hypothetical post-score correction, never a weight edit."""
    if margin < 0:
        raise ValueError("saved winner margin must be nonnegative")
    def good(word):
        value = f32_positive(word)
        return value > margin if strict else value >= margin
    if not good(0x7f7fffff):
        raise ValueError("finite F32 score correction unavailable")
    low, high = 0, 0x7f7fffff
    while low < high:
        count["F32_threshold_bisection_steps"] += 1
        mid = (low + high) // 2
        if good(mid):
            high = mid
        else:
            low = mid + 1
    assert good(low) and (low == 0 or not good(low - 1))
    return dict(word_hex="%08x" % low, value_exact=str(f32_positive(low)),
                immediately_smaller_word_rejected=True, post_score_surrogate_only=True,
                actual_F32_parameter_realizability_proved=False)


def run(evidence, archive, output):
    wall0, cpu0 = time.monotonic(), time.process_time()
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise ValueError("whole collected evidence pin")
    rb = (evidence / "RESULT.json").read_bytes()
    if hashlib.sha256(rb).hexdigest() != RESULT_SHA:
        raise ValueError("saved attribution result pin")
    result = json.loads(rb)
    assert result["scientific_completed"] and result["exact_Bellman_local_flow_and_root_identities_passed"]
    pins = {r["path"]: r for r in result["completed_artifacts"]}
    read = {}
    def load(name):
        pin = pins[name]; raw = (evidence / name).read_bytes()
        assert len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"]
        read[name] = pin
        return json.loads(gzip.decompress(raw) if name.endswith(".gz") else raw)
    summaries = load("ALL_CASE_LAW_SUMMARIES.json")
    assert len(summaries) == 354
    states, pairs, bad = {}, {}, {law: set() for law in LAWS}
    count = Counter()
    for s in summaries:
        prefix = "cases/%03d_%s" % (s["ordinal"], s["case_id"])
        if s["case_id"] not in pairs:
            pairs[s["case_id"]] = {r["state"]: r for r in load(prefix + "/SAVED_SCORE_PAIRS.json")}
        obj = load(prefix + "/" + s["law"] + "_ALL_STATE_ATTRIBUTION.json.gz")
        assert obj["summary"] == s and len(obj["rows"]) == s["states"]
        for r in obj["rows"]:
            key = s["case_id"], r["state"]
            states.setdefault(key, {})[s["law"]] = r
            count["saved_attribution_rows_read"] += 1
            if F(r["advantage_exact"]) < 0:
                bad[s["law"]].add(key)
    assert len(states) == 76984 and all(set(x) == set(LAWS) for x in states.values())
    union, intersection = set.union(*bad.values()), set.intersection(*bad.values())
    rows, action_pairs = [], Counter()
    for cid, state in sorted(union):
        pair = pairs[cid][state]
        old, new = pair["old_action"], pair["new_action"]
        assert old != new and all(states[cid, state][law]["old_action"] == old and states[cid, state][law]["new_action"] == new for law in LAWS)
        margin = F(pair["e6_new_minus_old_score_exact"])
        strict = old > new  # Original argmax chooses the lowest action on a tie.
        threshold = smallest_f32_correction(margin, strict, count)
        row = dict(case_id=cid, state=state, old_action=old, current_e6_action=new,
            negative_laws=[law for law in LAWS if (cid, state) in bad[law]],
            required_difference="delta_score_R3_action - delta_score_current_e6_action",
            comparison=">" if strict else ">=", rhs_exact=str(margin),
            hypothetical_F32_score_threshold=threshold,
            original_saved_score_pair=pair, saved_law_rows=states[cid, state],
            excludes_one_known_bad_action_only=True, all_other_legal_actions_checked=False,
            weight_candidate_created=False)
        rows.append(row); action_pairs[str(old) + "->" + str(new)] += 1
        count["score_cut_requirements"] += 1
        count["strict_score_cuts" if strict else "nonstrict_score_cuts"] += 1
    assert len(rows) == len(union) and all(cid.startswith("exposed128_") for cid, _ in union)
    output.mkdir(mode=0o700)
    def save(name, obj):
        raw = (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()
        with (output / name).open("xb") as f:
            f.write(gzip.compress(raw, mtime=0) if name.endswith(".gz") else raw)
    save("FULL_PRIVATE_REPAIR_REQUIREMENTS.json.gz", rows)
    fieldnames = ["case_id", "state", "old_action", "current_e6_action", "negative_laws", "comparison", "rhs_exact", "F32_score_threshold_word", "F32_score_threshold_exact"]
    with (output / "FULL_PRIVATE_REPAIR_REQUIREMENTS.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames); writer.writeheader()
        for row in rows:
            small = {k: row[k] for k in fieldnames if k in row}
            small.update(negative_laws="|".join(row["negative_laws"]), F32_score_threshold_word=row["hypothetical_F32_score_threshold"]["word_hex"], F32_score_threshold_exact=row["hypothetical_F32_score_threshold"]["value_exact"])
            writer.writerow(small)
    public = dict(schema="wsp.e6.saved-safe-repair-requirements.v1", source_archive_sha256=ARCHIVE_SHA,
        source_result_sha256=RESULT_SHA, scope="post hoc already exposed fixed177 data; no new quality test",
        negative_switches_per_law={law: len(v) for law, v in bad.items()},
        negative_switch_union=len(union), negative_switch_intersection=len(intersection),
        negative_switches_by_action_pair=dict(sorted(action_pairs.items())),
        current_e6_changed_actions=979, abstract_binary_family_minimum_reversions=len(union),
        abstract_binary_family_retained_changes=979-len(union),
        abstract_repair_definition_count=1, constructed_policy_vectors=0,
        minimum_weight_edit_or_parameter_feasibility_claimed=False,
        new_Actor_calls=0, new_argmax_calls=0, new_value_DP_calls=0, new_training_steps=0,
        new_weight_candidates=0, Fresh6_read=False, root_reachable_set_reused_after_edit=False,
        score_threshold_is_not_F32_parameter_certificate=True,
        compute_counts=dict(count), cpu_seconds=time.process_time()-cpu0, wall_seconds=time.monotonic()-wall0,
        read_pins=list(read.values()))
    # Detailed paths and the two-law symmetric difference stay in private evidence.
    save("DERIVATION_RECEIPT_PRIVATE.json", public)
    public.pop("read_pins")
    save("REPAIR_REQUIREMENTS_PUBLIC.json", public)
    return public


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.evidence_root, args.archive, args.output), sort_keys=True))
