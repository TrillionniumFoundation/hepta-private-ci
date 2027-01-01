"""Independent saved-input arithmetic; never import the original Stage A helper.

The caller binds source, input and a durable intent before audit. All arrays are
decoded from existing bytes by stdlib. No model/readout/filter is reconstructed.
"""
import hashlib
import struct
from fractions import Fraction as Q
import bounded_io as B

REPRESENTATIONS = ("hcsn", "ewma")
DATA_NAMES = ("TRAIN_EPISODES.jsonl.gz", "TRAIN_FIELDS.npz", "ORIGINAL_CONSTRAINTS.json",
              "ORIGINAL_FIELDS.npz", "POSTERIOR_FIT_RESULT.json", "POSTERIOR_FIELDS.npz",
              "POSTERIOR_JOINT.npy", "HCSN_FIELDS.npz", "EWMA_FIELDS.npz")
WRONG_SIGN_IDS = (24220104, 24220105)

def row_meaning(name, row_map):
    if name in row_map:
        row = row_map[name]
        return {"kind": "ORIGINAL_PROTECTED_TRAIN_ROW", "original_index": row["original_index"],
                "original_row_id": row["original_row_id"], "original_role": row["original_role"],
                "is_original_wrong_sign_protection": row["original_row_id"] in WRONG_SIGN_IDS}
    if name == "original_parent_budget":
        return {"kind": "ORIGINAL_PARENT_WEIGHTED_L1_BUDGET", "anchor_reset": False}
    if name.startswith("a_nonnegative_"):
        return {"kind": "COEFFICIENT_NONNEGATIVITY", "coefficient_index": int(name.rsplit("_", 1)[1])}
    B.require(name in ("alpha_ge_zero", "alpha_le_one", "gamma_ge_zero"), "KNOWN_ORIGINAL_HALFSPACE_NAME")
    return {"kind": "EXPLICIT_RESEARCH_PARAMETER_DOMAIN"}

def load_saved_rows(algebra):
    B.require(type(algebra) is dict and type(algebra.get("halfspaces")) is list
              and len(algebra["halfspaces"]) == 370, "SAVED_370_HALFSPACES")
    rows, names = [], set()
    for source in algebra["halfspaces"]:
        B.require(type(source) is dict and set(source) == {"name", "constant", "alpha", "gamma"}, "SAVED_HALFSPACE_KEYS")
        name = source["name"]
        B.require(type(name) is str and 0 < len(name) <= 128 and name not in names, "UNIQUE_SAVED_HALFSPACE_NAME")
        names.add(name)
        rows.append({"name": name, **{k: B.saved_fraction(source[k]) for k in ("constant", "alpha", "gamma")}})
    return tuple(rows)

def axis_interval_and_conflict(rows, row_map):
    """Minimum-cardinality one/two-row conflict only on the fixed alpha=0 line."""
    lower, upper = None, None
    lower_names, upper_names, impossible = [], [], []
    by_name = {r["name"]: r for r in rows}
    for r in rows:
        B.check_time()
        c, g = r["constant"], r["gamma"]
        if g > 0:
            value = -c / g
            if lower is None or value > lower:
                lower, lower_names = value, [r["name"]]
            elif value == lower:
                lower_names.append(r["name"])
        elif g < 0:
            value = -c / g
            if upper is None or value < upper:
                upper, upper_names = value, [r["name"]]
            elif value == upper:
                upper_names.append(r["name"])
        elif c < 0:
            impossible.append(r["name"])
        B.count("alpha0_rows_independently_reduced")
    B.require(lower is not None and upper is not None, "BOUNDED_ALPHA_ZERO_GAMMA")
    empty = bool(impossible) or lower > upper
    if impossible:
        weights = {impossible[0]: Q(1)}
    elif empty:
        lo, hi = by_name[lower_names[0]], by_name[upper_names[0]]
        weights = {lo["name"]: -hi["gamma"], hi["name"]: lo["gamma"]}
    else:
        weights = None
    witness = None
    if weights is not None:
        totals = {k: sum((v * by_name[n][k] for n, v in weights.items()), Q())
                  for k in ("constant", "alpha", "gamma")}
        B.require(all(v > 0 for v in weights.values()) and totals["gamma"] == 0
                  and totals["constant"] < 0, "EXACT_RESTRICTED_AXIS_CONTRADICTION")
        witness = {"scope": "ALPHA_FIXED_TO_ZERO_ONLY", "fixed_alpha": Q(),
                   "support_size": len(weights), "weights": weights, "combined": totals,
                   "minimum_cardinality_among_one_or_two_row_axis_conflicts": True,
                   "support": [{"name": n, **row_meaning(n, row_map)} for n in weights],
                   "proves_full_two_dimensional_infeasibility": False}
        B.count("alpha0_conflict_support_rows", len(weights))
    return {"lower": lower, "upper": upper, "empty": empty,
            "constant_impossible": tuple(impossible), "scope": "ALPHA_ZERO_ONLY",
            "lower_attainers": [{"name": n, **row_meaning(n, row_map)} for n in lower_names],
            "upper_attainers": [{"name": n, **row_meaning(n, row_map)} for n in upper_names],
            "minimal_conflict": witness}

def check_custody(raw):
    B.require(B.digest(raw) == {"bytes": B.ZIP_BYTES, "sha256": B.ZIP_SHA}, "EXACT_ORIGINAL_STAGE_A_ARCHIVE")
    members = B.zip_members(raw, 30, 8 * B.MIB)
    B.require(len(members) == 30, "THIRTY_ORIGINAL_MEMBERS")
    manifest = B.json_load(members["COMPLETE_MANIFEST.private.json"])
    B.require(manifest["schema"] == "hepta.two-parameter-stage-a.complete-manifest.v1"
              and manifest["manifest_excludes_itself"] is True and manifest["all_original_bytes_preserved"] is True,
              "ORIGINAL_MANIFEST_SCOPE")
    declared = {}
    for d in manifest["files"]:
        B.require(type(d) is dict and set(d) == {"path", "bytes", "sha256"}
                  and d["path"] not in declared, "ORIGINAL_MANIFEST_ENTRY")
        declared[d["path"]] = {"bytes": d["bytes"], "sha256": d["sha256"]}
    B.require(set(declared) == set(members) - {"COMPLETE_MANIFEST.private.json"}, "COMPLETE_MANIFEST_COVERAGE")
    B.require(all(B.digest(members[n]) == d for n, d in declared.items()), "ALL_ORIGINAL_MEMBER_SHA")
    B.count("original_archive_members_crc_sha_checked", len(members))
    before, after = (B.json_load(members["actual/INPUTS_" + t + ".json"]) for t in ("BEFORE", "AFTER"))
    freeze = B.json_load(members["inputs/SOURCE_FREEZE.json"])
    review = B.json_load(members["inputs/SOURCE_REVIEW.json"])
    admission = B.json_load(members["inputs/ROOT_ADMISSION.json"])
    descriptors = B.json_load(members["inputs/INPUT_DESCRIPTORS.json"])
    result = B.json_load(members["actual/RESULT.private.json"])
    intent = B.json_load(members["actual/INTENT.json"])
    protocol = B.json_load(members["inputs/STAGE_A_PROTOCOL.json"])
    env = B.json_load(members["actual/ACTUAL_ENVIRONMENT.json"])
    execution_id = "wsp-bd719729-two-parameter-stage-a-colab-v2"
    B.require(all(d["execution_id"] == execution_id for d in
                  (manifest, freeze, admission, descriptors, result, intent, protocol)), "ONE_ORIGINAL_EXECUTION")
    B.require(result["status"] == "completed_parameter_analysis" and result["original_anchor_exact_checks_pass"] is True
              and result["source_and_input_after_check_pass"] is True, "SAVED_STAGE_A_COMPLETION")
    B.require(before["private_files"] == after["private_files"] and before["source"] == after["source"]
              and after["all_exact_before_after"] is True, "SAVED_BEFORE_AFTER_EQUAL")
    private = {n[7:]: B.digest(v) for n, v in members.items() if n.startswith("inputs/")}
    B.require(before["private_files"] == private and len(private) == 15, "ALL_FIFTEEN_PRIVATE_INPUTS")
    source_desc = B.digest(members["source/stage_a_colab.py"])
    B.require(before["source"] == source_desc == freeze["entry_source"], "ORIGINAL_SOURCE_BYTES")
    B.require(set(freeze["private_members"]) == set(DATA_NAMES) | {"two_parameter_contract.py", "STAGE_A_PROTOCOL.json", "INPUT_DESCRIPTORS.json"},
              "ORIGINAL_TWELVE_FREEZE_BINDINGS")
    B.require(all(private[n] == d for n, d in freeze["private_members"].items()), "FROZEN_MEMBERS_MATCH")
    freeze_sha, review_sha = (B.digest(members["inputs/" + n])["sha256"] for n in ("SOURCE_FREEZE.json", "SOURCE_REVIEW.json"))
    B.require(review["review_pass"] is True and review["source_freeze_sha256"] == freeze_sha
              and review["entry_source_sha256"] == source_desc["sha256"], "ORIGINAL_SOURCE_REVIEW_BOUND")
    B.require(admission["analysis_execution_admitted"] is True and admission["source_freeze_sha256"] == freeze_sha
              and admission["source_review_sha256"] == review_sha
              and admission["entry_source_sha256"] == source_desc["sha256"]
              and admission["protocol_sha256"] == private["STAGE_A_PROTOCOL.json"]["sha256"], "ORIGINAL_ROOT_SCOPE_BOUND")
    for key in ("model_execution_admitted", "score_execution_admitted", "candidate_materialization_admitted",
                "solver_execution_admitted", "new_samples_admitted", "production_adoption", "automatic_retry"):
        B.require(admission[key] is False, "NO_HIDDEN_ORIGINAL_AUTHORITY_" + key)
    B.require(result["source_freeze_sha256"] == freeze_sha and result["source_sha256"] == source_desc["sha256"]
              and intent["source_freeze_sha256"] == freeze_sha and intent["source_sha256"] == source_desc["sha256"], "RESULT_INTENT_SOURCE_LINK")
    B.require(set(descriptors["data"]) == set(DATA_NAMES) and all(private[n] == descriptors["data"][n] for n in DATA_NAMES),
              "NINE_ORIGINAL_DATA_SHA")
    attest = B.json_load(members["provider/PRIVATE_INPUT_ATTESTATION.before.json"])
    resources = B.json_load(members["provider/PRIVATE_PROCESS_RESOURCES.json"])
    B.require(attest["schema"] == "hepta-colab-private-input-attestation-v1"
              and attest["all_file_bytes_verified_before_child"] is True
              and attest["router_binding"]["task_id"] == execution_id, "SAVED_PROVIDER_BEFORE_ATTESTATION")
    att_files = {x["name"]: {"bytes": x["bytes"], "sha256": x["sha256"]} for x in attest["files"]}
    B.require(len(attest["files"]) == 15 and att_files == private, "SAVED_PRIVATE_ATTESTATION_ALL_INPUTS")
    B.require(before["private_attestation_sha256"] == B.digest(members["provider/PRIVATE_INPUT_ATTESTATION.before.json"])["sha256"]
              and before["resource_attestation_sha256"] == B.digest(members["provider/PRIVATE_PROCESS_RESOURCES.json"])["sha256"], "BEFORE_ATTESTATION_HASHES")
    B.require(resources["code_sha256"] == source_desc["sha256"]
              and resources["identity"] == {k: attest[k] for k in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")},
              "SAVED_SAME_PROVIDER_CHILD")
    B.require(env["full_runtime_image_identity_claimed"] is False, "NO_FULL_RUNTIME_IMAGE_CLAIM")
    return members, descriptors, result, {"archive": B.digest(raw), "manifest": B.digest(members["COMPLETE_MANIFEST.private.json"]),
                "member_count": 30, "source": source_desc, "source_freeze_sha256": freeze_sha,
                "private_before_after_equal": True, "saved_provider_before_input_binding_checked": True,
                "external_chain_exit": 3, "external_collected_or_release_independently_checked_here": False,
                "original_external_failure_not_upgraded": True, "full_runtime_image_identity_claimed": False}

def audit(raw, persist):
    """Independently reconstruct all original constraints and durable progress."""
    members, descriptors, old_result, custody = check_custody(raw)
    persist("CUSTODY_REVIEW.private.json", custody)
    data = {n: members["inputs/" + n] for n in DATA_NAMES}
    train, expanded_bytes = B.training_json_lines(data["TRAIN_EPISODES.jsonl.gz"])
    original, fit = (B.json_load(data[n]) for n in ("ORIGINAL_CONSTRAINTS.json", "POSTERIOR_FIT_RESULT.json"))
    qraw = B.npy_payload(data["POSTERIOR_JOINT.npy"], (384, 24), "<f8")
    B.require(hashlib.sha256(qraw).hexdigest() == descriptors["fixed_payload_sha256"]["q"], "ORIGINAL_Q_PAYLOAD_IDENTITY")
    _, qflat = B.finite_words(qraw, 64, "saved_q_F64_fraction_decodes")
    B.require(all(Q() < x <= B.FEATURE_LIMIT for x in qflat), "ORIGINAL_Q_FINITE_INTERIOR")
    qrows = tuple(qflat[24 * i:24 * (i + 1)] for i in range(384))
    npzs = {n: B.zip_members(data[n], 64, 4 * B.MIB, flat=True) for n in
            ("TRAIN_FIELDS.npz", "ORIGINAL_FIELDS.npz", "POSTERIOR_FIELDS.npz", "HCSN_FIELDS.npz", "EWMA_FIELDS.npz")}
    B.count("original_NPZ_containers_crc_checked", len(npzs))
    B.count("original_NPZ_member_crc_sha_checked", sum(len(v) for v in npzs.values()))
    consumed = set()
    def array(archive, key, shape):
        identity = (archive, key)
        B.require(identity not in consumed, "NO_REPEATED_ARRAY_CONSUMPTION")
        consumed.add(identity)
        B.count("original_NPZ_required_arrays_decoded")
        return B.npy_payload(npzs[archive][key + ".npy"], shape, "<f4")
    outputs, accepted_rows = {}, {}
    for rep in REPRESENTATIONS:
        B.check_time()
        old, f = original["probes"][rep], fit["probes"][rep]
        ids, rids, signs, roles, required = (old[k] for k in
           ("constraint_row_indices", "constraint_row_ids", "constraint_signs", "constraint_roles", "required_margins"))
        B.require(all(type(x) is list and len(x) == 354 for x in (ids, rids, signs, roles, required)), "ORIGINAL_354_CONDITIONS")
        B.require(all(type(i) is int and 0 <= i < 384 for i in ids) and len(set(ids)) == 354
                  and all(type(r) is int for r in rids) and len(set(rids)) == 354, "ORIGINAL_IDS_AND_INDICES")
        B.require(all(type(s) is int and s in (-1, 1) for s in signs)
                  and all(type(role) is str and 0 < len(role) <= 256 for role in roles), "ORIGINAL_SIGN_ROLE_TYPES")
        B.require([train[i]["row_id"] for i in ids] == rids and all(x in rids for x in WRONG_SIGN_IDS)
                  and old["selected_seeds"] == [12010000, 12010004, 12010007, 12010010], "ORIGINAL_ROLE_MEMBERSHIP")
        for x, y in (("constraint_row_indices", "old_constraint_row_indices"), ("constraint_row_ids", "old_constraint_row_ids"),
                     ("constraint_signs", "constraint_signs"), ("constraint_roles", "constraint_roles"), ("required_margins", "required_margins")):
            B.require(old[x] == f[y], "ORIGINAL_FIT_CONDITION_IDENTITY_" + x)
        B.require(len(old["rms"]) == 24 and len(f["rms"]) == 48
                  and f["rms"][24:] == fit["probes"]["hcsn"]["rms"][24:], "ORIGINAL_RMS_LAYOUT")
        rms_values = old["rms"] + f["rms"][24:]
        rms_raw = struct.pack("<48d", *map(float, rms_values))
        B.require(rms_raw == struct.pack("<48d", *map(float, f["rms"])), "SAVED_RMS_WORD_IDENTITY")
        _, rms = B.finite_words(rms_raw, 64, "original_RMS_F64_fraction_decodes")
        B.require(all(x > 0 for x in rms), "POSITIVE_ORIGINAL_RMS")
        train_parent = array("TRAIN_FIELDS.npz", rep + "_prior", (2, 24))
        original_parent = array("ORIGINAL_FIELDS.npz", rep + "_prior", (2, 24))
        fit_parent = array("POSTERIOR_FIELDS.npz", rep + "_prior", (2, 48))
        parent = array(rep.upper() + "_FIELDS.npz", rep + "_prior", (2, 48))
        current = array(rep.upper() + "_FIELDS.npz", rep + "_joint_candidate", (2, 48))
        B.require(parent == fit_parent and parent[:96] + parent[192:288] == train_parent == original_parent
                  and parent[96:192] + parent[288:384] == bytes(192), "ORIGINAL_PARENT_IDENTITY_NO_REANCHOR")
        pins = descriptors["fixed_payload_sha256"]
        B.require(hashlib.sha256(parent).hexdigest() == pins[rep + "_parent"]
                  and hashlib.sha256(current).hexdigest() == pins[rep + "_current"], "FULL_FIELD_PAYLOAD_PINS")
        words, vals = B.finite_words(current, 32, "current_field_F32_fraction_decodes")
        _, pvals = B.finite_words(parent, 32, "parent_field_F32_fraction_decodes")
        B.require(all(vals[j] == -vals[j + 48] and pvals[j] == -pvals[j + 48] for j in range(48)), "CENTERED_TWO_ROW_FIELDS")
        a = tuple(vals[72 + 2 * k] - vals[24 + 2 * k] for k in range(12))
        B.require(all(x >= 0 and vals[24 + 2 * k] == -x / 2 and vals[25 + 2 * k] == x / 2
                      and vals[72 + 2 * k] == x / 2 and vals[73 + 2 * k] == -x / 2 for k, x in enumerate(a)),
                  "FOUR_WORD_NONNEGATIVE_PRIMARY")
        mean = sum(a, Q()) / 12
        u = tuple(x - mean for x in a)
        diff = tuple(vals[j + 48] - vals[j] for j in range(48))
        cost_terms = tuple(rms[j] * (abs(vals[j] - pvals[j]) + abs(vals[j + 48] - pvals[j + 48])) for j in range(48))
        B.count("physical_two_row_cost_terms", 48)
        cost, old_cost = sum(cost_terms, Q()), sum(cost_terms[:24], Q())
        posterior_cost = tuple(rms[24 + 2 * k] + rms[25 + 2 * k] for k in range(12))
        B.require(cost == old_cost + sum((c * x for c, x in zip(posterior_cost, a)), Q()), "EXACT_PHYSICAL_EFFECTIVE_COST_EQUIVALENCE")
        features, feature_bytes = [], bytearray()
        for row in train:
            values = row["features"][rep]
            B.require(type(values) is list and len(values) == 24 and all(type(x) in (float, int) for x in values), "ORIGINAL_FEATURE_VECTOR")
            raw_features = struct.pack("<24d", *map(float, values))
            feature_bytes.extend(raw_features)
            _, values = B.finite_words(raw_features, 64, "original_feature_F64_fraction_decodes")
            B.require(all(abs(x) <= B.FEATURE_LIMIT for x in values), "ORIGINAL_FEATURE_RANGE")
            features.append(values)
        rows = [{"name": "alpha_ge_zero", "constant": Q(), "alpha": Q(1), "gamma": Q()},
                {"name": "alpha_le_one", "constant": Q(1), "alpha": Q(-1), "gamma": Q()},
                {"name": "gamma_ge_zero", "constant": Q(), "alpha": Q(), "gamma": Q(1)}]
        rows.extend({"name": "a_nonnegative_" + str(i), "constant": Q(), "alpha": u[i], "gamma": Q(1)} for i in range(12))
        rows.append({"name": "original_parent_budget", "constant": Q(4) - old_cost,
                     "alpha": -sum((c * v for c, v in zip(posterior_cost, u)), Q()), "gamma": -sum(posterior_cost, Q())})
        protected, role_map = [], {}
        for i, rid, sign, role, margin in zip(ids, rids, signs, roles, required):
            B.check_time()
            mu = B.exact_json_f64(margin)
            B.require(mu >= 0, "NONNEGATIVE_ORIGINAL_REQUIRED_MARGIN")
            B.count("required_margin_F64_fraction_decodes")
            h = features[i] + qrows[i]
            b = sum((h[j] * diff[j] for j in range(24)), Q())
            old_scale = sum((abs(h[j]) * (abs(vals[j]) + abs(vals[j + 48])) for j in range(24)), Q())
            # Independently group one guard coefficient per hypothesis first.
            kappa = tuple(sign * (h[24 + 2 * k] - h[25 + 2 * k])
                          - B.GAMMA * (h[24 + 2 * k] + h[25 + 2 * k]) for k in range(12))
            name = "protected_" + str(rid)
            rows.append({"name": name, "constant": sign * b - B.GAMMA * old_scale - B.TINY - mu,
                         "alpha": sum((x * y for x, y in zip(kappa, u)), Q()), "gamma": sum(kappa, Q())})
            ideal = sum((h[j] * diff[j] for j in range(48)), Q())
            scale = sum((abs(h[j]) * (abs(vals[j]) + abs(vals[j + 48])) for j in range(48)), Q())
            slack = sign * ideal - B.GAMMA * scale - B.TINY - mu
            item = {"original_index": i, "original_row_id": rid, "original_role": role, "sign": sign,
                    "required": mu, "independent_ideal_margin": ideal,
                    "independent_absolute_scale": scale, "independent_anchor_slack": slack}
            protected.append(item)
            role_map[name] = item
            B.count("independent_full_margin_rows")
            B.count("independent_full_margin_products", 48)
            B.count("independent_full_scale_products", 48)
        rebuilt = tuple(rows)
        stored = B.json_load(members["actual/" + rep.upper() + "_FULL_HALFSPACES.private.json"])
        stored_rows = load_saved_rows(stored)
        B.require(stored_rows == rebuilt, "ALL_370_INDEPENDENT_HALFSPACE_EQUALITIES")
        B.count("independent_halfspaces_reconstructed_and_compared", len(rebuilt))
        B.require(tuple(B.saved_fraction(x) for x in stored["exact_a"]) == a
                  and B.saved_fraction(stored["exact_mean"]) == mean
                  and tuple(B.saved_fraction(x) for x in stored["exact_u"]) == u
                  and B.saved_fraction(stored["fixed_old_cost"]) == old_cost
                  and tuple(B.saved_fraction(x) for x in stored["posterior_cost"]) == posterior_cost,
                  "SAVED_FAMILY_BASIS_AND_COST")
        B.require(stored["schema"] == "hepta.posterior-two-parameter.algebra.v1"
                  and stored["protected_row_count"] == 354
                  and stored["original_old24_words"] == [words[48 * r + j] for r in range(2) for j in range(24)], "SAVED_FIELD_WORD_PROVENANCE")
        for key in ("caller_provenance_authenticated", "actual_readout_checked", "new_candidate_materialized", "scientific_execution_admitted"):
            B.require(stored[key] is False, "ORIGINAL_HELPER_AUTHORITY_NOT_UPGRADED_" + key)
        excess = tuple(r["constant"] + r["alpha"] + r["gamma"] * mean for r in rebuilt)
        B.require(tuple(B.saved_fraction(x) for x in stored["original_parameter_excesses"]) == excess
                  and excess[:16] == (Q(1), Q(), mean, *a, Q(4) - cost)
                  and excess[16:] == tuple(x["independent_anchor_slack"] for x in protected), "INDEPENDENT_ANCHOR_ALL_CONSTRAINTS")
        B.require(all(x >= 0 for x in excess) and stored["original_parameter_pass"] is True,
                  "SAVED_ANCHOR_IS_FEASIBLE_FULL_TWO_DIMENSIONAL_FAMILY")
        saved_protected = B.json_load(members["actual/" + rep.upper() + "_ORIGINAL_PROTECTED_ROWS.private.json"])
        B.require(saved_protected["rows"] == B.json_ready(protected) and saved_protected["count"] == 354
                  and saved_protected["representation"] == rep and saved_protected["labels_used_for_selection"] is False
                  and saved_protected["actual_score_calls"] == 0, "ALL_354_SAVED_ROLE_MARGIN_RECORDS")
        B.require(saved_protected["original_feature_F64_payload_sha256"] == hashlib.sha256(feature_bytes).hexdigest()
                  and saved_protected["original_rms_F64_payload_sha256"] == hashlib.sha256(rms_raw).hexdigest()
                  and saved_protected["original_parent_sha256"] == pins[rep + "_parent"]
                  and saved_protected["current_field_sha256"] == pins[rep + "_current"], "PROTECTED_INPUT_PAYLOAD_BINDINGS")
        axis = axis_interval_and_conflict(rebuilt, role_map)
        previous = old_result["probes"][rep]
        observed = previous["real_alpha0_interval"]
        B.require(B.saved_fraction(observed["lower"]) == axis["lower"]
                  and B.saved_fraction(observed["upper"]) == axis["upper"]
                  and observed["empty"] is axis["empty"] and observed["constant_impossible"] == list(axis["constant_impossible"])
                  and observed["scope"] == "ALPHA_ZERO_ONLY", "SAVED_ALPHA_ZERO_INTERVAL_EQUALITY")
        B.require(axis["empty"] is True and previous["F32_alpha0_range"]["helper"] ==
                  {"first": None, "last": None, "count": 0, "scope": "ALPHA_ZERO_ONLY"}
                  and previous["F32_alpha0_range"]["word_cases"] == [], "ACTUAL_EMPTY_AXIS_HAS_NO_WORD_SEARCH")
        B.require(previous["halfspaces"] == B.digest(members["actual/" + rep.upper() + "_FULL_HALFSPACES.private.json"])
                  and previous["protected_rows"] == B.digest(members["actual/" + rep.upper() + "_ORIGINAL_PROTECTED_ROWS.private.json"]), "RESULT_ARTIFACT_REFERENCES")
        B.require(B.saved_fraction(previous["original_complete_weighted_L1"]) == cost
                  and B.saved_fraction(previous["fixed_old24_cost"]) == old_cost
                  and B.saved_fraction(previous["mean_exact"]) == mean
                  and previous["full_2d_family_infeasible_claimed"] is False, "RESULT_SCOPE_AND_PARENT_BUDGET")
        report = {"representation": rep, "halfspace_count": 370, "protected_row_count": 354,
                  "source_halfspaces": B.digest(members["actual/" + rep.upper() + "_FULL_HALFSPACES.private.json"]),
                  "original_anchor": {"alpha": Q(1), "gamma": mean, "all_370_conditions_pass": True},
                  "axis": axis, "original_full_family_nonempty_by_saved_anchor": True,
                  "labels_used_for_selection": False, "candidate_materialized": False,
                  "actual_readout_or_feature_generation_checked": False, "counts_prefix": dict(B.COUNTS)}
        persist("SAVED_AUDIT_" + rep.upper() + ".private.json", report)
        outputs[rep] = report
        accepted_rows[rep] = {"rows": rebuilt, "row_map": role_map, "mean": mean, "u": u}
    B.require(len(consumed) == 10 and B.COUNTS["independent_full_margin_rows"] == 708
              and B.COUNTS["independent_halfspaces_reconstructed_and_compared"] == 740
              and B.COUNTS["independent_full_margin_products"] == 33984
              and B.COUNTS["independent_full_scale_products"] == 33984, "COMPLETE_SAVED_ARITHMETIC_SCOPE")
    return accepted_rows, {"schema": "hepta.two-parameter-stage-a.saved-audit.v1", "pass": True,
             "custody": custody, "representations": outputs, "training_rows": 384,
             "expanded_training_json_bytes": expanded_bytes, "counts": dict(B.COUNTS),
             "original_helper_imports": 0, "new_model_or_scoring_or_filter_calls": 0,
             "new_data_or_labels_or_rng": 0, "mixed_training_JSON_label_fields_decoded_not_used": 384,
             "physical_weight_writes": 0, "external_chain_exit3_preserved": True}
