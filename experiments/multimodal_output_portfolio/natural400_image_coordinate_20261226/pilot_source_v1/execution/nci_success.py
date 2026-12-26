"""Independent stdlib metadata/archive gate; no model, exp or interval replay."""
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import zipfile
from outer_support import record, checked_manifest, stream_record
from n4_fraction import decode as exact

COORDINATES = (792, 795, 888, 891)
DELTA = Q(1, 10**12)

def _json(path):
    if record(path)["bytes"] > 16 << 20:
        raise ValueError("Bounded complete retained metadata")
    return json.loads(Path(path).read_bytes())

def word(value):
    if (type(value) is not dict or set(value) != {"bytes", "hex", "sha256"}
            or value["bytes"] != 8 or type(value["hex"]) is not str or len(value["hex"]) != 16):
        raise ValueError("Original F64 word descriptor required")
    raw = bytes.fromhex(value["hex"])
    number = struct.unpack("<d", raw)[0]
    if sha256(raw).hexdigest() != value["sha256"] or not math.isfinite(number):
        raise ValueError("Original F64 bytes/hash/finiteness mismatch")
    return Q.from_float(number)

def all_true(value):
    return type(value) is dict and bool(value) and all(x is True for x in value.values())

def archive_matches(path, manifest, expected):
    if record(path) != expected:
        raise ValueError("Complete original child archive bytes differ")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(manifest["files"]) | {"FILE_MANIFEST.json"}:
            raise ValueError("Complete child archive membership differs")
        for name, wanted in manifest["files"].items():
            with archive.open(name) as stream:
                actual = stream_record(stream)
            if actual != wanted:
                raise ValueError("Archived original bytes differ: " + name)
        with archive.open("FILE_MANIFEST.json") as stream:
            if stream_record(stream) != record(Path(path).parent / "science/FILE_MANIFEST.json"):
                raise ValueError("Archived manifest bytes differ")

def certificate(value, baseline):
    if (type(value) is not dict or value.get("schema") != "natural400.coordinate-real-CE-gate.draft.v1"
            or exact(value["delta"]) != DELTA or exact(value["baseline_exact_word_value"]) != baseline
            or value.get("enclosures_requested") != 26 or value.get("enclosures_returned") != 26
            or value.get("series_steps_returned") != 26 * 32
            or type(value.get("directed_divisions_returned")) is not int
            or not 26 * 68 <= value["directed_divisions_returned"] <= 26 * 70
            or value.get("math_exp_calls") != 0 or value.get("math_log_calls") != 0):
        raise ValueError("Complete independently qualified exact interval invocation required")
    old = exact(value["old_moment_lower"])
    new = exact(value["new_moment_upper"])
    historical = exact(value["historical_moment_lower"])
    improvement = exact(value["e_to_4delta_upper"])
    floor = exact(value["e_to_minus4baseline_lower"])
    if min(old, new, historical, improvement, floor) <= 0:
        raise ValueError("Positive stored directed moment bounds")
    tests = {"true_CE_improves_by_at_least_delta": new * improvement <= old,
             "true_CE_at_least_original_historical_real_CE": new <= historical,
             "true_CE_at_least_fixed_word_baseline": new <= floor}
    if (any(value.get(k) is not v for k, v in tests.items())
            or value.get("certified") is not all(tests.values())
            or value.get("reported_F64_and_owner_gate_still_required") is not True
            or value.get("inconclusive_means_keep_incumbent_not_candidate_worse") is not True):
        raise ValueError("Saved exact three-gate products or conservative semantics differ")
    return value["certified"]

def tables_and_primitives(result):
    steps = result["steps"]; work = result["floating_work"]
    exp, sums, inverse = (work.get(k) for k in ("exp_return_prefix", "fsum_return_prefix", "atanh_return_prefix"))
    if (type(steps) is not list or len(steps) != 2 or type(exp) is not list or len(exp) != 16400
            or type(sums) is not list or len(sums) != 2050 or type(inverse) is not list
            or work.get("active_primitive_request", "missing") is not None
            or work.get("all_primitive_return_captures_acknowledged") is not True):
        raise ValueError("Exactly two complete original score/primitive tables")
    order = [[None, None]] + [[j, code] for j in range(4) for code in range(256)]
    capture_names = work.get("primitive_return_captures")
    if (type(capture_names) is not list or len(capture_names) != 18450 + len(inverse)
            or len(set(capture_names)) != len(capture_names)):
        raise ValueError("Every actual primitive return requires its distinct retained prefix")
    all_calls = []; all_score_captures = []; interior = []
    for round_index, step in enumerate(steps):
        rows = step.get("score_receipts"); selection = step.get("selection", {})
        if (step.get("round") != round_index or step.get("score_returns") != 1025
                or type(rows) is not list or len(rows) != 1025
                or [r.get("entry") for r in rows] != order):
            raise ValueError("All 1025 entries must occur in original fixed order")
        moments = []
        for ordinal, row in enumerate(rows):
            if type(row.get("call_id")) is not int or row["call_id"] <= 0 or not row.get("capture"):
                raise ValueError("Actual score completion locator required")
            all_calls.append(row["call_id"]); all_score_captures.append(row["capture"])
            moment, total = word(row["moment_word"]), word(row["fsum_word"])
            if moment <= 0 or total <= 0 or moment != total / 8:
                raise ValueError("Saved positive eight-row F64 reduction")
            moments.append(moment)
            k = round_index * 1025 + ordinal
            term_rows = exp[8*k:8*k+8]; sum_row = sums[k]
            tag = {"round": round_index, "ordinal": ordinal, "entry": order[ordinal],
                   "owner": step["input_owner"], "tree": step["input_tree"]}
            if (sum_row.get("ordinal") != k or sum_row.get("score") != tag
                    or sum_row.get("inputs") != [r["returned"] for r in term_rows]
                    or Q.from_float(sum_row["returned"]) != total
                    or any(r.get("ordinal") != 8*k+j or r.get("score") != tag
                           or type(r.get("returned")) is not float or not math.isfinite(r["returned"])
                           or r["returned"] <= 0 for j, r in enumerate(term_rows))):
                raise ValueError("Actual exp/fsum prefix differs from retained score table")
        chosen = min(range(1025), key=lambda k: (moments[k], k))
        entry = order[chosen]
        coordinate = None if chosen == 0 else COORDINATES[entry[0]]
        if (selection.get("selected_score_index") != chosen or selection.get("entry") != entry
                or selection.get("coordinate") != coordinate or selection.get("incumbent_score_index") != 0
                or selection.get("all_scores_returned") != 1025
                or selection.get("exp_returns") != 8200 or selection.get("fsum_returns") != 1025
                or selection.get("status") != ("retain_incumbent" if chosen == 0 else "unadopted_pair_proposal")
                or selection.get("ideal_real_minimum_claimed") is not False
                or selection.get("hard_owner_generation_or_acceptance_performed") is not False
                or step.get("candidate_evaluated") is not (chosen != 0)
                or step.get("coordinate") != coordinate or step.get("code") != entry[1]):
            raise ValueError("F64 minimum/tie rule and non-adoption semantics differ")
        if chosen and entry[1] not in (0, 255):
            interior.append(entry[1])
    if (all_calls != sorted(all_calls) or len(set(all_calls)) != 2050
            or len(set(all_score_captures)) != 2050
            or [v.get("code") for v in inverse] != interior):
        raise ValueError("Original call order or atanh return linkage differs")
    arithmetic = {"constant_exp_attempted": 16400, "constant_exp_returned": 16400,
                  "constant_fsum_attempted": 2050, "constant_fsum_returned": 2050}
    if interior:
        arithmetic.update(constant_atanh_attempted=len(interior), constant_atanh_returned=len(interior))
    if work.get("arithmetic") != arithmetic or work.get("arithmetic_prefix") != "constant_":
        raise ValueError("Actual completed floating primitive costs differ")
    return arithmetic

def hard_gate(value, baseline, coordinate, code):
    if (not all_true(value.get("invariants")) or value.get("invariants_passed") is not True
            or value.get("coordinate") != coordinate or value.get("code") != code
            or word(value["historical_B_word"]) != baseline):
        raise ValueError("Complete actual owner/state/output invariants required")
    rows = value.get("per_row")
    if type(rows) is not list or len(rows) != 8:
        raise ValueError("Complete eight actual hard row records")
    matches, hits = [], []
    current, candidate = [], []
    for i, row in enumerate(rows):
        prediction = row["exact_prediction"]
        old_fee = exact(row["original_fees"]["external_total_fee"])
        new_fee = exact(row["candidate_fees"]["external_total_fee"])
        old_gross, new_gross = exact(row["original_gross"]), exact(row["candidate_gross"])
        current.append(old_gross-old_fee); candidate.append(new_gross-new_fee)
        quality = [exact(v) for v in row["candidate_quality"]["per_modality"]]
        if len(quality) != 4:
            raise ValueError("Actual four-modality quality law required")
        match = (quality[1] == exact(prediction["image_q"])
                 and [quality[m] for m in (0, 2, 3)] == [exact(v) for v in prediction["other_q"]]
                 and new_gross == exact(prediction["joint"]) and new_fee == exact(prediction["fee"])
                 and new_gross-new_fee == exact(prediction["net"]))
        hit = type(row.get("actual_code")) is int and row["actual_code"] == code
        if (row.get("row") != i or row.get("bank_index") != 8+i or row.get("coordinate") != coordinate
                or row.get("chosen_code") != code or row.get("integer_hits_selected_code") is not hit
                or row.get("prediction_matches_actual") is not match
                or row.get("unselected_hard_outputs_unchanged") is not True
                or row.get("input_mask_contains_coordinate") is not True
                or row.get("same_target_identity") is not True or row.get("same_observation_identity") is not True
                or row["original_fees"] != row["candidate_fees"]
                or row.get("row_regressed") is not (new_gross < old_gross)):
            raise ValueError("All eight actual fixed-coordinate reports must match")
        matches.append(match); hits.append(hit)
    if ([exact(x) for x in value["current_actual_net"]] != current
            or [exact(x) for x in value["candidate_actual_net"]] != candidate):
        raise ValueError("Actual net reward/fee lineage differs")
    old_ce, new_ce = word(value["current_CE_word"]), word(value["candidate_CE_word"])
    tests = {"all_eight_integer_hits": all(hits),
             "all_eight_exact_prediction_matches": all(matches),
             "returned_F64_CE_strictly_improves": new_ce-old_ce > DELTA,
             "returned_F64_CE_above_original_B": new_ce >= baseline}
    if (value.get("hard_acceptance_tests") != tests or value.get("hard_passed") is not all(tests.values())
            or exact(value["F64_CE_gain"]) != new_ce-old_ce):
        raise ValueError("Independent saved-F64 hard acceptance differs")
    return value["hard_passed"], current, candidate

def decisions(result):
    initial = result["initial_comparison"]
    if initial.get("passed") is not True or not all_true(initial.get("checks")):
        raise ValueError("Actual selected-current initial comparison did not pass")
    baseline = word(result["historical_B_word"])
    if word(initial["historical_B_word"]) != baseline:
        raise ValueError("Original B_word was replaced")
    historical = [exact(v) for v in result["historical_real_net_rewards"]]
    if len(historical) != 8 or [exact(v) for v in initial["original_historical_net_rewards"]] != historical:
        raise ValueError("Separate original-C eight-row real law required")
    current = [exact(v) for v in initial["current_net_rewards"]]
    current_owner = result["starting_owner_identity"]
    current_word = word(initial["current_CE_word"])
    feasible = certificate(result["initial_real_certificate"], baseline)
    accepted_count = 0
    for step in result["steps"]:
        if (step.get("starting_owner") != current_owner or step.get("input_owner") != current_owner
                or step.get("prior_current_real_feasible") is not feasible):
            raise ValueError("The next proposal must use the actual retained current owner")
        accepted = False
        if step["candidate_evaluated"]:
            hard, old, new = hard_gate(step["hard_report"], baseline, step["coordinate"], step["code"])
            if old != current or word(step["hard_report"]["current_CE_word"]) != current_word:
                raise ValueError("Candidate was not compared with the actual current hard law")
            certified = certificate(step["real_certificate"], baseline)
            accepted = hard and certified
            if accepted:
                current = new; current_owner = step["candidate_owner"]
                current_word = word(step["hard_report"]["candidate_CE_word"])
                feasible = True; accepted_count += 1
        elif (step.get("hard_report") is not None or step.get("real_certificate") is not None
                or step.get("candidate_owner") is not None):
            raise ValueError("Retained incumbent entry cannot contain a free candidate evaluation")
        if (step.get("accepted") is not accepted or step.get("selected_owner") != current_owner
                or step.get("current_real_feasible") is not feasible
                or step.get("ordinary_rejection_retains_previous") is not (not accepted)
                or word(step["current_CE_word"]) != current_word):
            raise ValueError("Sequential strict gate/current fallback differs")
    if (result.get("selected_owner_identity") != current_owner
            or result.get("accepted_rounds") != accepted_count
            or result.get("accepted_any") is not (accepted_count > 0)
            or result.get("final_current_real_feasible") is not feasible
            or [exact(v) for v in result["final_actual_net_rewards"]] != current):
        raise ValueError("Final selected owner/current real-feasibility state differs")
    return current_owner, accepted_count

def verify(root, plan, commit, bank_root):
    root = Path(root); science = root / "science"; policy = plan["resources"]
    mf = record(science / "FILE_MANIFEST.json")
    members = checked_manifest(science, "FILE_MANIFEST.json", mf["sha256"])
    manifest = _json(science / "FILE_MANIFEST.json")
    result = _json(science / "RESULT.json"); process = _json(science / "PROCESS.json")
    admission = _json(science / "ADMISSION.json"); receipt = _json(root / "science.RECEIPT.json")
    before = _json(science / "ENVIRONMENT_BEFORE.json"); after = _json(science / "ENVIRONMENT_AFTER.json")
    if ({str(p.relative_to(science)) for p in science.rglob("*") if p.is_file()}
            != set(members) | {"FILE_MANIFEST.json"} or manifest.get("inventory_errors") != []):
        raise ValueError("Complete actual science membership")
    if any((science/name).exists() for name in ("FAILURE.json", "records/STORAGE_FAILURE.json")):
        raise ValueError("A failed prefix cannot authorize an owner")
    if (result.get("passed") is not True or result.get("source_manifest") != plan["source_manifest"]
            or result.get("published_commit") != commit or result.get("schema") != plan["result_schema"]):
        raise ValueError("Complete fixed result/source identity")
    if (process.get("status") != "PASSED" or process.get("science_returned_passed") is not True
            or process.get("error", "missing") is not None or process.get("finalization_errors") != []
            or receipt.get("passed") is not True or receipt.get("process") != process
            or receipt.get("finalization_errors") != []
            or receipt.get("archive", {}).get("preservation_passed") is not True
            or receipt["archive"].get("within_fixed_cap") is not True
            or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True):
        raise ValueError("Actual child finalization and full original archive must pass")
    archive_matches(root/"science.original.zip", manifest, receipt["archive"]["archive_record"])
    if (record(root/"science.original.zip")["bytes"] > policy["archive_cap"]
            or admission.get("role") != "four_image_coordinates_train8_two_rounds"
            or admission.get("source_manifest") != plan["source_manifest"]
            or admission.get("published_commit") != commit or admission.get("bank_root") != bank_root
            or admission.get("bank_manifest_sha256") != plan["bank_manifest_sha256"]
            or admission.get("C_binding") != plan["binding_file"]
            or admission.get("C_binding_canonical_sha256") != plan["binding_canonical_sha256"]
            or admission.get("selected_binding") != plan["selected_binding_file"]
            or admission.get("selected_binding_canonical_sha256") != plan["selected_binding_canonical_sha256"]
            or admission.get("pure18_binding") != plan["pure18_binding_file"]
            or admission.get("limits", {}).get("actual_limits") != policy["child_limits"]
            or admission["limits"].get("requested_limits") != policy["child_limits"]
            or len(admission["limits"].get("affinity_after", [])) != 1):
        raise ValueError("Actual fixed source, three inputs and process limits differ")
    if (before.get("runtime_job_id") != admission.get("runtime_job_id")
            or after.get("runtime_job_id") != before.get("runtime_job_id")
            or after.get("all_before_files_unchanged") is not True
            or len(before.get("process", {}).get("affinity", [])) != 1
            or before["process"]["affinity"] != after.get("process", {}).get("affinity")
            or before["process"].get("nice") != 15 or after["process"].get("nice") != 15
            or result.get("environment_lock") != plan["environment_lock"]):
        raise ValueError("Actual environment/process continuity")
    if result.get("setup_actual") != plan["expected_setup"] or process.get("setup_actual") != plan["expected_setup"]:
        raise ValueError("Unique prior admission, two restorations and one pilot required")
    prior = result["prior_pure18_gate"]
    if (prior.get("passed") is not True or prior.get("source_commit") != plan["pure18_source_commit"]
            or prior.get("result") != plan["pure18_result"] or prior.get("new_qualification_calls") != 0):
        raise ValueError("Previously completed pure18 gate required; no replay")
    p = result["original_C_provenance"]
    if (p.get("split") != "train" or p.get("source_manifest") != plan["C_source_manifest"]
            or p.get("gate", {}).get("binding_sha256") != plan["binding_canonical_sha256"]
            or p["gate"].get("all_47_original_cases_passed") is not True
            or p.get("targets_recovered") is not False
            or any(p.get(k) != 0 for k in ("new_models", "new_codec_calls", "new_initializers"))):
        raise ValueError("Original C recovery evidence differs")
    selected_input = result["original_selected_provenance"]
    if (selected_input.get("binding_sha256") != plan["selected_binding_canonical_sha256"]
            or selected_input.get("selected_owner") != plan["starting_selected_owner"]
            or result.get("starting_owner_identity") != plan["starting_selected_owner"]
            or result.get("original_C_owner_identity") != plan["original_C_owner"]):
        raise ValueError("Current selected and historical C identities must stay separate")
    arithmetic = tables_and_primitives(result)
    selected, accepted = decisions(result)
    trials = sum(step["candidate_evaluated"] for step in result["steps"])
    expected = plan["expected_counts"][str(trials)]
    counts = result["actual_counts"]
    if (counts.get("calls") != expected or counts.get("logging_errors") != []
            or counts.get("open_call_ids") != [] or counts.get("arithmetic") != arithmetic
            or counts.get("retained_by_role") != {k: v["returned"] for k, v in expected.items()}
            or counts.get("measured_after_complete_retention") != plan["expected_measured"][str(trials)]
            or process.get("actual_counts") != counts or result.get("counts", {}).get("passed") is not True
            or not all_true(result["counts"].get("checks"))):
        raise ValueError("Complete actual paid/returned/retained counts differ")
    if (result.get("parameter_words") != 825327 or result.get("allowed_edit_words_per_round") != 17
            or result.get("predeclared_coordinates") != list(COORDINATES) or result.get("fixed_rounds") != 2
            or any(type(result.get(k)) is not int or result[k] != 0 for k in plan["zero_result_fields"])
            or result.get("new_dynamic_or_generalization_claim") is not False
            or result.get("exact_real_discrete_argmin_claimed") is not False
            or result.get("outer_success_required_before_selected_owner_use") is not True
            or result.get("fatal_fallback_is_pre_run_owner_only") is not True
            or result.get("initial_overlap_does_not_stop_fixed_rounds") is not True):
        raise ValueError("Fixed edit/data/failure/adoption scope differs")
    readbacks = result.get("complete_major_readbacks")
    if (type(readbacks) is not list or not readbacks
            or len({r["capture"] for r in readbacks}) != len(readbacks)
            or result.get("selected_owner_capture") not in {r["capture"] for r in readbacks}):
        raise ValueError("Complete selected owner and major original returns were not read back")
    return {"result": result, "process": process, "admission": admission, "receipt": receipt,
            "science_file_manifest": mf, "selected_owner_identity": selected,
            "accepted": accepted > 0, "accepted_rounds": accepted,
            "archive_sha_and_eof_crc_rechecked": True,
            "scope": "Original metadata/products/actual counters and archives; no model/exp/enclosure replay"}
