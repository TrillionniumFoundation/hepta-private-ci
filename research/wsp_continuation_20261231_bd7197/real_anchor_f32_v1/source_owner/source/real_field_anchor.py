"""Two saved fields, all original guards; no model/RNG or label selection.
Mixed existing TRAIN JSON labels are lexically decoded and never used to choose.
"""
from fractions import Fraction as Q
import hashlib
import io
import struct
import zipfile
import bounded_io as B
from quantized_anchor_path import bounded_anchor_path

ARCHIVE = {"bytes": 748086, "sha256": "6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"}
PROJECTIONS = {
    "hcsn": {"bytes": 345757, "sha256": "977272215e4e6e36668d7eab4ad9bf88b50d1b2002cb9ff6d0651436a308c03a"},
    "ewma": {"bytes": 345482, "sha256": "a1502a9cc892188be0bcdd559fb65c648244922cd91d87c301a520cf75be798d"},
}
HALFSPACES = {
    "hcsn": {"bytes": 631770, "sha256": "f338e1416a6f70008c77b89c0d2cf97ea71aa04a2e05e97472bcf2808c4bd197"},
    "ewma": {"bytes": 631306, "sha256": "046e016f2a1459932cc3199248584d2183dca82a8e11c2b3c8b17a422c99ea9c"},
}


def original_inputs(raw):
    B.require(B.digest(raw) == ARCHIVE, "EXACT_ORIGINAL_ARCHIVE")
    members = B.zip_members(raw, 30, 8 * B.MIB)
    B.require(len(members) == 30, "EXACT_ORIGINAL_MEMBER_COUNT")
    manifest = B.json_load(members["COMPLETE_MANIFEST.private.json"])
    # The whole ZIP identity is authoritative; its existing manifest is retained.
    B.count("original_archive_members_crc_read", len(members))
    original = B.json_load(members["inputs/ORIGINAL_CONSTRAINTS.json"])
    fit = B.json_load(members["inputs/POSTERIOR_FIT_RESULT.json"])
    descriptors = B.json_load(members["inputs/INPUT_DESCRIPTORS.json"])
    train, expanded_bytes = B.training_json_lines(members["inputs/TRAIN_EPISODES.jsonl.gz"])
    qraw = B.npy_payload(members["inputs/POSTERIOR_JOINT.npy"], (384, 24), "<f8")
    B.require(hashlib.sha256(qraw).hexdigest() == descriptors["fixed_payload_sha256"]["q"], "Q_PAYLOAD_IDENTITY")
    _, qflat = B.finite_words(qraw, 64, "new_q_feature_decodes_for_12D_guards")
    B.require(all(Q() < x <= B.FEATURE_LIMIT for x in qflat), "POSITIVE_POSTERIOR_FEATURES")
    qrows = tuple(qflat[i * 24:(i + 1) * 24] for i in range(384))
    return members, original, fit, descriptors, train, qrows, expanded_bytes, B.digest(B.wire(manifest))


def reconstruct(rep, members, original, fit, descriptors, train, qrows):
    old, fitted = original["probes"][rep], fit["probes"][rep]
    ids, rids, signs, roles, required = (old[k] for k in (
        "constraint_row_indices", "constraint_row_ids", "constraint_signs", "constraint_roles", "required_margins"))
    B.require(all(type(x) is list and len(x) == 354 for x in (ids, rids, signs, roles, required)), "EXACT_354_GUARDS")
    B.require(all(type(i) is int and 0 <= i < 384 for i in ids) and len(set(ids)) == 354
              and all(type(i) is int for i in rids) and len(set(rids)) == 354, "UNIQUE_ORIGINAL_GUARD_ROWS")
    B.require(all(type(s) is int and s in (-1, 1) for s in signs)
              and [train[i]["row_id"] for i in ids] == rids, "GUARD_SIGNS_AND_ROW_IDENTITIES")
    for k, f in (("constraint_row_indices", "old_constraint_row_indices"), ("constraint_row_ids", "old_constraint_row_ids"),
                 ("constraint_signs", "constraint_signs"), ("constraint_roles", "constraint_roles"), ("required_margins", "required_margins")):
        B.require(old[k] == fitted[f], "ORIGINAL_FIT_GUARD_IDENTITY")
    B.require(len(old["rms"]) == 24 and len(fitted["rms"]) == 48
              and fitted["rms"][:24] == old["rms"], "ORIGINAL_48_RMS_VALUES")
    _, rms = B.finite_words(struct.pack("<48d", *map(float, fitted["rms"])), 64, "new_RMS_decodes")
    B.require(all(x > 0 for x in rms), "POSITIVE_RMS")
    fields = B.zip_members(members["inputs/" + rep.upper() + "_FIELDS.npz"], 64, 4 * B.MIB, flat=True)
    name = rep + "_joint_candidate.npy"
    current = B.npy_payload(fields[name], (2, 48), "<f4")
    parent = B.npy_payload(fields[rep + "_prior.npy"], (2, 48), "<f4")
    pins = descriptors["fixed_payload_sha256"]
    B.require(hashlib.sha256(current).hexdigest() == pins[rep + "_current"]
              and hashlib.sha256(parent).hexdigest() == pins[rep + "_parent"], "FULL_FIELD_IDENTITIES")
    words, values = B.finite_words(current, 32, "new_current_field_decodes")
    _, pvalues = B.finite_words(parent, 32, "new_parent_field_decodes")
    B.require(all(values[j] == -values[j + 48] and pvalues[j] == -pvalues[j + 48] for j in range(48)), "CENTERED_ORIGINAL_FIELDS")
    a = tuple(values[72 + 2 * k] - values[24 + 2 * k] for k in range(12))
    B.require(all(x >= 0 and values[24 + 2 * k] == -x / 2 and values[25 + 2 * k] == x / 2
                  and values[72 + 2 * k] == x / 2 and values[73 + 2 * k] == -x / 2 for k, x in enumerate(a)), "FOUR_WORD_EFFECTIVE_PARAMETERS")
    B.require(all(pvalues[24 + j] == pvalues[72 + j] == 0 for j in range(24)), "FIXED_ORIGINAL_ZERO_POSTERIOR_PARENT")
    half_words = tuple(words[72 + 2 * k] for k in range(12))
    B.require(all(0 <= x <= 0x7f7fffff for x in half_words), "NONNEGATIVE_FINITE_HALF_WORDS")
    mean = sum(a, Q()) / 12
    u = tuple(x - mean for x in a)
    old_cost = sum((rms[j] * (abs(values[j] - pvalues[j]) + abs(values[j + 48] - pvalues[j + 48])) for j in range(24)), Q())
    costs = tuple(rms[24 + 2 * k] + rms[25 + 2 * k] for k in range(12))
    saved_raw = members["actual/" + rep.upper() + "_FULL_HALFSPACES.private.json"]
    B.require(B.digest(saved_raw) == HALFSPACES[rep], "QUALIFIED_HALFSPACE_BYTES")
    saved = B.json_load(saved_raw)
    B.require(tuple(B.saved_fraction(x) for x in saved["exact_a"]) == a
              and B.saved_fraction(saved["exact_mean"]) == mean
              and tuple(B.saved_fraction(x) for x in saved["exact_u"]) == u
              and B.saved_fraction(saved["fixed_old_cost"]) == old_cost
              and tuple(B.saved_fraction(x) for x in saved["posterior_cost"]) == costs, "QUALIFIED_BASIS_AND_MOTHER_BUDGET")
    diff = tuple(values[j + 48] - values[j] for j in range(48))
    guards, row_inputs = [], []
    for index, rid, sign, role, margin in zip(ids, rids, signs, roles, required):
        B.check_time()
        feature_values = train[index]["features"][rep]
        B.require(type(feature_values) is list and len(feature_values) == 24
                  and all(type(x) in (int, float) for x in feature_values), "ORIGINAL_FEATURE_ROW")
        _, feature = B.finite_words(struct.pack("<24d", *map(float, feature_values)), 64, "new_protected_feature_decodes")
        B.require(all(abs(x) <= B.FEATURE_LIMIT for x in feature), "ORIGINAL_FEATURE_LIMIT")
        h = feature + qrows[index]
        mu = B.exact_json_f64(margin)
        B.require(mu >= 0, "NONNEGATIVE_MARGIN")
        b = sum((h[j] * diff[j] for j in range(24)), Q())
        old_scale = sum((abs(h[j]) * (abs(values[j]) + abs(values[j + 48])) for j in range(24)), Q())
        coefficients = tuple(sign * (h[24 + 2 * k] - h[25 + 2 * k])
                             - B.GAMMA * (h[24 + 2 * k] + h[25 + 2 * k]) for k in range(12))
        constant = sign * b - B.GAMMA * old_scale - B.TINY - mu
        guards.append({"name": "protected_" + str(rid), "constant": constant, "coefficients": coefficients})
        row_inputs.append({"row_id": rid, "role": role, "sign": sign, "required": mu, "h": h})
        B.count("new_twelve_dimensional_protected_rows")
        B.count("new_guard_coefficients", 12)
    return {"rep": rep, "current": current, "parent": parent, "words": words, "values": values,
            "parent_values": pvalues, "rms": rms, "half_words": half_words, "a": a, "mean": mean, "u": u,
            "old_cost": old_cost, "costs": costs, "guards": tuple(guards), "rows": tuple(row_inputs),
            "npz_members": fields, "npy_name": name}


def materialize_and_check(state, result, persist):
    words = list(state["words"])
    selected = result["selected_half_words"]
    B.require(type(selected) is tuple and len(selected) == 12
              and all(type(w) is int and 0 <= w <= 0x7f7fffff for w in selected),
              "EXACT_SELECTED_FINITE_HALF_WORDS")
    for k, word in enumerate(selected):
        # Preserve exact old signs of zero whenever this component is unchanged.
        if word != state["half_words"][k]:
            words[24 + 2 * k], words[25 + 2 * k] = word | 0x80000000, word
            words[72 + 2 * k], words[73 + 2 * k] = word, word | 0x80000000
    payload = struct.pack("<96I", *words)
    B.require(payload[:96] == state["current"][:96] and payload[192:288] == state["current"][192:288], "ORIGINAL_OLD24_WORDS_FIXED")
    if selected == state["half_words"]:
        B.require(payload == state["current"], "NO_EDIT_IS_BYTE_EXACT_ORIGINAL")
    _, values = B.finite_words(payload, 32, "selected_full_field_word_decodes")
    B.require(all(values[j] == -values[j + 48] for j in range(48))
              and all((values[24 + 2*k], values[25 + 2*k], values[72 + 2*k], values[73 + 2*k])
                      == (-values[72 + 2*k], values[72 + 2*k], values[72 + 2*k], -values[72 + 2*k])
                      and values[72 + 2*k] >= 0 for k in range(12)),
              "MATERIALIZED_CENTERED_NONNEGATIVE_FOUR_WORD_TEMPLATE")
    diff = tuple(values[j + 48] - values[j] for j in range(48))
    rows = []
    for row, guard in zip(state["rows"], state["guards"]):
        B.check_time()
        h = row["h"]
        exact_margin = sum((h[j] * diff[j] for j in range(48)), Q())
        scale = sum((abs(h[j]) * (abs(values[j]) + abs(values[j + 48])) for j in range(48)), Q())
        slack = row["sign"] * exact_margin - B.GAMMA * scale - B.TINY - row["required"]
        a = tuple(diff[24 + 2 * k] for k in range(12))
        grouped = guard["constant"] + sum((x * y for x, y in zip(guard["coefficients"], a)), Q())
        B.require(slack == grouped and slack >= 0, "MATERIALIZED_FULL48_GUARD_EQUALS_12D_AND_PASSES")
        rows.append({"row_id": row["row_id"], "role": row["role"], "sign": row["sign"], "required": row["required"],
                     "exact_margin": exact_margin, "absolute_scale": scale, "roundoff_guard_slack": slack})
        B.count("selected_independent_full48_rows")
        B.count("selected_independent_full48_margin_products", 48)
        B.count("selected_independent_full48_scale_products", 48)
    physical_cost = sum((state["rms"][j] * (abs(values[j] - state["parent_values"][j])
                        + abs(values[j + 48] - state["parent_values"][j + 48])) for j in range(48)), Q())
    selected_check = result["records"][-1]
    B.require(physical_cost == selected_check["weighted_cost"] <= 4, "MATERIALIZED_PHYSICAL_MOTHER_BUDGET")
    rep = state["rep"].upper()
    raw_npy = state["npz_members"][state["npy_name"]]
    candidate_npy = raw_npy[:-384] + payload
    B.require(B.npy_payload(candidate_npy, (2, 48), "<f4") == payload, "MATERIALIZED_NPY_PAYLOAD")
    persist(rep + "_SELECTED.f32le", payload)
    persist(rep + "_SELECTED.npy", candidate_npy)
    npz = io.BytesIO()
    with zipfile.ZipFile(npz, "w", compression=zipfile.ZIP_STORED) as z:
        for name, raw in sorted(state["npz_members"].items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100600 << 16
            z.writestr(info, candidate_npy if name == state["npy_name"] else raw)
    npz_raw = npz.getvalue()
    reread = B.zip_members(npz_raw, 64, 4 * B.MIB, flat=True)
    B.require(set(reread) == set(state["npz_members"])
              and all(raw == (candidate_npy if name == state["npy_name"] else state["npz_members"][name])
                      for name, raw in reread.items()), "SAVED_NPZ_ALL_MEMBER_BYTES")
    persist(rep + "_SELECTED_FIELDS.npz", npz_raw)
    persist(rep + "_SELECTED_FULL48_GUARDS.private.json", B.wire({"representation": state["rep"], "rows": rows,
            "physical_mother_cost": physical_cost, "actual_F64_consumer_checked": False}))
    B.count("new_saved_full_field_payloads")
    return {"payload": B.digest(payload), "npy": B.digest(candidate_npy), "npz": B.digest(npz.getvalue()),
            "changed_full_field_words": sum(x != y for x, y in zip(words, state["words"])),
            "all_original_48_old_words_unchanged": True, "all_354_full48_guards_pass": True,
            "minimum_full48_guard_slack": min(r["roundoff_guard_slack"] for r in rows),
            "physical_mother_cost": physical_cost, "mother_budget": 4,
            "in_place_model_or_checkpoint_modification": False}


def run(raw_archive, projections, persist):
    B.require(type(projections) is dict and set(projections) == {"hcsn", "ewma"}, "EXACT_TWO_PROJECTION_INPUTS")
    inputs = original_inputs(raw_archive)
    members, original, fit, descriptors, train, qrows, expanded_bytes, manifest_reserialized = inputs
    results = {}
    for rep in ("hcsn", "ewma"):
        B.check_time()
        B.require(B.digest(projections[rep]) == PROJECTIONS[rep], "EXACT_SAVED_PROJECTION")
        projected = B.json_load(projections[rep])
        B.require(projected["representation"] == rep and projected["actual_F32_rounding_calls"] == 0
                  and projected["actual_model_calls"] == 0 and projected["actual_weight_materializations"] == 0,
                  "SAVED_CONTINUOUS_ONLY_PROJECTION")
        alpha = B.saved_fraction(projected["answer"]["alpha"])
        gamma = B.saved_fraction(projected["answer"]["gamma"])
        B.require(Q() <= alpha <= 1 and gamma >= 0, "SAVED_FINITE_TWO_PARAMETER_POINT")
        state = reconstruct(rep, members, original, fit, descriptors, train, qrows)
        targets = tuple((gamma + alpha * x) / 2 for x in state["u"])
        persist(rep.upper() + "_INPUT_12D.private.json", B.wire({"representation": rep, "original_half_words": state["half_words"],
            "target_half_values": targets, "alpha": alpha, "gamma": gamma, "original_a": state["a"],
            "guards": state["guards"], "old_cost": state["old_cost"], "costs": state["costs"], "max_trials": 64}))
        B.count("actual_anchor_path_calls_attempted")
        persist(rep.upper() + "_PATH_INTENT.private.json", B.wire({
            "representation": rep, "boundary_attempt": B.COUNTS["actual_anchor_path_calls_attempted"],
            "max_trials_including_original_fallback": 64,
            "raw_return_required": True, "automatic_retry": False,
            "counts_before_call": dict(B.COUNTS)}))
        path = bounded_anchor_path(state["half_words"], targets, state["guards"], state["old_cost"], state["costs"], 64)
        B.count("actual_anchor_path_calls_returned")
        persist(rep.upper() + "_PATH_RETURN.private.json", B.wire({
            "representation": rep, "status": path["status"],
            "records_in_returned_object": len(path["records"]),
            "counts_after_return": dict(B.COUNTS),
            "full_return_object_next_file": rep.upper() + "_ANCHOR_PATH.private.json"}))
        persist(rep.upper() + "_ANCHOR_PATH.private.json", B.wire(path))
        material = materialize_and_check(state, path, persist)
        results[rep] = {"status": path["status"], "selected_tau": path["selected_tau"], "path_trials": len(path["records"]),
                        "nearest_even_calls": path["nearest_even_calls"], "binary_search_comparisons": path["binary_search_comparisons"],
                        "decoded_checks": path["decoded_checks"], "anchor_plateau": path["anchor_plateau"], "materialized": material}
        persist(rep.upper() + "_SUMMARY.private.json", B.wire(results[rep]))
    return {"schema": "hepta.real-two-field-quantized-anchor.actual.v1", "representations": results,
            "counts": dict(B.COUNTS), "original_archive": ARCHIVE, "projection_inputs": PROJECTIONS,
            "train_json_expanded_bytes": expanded_bytes, "original_manifest_reserialized_digest_not_raw_identity": manifest_reserialized,
            "selection_scope": "First feasible fixed dyadic toward saved continuous attenuation point; not a global F32 or NDU optimum",
            "original_42_fixture_or_two_parameter_projection_calls": 0, "new_label_selection_calls": 0,
            "new_models_or_backprop_or_RNG_calls": 0,
            "existing_mixed_TRAIN_label_fields_lexically_decoded_not_used": 384,
            "actual_F64_consumer_checked": False,
            "quality_improvement_claimed": False, "fresh_holdout_claimed": False,
            "production_adoptions": 0, "live_trades": 0}
