"""Fixed original archive and saved-tap binding; no module-level input/model work."""
from fractions import Fraction as F
import hashlib
import io
import json
import struct
import zipfile
from fkeep_core import Row, coefficient_vector, f64, need
import compact_binding

V78_PREFIX = "V78_COMPLETE_TREE/science/actual/wsp601614-q147-semantic-support-taps-workspace-20261220-v78/execution_inputs/inputs/"


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def original_archive(raw, cap):
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(len(infos) <= 4096 and len(set(z.namelist())) == len(infos)
         and sum(i.file_size for i in infos) <= cap and not any(i.is_dir() for i in infos),
         "bounded unique frozen archive")
    return z


def rationals(raw):
    """Original HQ147FR1 codec, exactly 38483 saved values, no reconstruction."""
    need(raw[:8] == b"HQ147FR1" and struct.unpack_from("<I", raw, 8)[0] == 38483, "original rational roles")
    out, offset = [], 12
    for _ in range(38483):
        need(offset+9 <= len(raw), "complete saved scalar header")
        sign, ns, ds = struct.unpack_from("<BII", raw, offset); offset += 9
        need(sign in (0, 1) and ns <= 2048 and 0 < ds <= 2048 and offset+ns+ds <= len(raw),
             "bounded canonical saved rational")
        nr, dr = raw[offset:offset+ns], raw[offset+ns:offset+ns+ds]; offset += ns+ds
        need((not nr or nr[-1]) and dr[-1] and (nr or sign == 0), "minimal signed integer representation")
        n, d = int.from_bytes(nr, "little"), int.from_bytes(dr, "little")
        value = F(-n if sign else n, d)
        need(abs(value.numerator) == n and value.denominator == d, "original reduced fraction")
        out.append(value)
    need(offset == len(raw), "complete original rational stream")
    return tuple(out)


def load(spec, read_pinned, budget, count, emit):
    compact_raw = b"".join(read_pinned(item) for item in spec["input_parts"])
    need(pin(compact_raw) == spec["compact_input"] and len(compact_raw) <= 8 << 20,
         "complete admitted compact input bytes")
    prep = original_archive(compact_raw, 40 << 20)
    manifest_raw = prep.read("INPUT_MANIFEST.json")
    need(pin(manifest_raw) == spec["member_manifest"], "actual compact member manifest")
    manifest = json.loads(manifest_raw)
    need(set(prep.namelist()) == set(manifest["members"]) | {"INPUT_MANIFEST.json"},
         "all and only frozen compact members")
    for i, (name, item) in enumerate(manifest["members"].items()):
        budget("compact_original_byte_binding", i)
        need(pin(prep.read(name)) == {k: item[k] for k in ("bytes", "sha256")}, "selected original member bytes")
    bound = compact_binding.bind(prep)
    need(bound.summary["selected_states"] == 10740 and len(bound.cases) == 177, "all177 original cases")
    prefix = "original/input/scientific/"
    params = prep.read("compact/SHARED_PARAMETERS.f64le")
    need(pin(params) == {"bytes": 5488, "sha256": "03df48130e871f380525541268c41399b3fb9f3b1df64916063902b40e3dbe4a"},
         "same original R3/P196 parameter bytes")
    model_raw = prep.read("compact/SHARED_R3_MODEL.json.gz")
    contract = json.loads(prep.read("compact/CONTRACT.json"))
    values = rationals(prep.read("compact/EXACT_VALUES.rationals"))
    need(contract["rational_ranges"] == {"active_original_rhs": [0, 13165],
         "old_constant_original_rhs": [13165, 24259], "new_constant_differences": [24259, 30281],
         "fixed_B_d": [30281, 38483]}, "original exact RHS and scalar roles")
    constant_failures, trust_failures = [], []
    for i, rhs in enumerate(values[13165:24259]):
        if rhs + F(1, 1 << 36) > 0: constant_failures.append(["old", i])
    for i, (value, meta) in enumerate(zip(values[24259:30281], contract["new_constant_rows"])):
        if not (value > 0 if meta["strict_positive"] else value >= 0): constant_failures.append(["fresh", i])
    for i, value in enumerate(values[30281:38483]):
        if not (-1 <= value <= 1): trust_failures.append(i)
    need(not constant_failures and not trust_failures, "unchanged original17116 constants and16404 fixed-B trust inequalities")
    count["original_rational_values_decoded"] = 38483
    count["unchanged_constant_comparisons"] = 17116
    count["unchanged_B_trust_inequalities"] = 16404
    def rows_named(stem, pages, total):
        names = sorted(n for n in prep.namelist() if n.startswith(prefix+stem+"_") and n.endswith(".jsonl"))
        need(len(names) == pages, "all original metadata pages")
        output = [json.loads(line) for name in names for line in prep.read(name).splitlines()]
        need(len(output) == total, "complete original row metadata")
        return output
    joint = rows_named("JOINT_ROBUST_ROWS", 72, 18251)
    new = rows_named("NEW_COMPARISON_ROWS", 20, 5086)
    problem = json.loads(prep.read(prefix+"JOINT_LP_ACTUAL_PROBLEM.json"))
    need((problem["rows"], problem["columns"], len(problem["matrix_pages"])) == (18251, 148, 72),
         "original full LP matrix origin")
    tap_zip = prep
    tap_result = json.loads(tap_zip.read("v82/actual/RESULT.json"))
    tap_index = json.loads(tap_zip.read("v82/actual/INDEX.json"))
    indexed = {x["name"]: x for x in tap_index["entries"]}
    summary_raw = tap_zip.read("v82/actual/FULL_TAP_SUMMARY.json")
    need(pin(summary_raw) == {k: indexed["FULL_TAP_SUMMARY.json"][k] for k in ("bytes", "sha256")}, "saved complete tap summary")
    summary = json.loads(summary_raw)
    need(tap_result["completed"] is True and tap_result["runtime_start_verified"]
         and tap_result["runtime_end_verified"] and
         all(v == 6455 for v in summary["constant_group_counts"].values()), "inherited all-group constancy")
    features, feature_count = {}, 0
    for ordinal, case in enumerate(bound.cases):
        budget("read_saved_tap_world", ordinal)
        name = "WORLD_%03d_TAPS.json" % ordinal
        raw = tap_zip.read("v82/actual/"+name)
        need(pin(raw) == {k: indexed[name][k] for k in ("bytes", "sha256")}, "original indexed world tap bytes")
        table = json.loads(raw)
        need(table["ordinal"] == ordinal and table["case_id"] == case["case_id"]
             and table["world_sha256"] == case["world"]["sha256"]
             and [r["state"] for r in table["rows"]] == list(bound.selected[ordinal]), "same complete saved state axis")
        for row in table["rows"]:
            taps = tuple(F(x) for x in row["features_exact"])
            need(len(taps) == 5, "all five original exact features")
            features[(ordinal, row["state"])] = taps; feature_count += 5
    need(len(features) == 10740 and feature_count == 53700, "all saved taps without recalculation")
    count["saved_tap_rationals_decoded"] = feature_count
    groups = dict(bound.active_groups)
    rows, previous = [], []
    for i, metadata in enumerate(joint):
        identity = tuple(metadata["source_identity"])
        if i < 13165:
            need(metadata["family"] == "old_original" and len(identity) == 6 and identity[0] == i,
                 "original active row namespace")
            _, origin, original_i, gi, w, u = identity
            members, rhs, strict = groups[(origin, gi)], values[i], False
        else:
            row = new[i-13165]
            ordinal, case_id, state = row["state"]
            w, u = row["target"], row["opponent"]
            need(identity == (i-13165, ordinal, case_id, state, w, u), "root namespace, not inherited group axis")
            members, strict = ((ordinal, state),), row["strict"]
            numerator, exponent = row["rhs_dyadic"]
            need(type(exponent) is int and 0 <= exponent <= 4096, "original dyadic RHS format")
            rhs = F(int(numerator, 16), 1 << exponent)
        need(metadata["tau_on_new_strict"] is strict, "same first-legal strict row direction")
        taps = features[members[0]]
        c = coefficient_vector(w, u, taps)
        reserve = F(int(metadata["RN32_reserve_numerator_hex"], 16), int(metadata["RN32_reserve_denominator_hex"], 16))
        upper = f64(struct.unpack("<Q", bytes.fromhex(metadata["upper_guarded_RHS_F64_LE"]))[0])
        prior = f64(struct.unpack("<Q", bytes.fromhex(metadata["previous_guarded_RHS_F64_LE"]))[0])
        previous.append(prior)
        rows.append(Row(i, metadata["family"], identity, w, u, members, taps, c, rhs, strict, reserve, upper))
    need(sum(r.strict for r in rows) == 2506 and sum(len(r.members) for r in rows) == 24122,
         "all original strict and expanded comparison identities")
    v84 = json.loads(prep.read("compact/V84_RESULT.json"))
    request84_raw = prep.read("compact/V84_REQUEST.json")
    request84 = json.loads(request84_raw)
    need(v84["scientific_completed"] is True and v84["runtime_before_verified"] and v84["runtime_after_verified"]
         and v84["request"] == pin(request84_raw)
         and pin(params) == {k: request84["inputs"]["parameters"][k] for k in ("bytes", "sha256")},
         "same completed original196 preflight and exact raw words")
    verdicts = v84["three_verdicts"]
    need(verdicts["original_196_head_radius_passed"] and verdicts["all_147_Q_in_original_directed_box"]
         and verdicts["exact_F32_representable_Q_count"] == 0, "F_keep fixed F64 parent, never silently F32")
    dual_zip = prep
    proof_raw = dual_zip.read(V78_PREFIX+"proof/INDEPENDENT_FARKAS_RESULT.json")
    need(pin(proof_raw) == {"bytes": 55512, "sha256": "9845fd9b942071799dd7066bd286703db48e787fb4112c84c395527d760d6e67"}, "original independent exact adjoint proof")
    proof = json.loads(proof_raw)
    weights = [json.loads(dual_zip.read(V78_PREFIX+"weights/PRIMARY_WEIGHT_%03d.json" % i)) for i in range(99)]
    domains = [json.loads(line) for line in prep.read(prefix+"ORIGINAL_DOMAIN_000.jsonl").splitlines()]
    result = {"bound": bound, "rows": tuple(rows), "joint_metadata": joint, "old_previous_RHS": tuple(previous),
        "q147": tuple(f64(x[0]) for x in struct.iter_unpack("<Q", params[:1176])),
        "original_head_distance_squared": F(verdicts["R3_P196_squared_distance_exact"]),
        "original_R3_box_passed": verdicts["all_147_Q_in_original_directed_box"],
        "all_domain_rows": domains, "dual_proof": proof, "dual_weights": weights,
        "model_raw": model_raw, "features": features, "parameters_raw": params,
        "public_word_tables": {i: json.loads(tap_zip.read("v82/actual/WORLD_%03d_TAPS.json" % i))["public_words"]
                               for i in range(177)}}
    def matrix_pages():
        for page in problem["matrix_pages"]:
            budget("original_matrix_page", page["first"])
            raw_arrays = []
            for role in ("A", "b"):
                obj = page[role]; parts = []
                for item in obj["parts"]:
                    raw = prep.read(prefix+item["name"])
                    need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "original matrix part bytes")
                    parts.append(raw)
                array_raw = b"".join(parts)
                need(len(array_raw) == obj["bytes"] and obj["dtype"] == "<f8", "complete original array bytes")
                raw_arrays.append(array_raw)
            yield page["first"], page["last"], *raw_arrays
    emit("ORIGINAL_INPUT_BINDING.json", {"worlds": 177, "saved_states": 10740, "saved_taps": 53700,
         "comparison_rows": 18251, "original_box_rows": 294, "total_original_constraints": 18545,
         "expanded_comparisons": 24122, "old_fixed_constants": 17116, "fixed_B_trust_inequalities": 16404,
         "group_constancy_inherited_from_actual_V82": True, "group_constancy_means_equal_state_features_not_actions": True,
         "rank_or_adjoint_recomputed": False, "new_feature_or_model_calls": 0,
         "original_input_root_digest": manifest["original_archives"]["preparation"]["sha256"],
         "compact_transport_whole_archive_binder_claimed": False})
    return result, matrix_pages
