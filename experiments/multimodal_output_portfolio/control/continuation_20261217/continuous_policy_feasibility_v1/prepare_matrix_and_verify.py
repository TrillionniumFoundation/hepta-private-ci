"""Bounded saved-data compiler/certificate checker; never solves an LP or a model."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import zipfile
from fractions import Fraction as F

SCHEMA = "hepta.continuous-policy-feasibility.prepare.v1"
ZIP_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
MODES = ("text", "image", "audio", "video")
MAX_OPERATIONS = 250000
MAX_OUTPUT = 4 * 1024 * 1024
BEGIN = time.monotonic()
COUNTS = {"checked_fraction_operations": 0, "checks": 0}
INPUT_PINS = []
PUBLICATIONS = []
PUBLICATION_UNSEALED = False


class Rejected(Exception):
    pass


class Limited(Exception):
    pass


def need(condition, label):
    COUNTS["checks"] += 1
    if not condition:
        raise Rejected(label)


def budget():
    if time.monotonic() - BEGIN > 25 or time.process_time() > 20:
        raise Limited("work_time")
    if COUNTS["checked_fraction_operations"] > MAX_OPERATIONS:
        raise Limited("fraction_operation_cap")


def bounded(x):
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 4096:
        raise Limited("normalized_fraction_bits")
    return x


def operation(a, b, kind):
    COUNTS["checked_fraction_operations"] += 1
    budget()
    bounded(a)
    bounded(b)
    if kind in ("add", "sub"):
        temporary_bound = max(abs(a.numerator).bit_length() + b.denominator.bit_length(),
                              abs(b.numerator).bit_length() + a.denominator.bit_length()) + 1
        if temporary_bound > 8192:
            raise Limited("temporary_integer_prebound")
        numerator = a.numerator * b.denominator + (1 if kind == "add" else -1) * b.numerator * a.denominator
        denominator = a.denominator * b.denominator
    elif kind == "mul":
        numerator, denominator = a.numerator * b.numerator, a.denominator * b.denominator
    elif kind == "div":
        need(b != 0, "zero_denominator")
        numerator, denominator = a.numerator * b.denominator, a.denominator * b.numerator
    else:
        raise Rejected("operation_kind")
    if max(abs(numerator).bit_length(), abs(denominator).bit_length()) > 8192:
        raise Limited("temporary_integer_bits")
    return bounded(F(numerator, denominator))


def add(a, b):
    return operation(a, b, "add")


def sub(a, b):
    return operation(a, b, "sub")


def mul(a, b):
    return operation(a, b, "mul")


def div(a, b):
    return operation(a, b, "div")


def total(values):
    value = F(0)
    for x in values:
        value = add(value, x)
    return value


def rational(value):
    need(type(value) is list and len(value) == 2, "rational_shape")
    for token in value:
        need(type(token) is str and token and token not in ("-", "+"), "integer_token_type")
        digits = token[1:] if token.startswith("-") else token
        need(digits and all("0" <= c <= "9" for c in digits), "integer_digits")
        if len(digits) > 155:
            raise Limited("certificate_integer_digits")
    n, d = map(int, value)
    need(str(n) == value[0] and str(d) == value[1] and d > 0, "canonical_integer_tokens")
    if max(abs(n).bit_length(), d.bit_length()) > 512:
        raise Limited("input_integer_bits")
    q = F(n, d)
    need(q.numerator == n and q.denominator == d, "reduced_fraction")
    return q


def pair(x):
    return [str(x.numerator), str(x.denominator)]


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def json_read(raw):
    return json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(Rejected("nonfinite_json")))


def read_pin(pin, cap):
    need(set(pin) == {"path", "bytes", "sha256"}, "input_pin_fields")
    need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap, "input_pin_size")
    path = Path(pin["path"])
    need(path.is_absolute(), "absolute_input_path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"], "regular_pinned_input")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    after = path.lstat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "input_stable_read")
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "input_hash")
    INPUT_PINS.append(dict(pin))
    budget()
    return raw


def row(terms, rhs, **metadata):
    result = {"terms": [[i, str(x.numerator), str(x.denominator)] for i, x in sorted(terms.items()) if x], "rhs": pair(rhs)}
    result.update(metadata)
    return result


def terms(row_value):
    result = {}
    for item in row_value["terms"]:
        need(type(item) is list and len(item) == 3 and type(item[0]) is int and 0 <= item[0] < 360, "sparse_term")
        need(item[0] not in result, "unique_sparse_index")
        result[item[0]] = rational(item[1:])
    need(list(result) == sorted(result), "sorted_sparse_terms")
    return result


def dot(row_value, vector):
    return total(mul(q, vector[i]) for i, q in terms(row_value).items())


def row_key(row_value):
    return (tuple(tuple(t) for t in row_value["terms"]), tuple(row_value["rhs"]))


def unpack(raw):
    need(len(raw) == 670503 and hashlib.sha256(raw).hexdigest() == ZIP_SHA, "frozen_bundle")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == len({i.filename for i in infos}) == 16, "member_count")
        need(sum(i.file_size for i in infos) == 2903455, "expanded_bytes")
        need(all(0 <= i.file_size <= 2 * 1024 * 1024 and not i.is_dir() and "/" not in i.filename and "\\" not in i.filename for i in infos), "flat_bounded_members")
        data = {i.filename: archive.read(i) for i in infos}
    contract = json_read(data["INPUT_CONTRACT.json"])
    need(set(data) == set(contract["original_files"]) | {"INPUT_CONTRACT.json"}, "member_namespace")
    for name, pin in contract["original_files"].items():
        need(len(data[name]) == pin["bytes"] and hashlib.sha256(data[name]).hexdigest() == pin["sha256"], "member_pin:" + name)
    need(contract["current_checkpoint"] == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8", "generator_checkpoint")
    need(contract["floor_checkpoint"] == "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2", "original_floor_checkpoint")
    return contract, json_read(data["mapping.json"]), [json_read(data[f"tree_{c:02d}.json"]) for c in range(8)]


def build(contract, mapping, trees, audit, features):
    need(audit["input_zip"]["sha256"] == ZIP_SHA and audit["checks"] == 39681 and audit["all_checks_passed"] is True, "prior_saved_audit_binding")
    need(len(mapping["variables"]) == 360 and len(mapping["equalities"]) == 112 and len(mapping["greater_equal_inequalities"]) == 392, "original_matrix_sizes")
    need(len(mapping["leaves"]) == 584 and rational(mapping["global_context_probability"]) == F(1, 8), "original_leaf_prior")
    x = [rational(v) for v in mapping["baseline_occupancy"]]
    need(len(x) == 360 and [pair(v) for v in x] == audit["baseline_occupancy"], "saved_baseline_vector")
    E = list(mapping["equalities"])
    base_F = list(mapping["greater_equal_inequalities"])
    groups = {}
    records = []
    leaf_quality = [[None] * 73 for _ in range(8)]
    quality_coefficients = {(c, m): {} for c in range(8) for m in range(4)}
    terminal_mass = [{} for _ in range(8)]
    ratio_rows = []
    for c, tree in enumerate(trees):
        need(len(tree["policy_nodes"]) == 9 and len(tree["leaves"]) == 73 and len(tree["payloads"]) == 76, "complete_tree_shape")
        need(tree["leaf_scores"] == 73 and tree["integer_total"] == 1024 and tree["failure_probability_count"] == 0, "complete_saved_law")
        for n, node in enumerate(tree["policy_nodes"]):
            k = node["integer_counts"]
            need(len(k) == 5 and all(type(v) is int and v > 0 for v in k) and sum(k) == 16, "five_positive_counts")
            need(node["legal_actions"] == list(range(5)) and node["completed_modalities"] == [True] * 4, "full_mask_menu")
            remaining = 2 if n == 0 else 1
            need(node["remaining_refines"] == remaining, "remaining_budget")
            hraw = bytes.fromhex(node["state_f32_hex"])
            need(len(hraw) == 64, "h16_bytes")
            h = struct.unpack("<16f", hraw)
            need(all(math.isfinite(v) for v in h), "finite_saved_h")
            key = (hraw + struct.pack("<6f", remaining / 2, (2 - remaining) / 2, 1, 1, 1, 1)).hex()
            groups.setdefault(key, []).append((c, n))
            reach = F(1) if n == 0 else div(x[c * 45 + (n - 1) // 2], F(2))
            for a in range(5):
                j = c * 45 + n * 5 + a
                need(mapping["variables"][j] == {"index": j, "context": c, "node": n, "action": a}, "variable_order")
                need(x[j] == mul(reach, F(k[a], 16)), "baseline_from_counts")
            records.append({"context": c, "node": n, "feature_f32_hex": key,
                            "reduced_feature18": [pair(F.from_float(v)) for v in h] + [pair(F(remaining, 2)), pair(F(1))],
                            "counts": k})
            for i in range(5):
                for j in range(5):
                    if i == j:
                        continue
                    coefficients = {c * 45 + n * 5 + i: F(-16), c * 45 + n * 5 + j: F(336)}
                    if n:
                        coefficients[c * 45 + (n - 1) // 2] = F(-10)
                    ratio_rows.append(row(coefficients, F(20) if n == 0 else F(0), kind="ratio21", context=c, node=n, low=i, high=j))
        for ell, leaf in enumerate(tree["leaves"]):
            need(leaf["structural_complete"] is True and leaf["terminal_status"] == "complete", "complete_terminal")
            ids = leaf["payload_ids"]
            need(len(ids) == 4 and all(type(v) is int and 0 <= v < 76 for v in ids), "four_payload_ids")
            quality = []
            for m, payload_id in enumerate(ids):
                payload = tree["payloads"][payload_id]
                need(payload["mode"] == MODES[m] and payload["structural_complete"] is True and payload["decoded_valid"] is True, "payload_quality_scope")
                q = rational(payload["quality"])
                need(0 <= q <= 1, "quality_unit_range")
                quality.append(q)
            leaf_quality[c][ell] = quality
            saved = mapping["leaves"][73 * c + ell]
            if ell == 0:
                variable, chance = c * 45 + 4, F(1)
            else:
                n, k = 1 + (ell - 1) // 9, (ell - 1) % 9
                action = 4 if k == 0 else (k - 1) // 2
                variable, chance = c * 45 + n * 5 + action, F(1) if k == 0 else F(1, 2)
            need(saved["context"] == c and saved["leaf"] == ell and saved["variable"] == variable and rational(saved["chance"]) == chance, "leaf_index_chance")
            need([rational(q) for q in saved["quality"]] == quality, "saved_quality_matches_payloads")
            need(F(leaf["count"], 1024) == mul(chance, x[variable]), "leaf_count_mass")
            terminal_mass[c][variable] = add(terminal_mass[c].get(variable, F(0)), chance)
            for m in range(4):
                coefficients = quality_coefficients[c, m]
                coefficients[variable] = add(coefficients.get(variable, F(0)), mul(chance, quality[m]))
    need(len(groups) == 40, "forty_exact_feature_groups")
    need(len(features["groups"]) == 40 and len(features["nodes"]) == 72, "feature_report_shape")
    aliases = []
    for group_number, (key, members) in enumerate(groups.items()):
        saved = features["groups"][group_number]
        c0, n0 = members[0]
        need(saved["group"] == group_number, "feature_group_index")
        need(saved["feature_f32_hex"] == key and saved["members"] == [list(t) for t in members], "feature_group_bytes")
        need(saved["reduced_feature18"] == records[c0 * 9 + n0]["reduced_feature18"], "reduced_feature_exact_words")
        need(saved["counts"] == records[c0 * 9 + n0]["counts"], "feature_target_counts")
        need([rational(v) for v in saved["p_table"]] == [F(v - 1, 11) for v in saved["counts"]], "feature_target_p")
        need(len(members) in (1, 2), "feature_group_cardinality")
        for c, n in members[1:]:
            need(c == c0 and n0 > 0 and n0 % 2 == 1 and n == n0 + 1, "fixed_equal_reach_alias")
            need(records[c * 9 + n]["counts"] == saved["counts"], "alias_target_counts")
            for a in range(5):
                aliases.append(row({c0 * 45 + n0 * 5 + a: F(-1), c * 45 + n * 5 + a: F(1)}, F(0), kind="feature_alias"))
    original_aliases = [r for r in E if r["kind"] == "alias"]
    alias_keys = {row_key(r) for r in aliases}
    need(len(aliases) == 160 and len(original_aliases) == 40 and all(row_key(r) in alias_keys for r in original_aliases), "old_alias_inclusion")
    old_keys = {row_key(r) for r in original_aliases}
    additional = [r for r in aliases if row_key(r) not in old_keys]
    need([row_key(r) for r in additional] == [row_key(r) for r in features["additional_aliases"]], "additional_alias_report")
    E.extend(additional)
    normalization = []
    for c in range(8):
        indices = [i for i, r in enumerate(E) if r["kind"] == "flow" and all(c * 45 <= j < (c + 1) * 45 for j, _, _ in r["terms"])]
        need(len(indices) == 9, "nine_flow_rows_per_root")
        coefficients = {}
        rhs = F(0)
        for i in indices:
            rhs = add(rhs, rational(E[i]["rhs"]))
            for j, value in terms(E[i]).items():
                coefficients[j] = add(coefficients.get(j, F(0)), value)
        coefficients = {j: value for j, value in coefficients.items() if value}
        need(rhs == 1 and coefficients == terminal_mass[c], "physical_normalization_is_sum_of_flows")
        normalization.append({"context": c, "flow_row_indices": indices, "terminal_mass": row(coefficients, F(1))})
    A, ranges = [], []
    delta = F.from_float(contract["fixed_recipe"]["numerical_quality_margin"])
    need(delta == F(7737125245533627, 77371252455336267181195264), "original_binary64_threshold")
    for r in base_F:
        if r["kind"] != "quality":
            continue
        c, m = r["context"], r["modality"]
        coefficients = {j: value for j, value in quality_coefficients[c, m].items() if value}
        need(terms(r) == coefficients, "original_quality_coefficients")
        kappa = rational(r["rhs"])
        values = [q[m] for q in leaf_quality[c]]
        lo, hi = min(values), max(values)
        scale = sub(hi, lo)
        support = lo >= kappa
        info = {"context": c, "modality": MODES[m], "modality_index": m, "kappa": pair(kappa),
                "minimum": pair(lo), "maximum": pair(hi), "range": pair(scale), "exact_support": support}
        ranges.append(info)
        if support:
            continue
        need(scale > 0 and lo < kappa <= hi, "active_range")
        centered = {j: div(sub(coefficients.get(j, F(0)), mul(kappa, mass)), scale) for j, mass in terminal_mass[c].items()}
        centered_row = row(centered, F(0), kind="normalized_quality", context=c, modality=m,
                           scale=pair(scale), kappa=pair(kappa), margin_rhs=pair(div(delta, scale)))
        need(dot(centered_row, x) == div(sub(dot(r, x), kappa), scale), "centered_baseline_identity")
        A.append(centered_row)
    need(len(E) == 232 and len(ratio_rows) == 1440 and len(A) == 24 and len(ranges) == 32, "compiled_counts")
    equal_groups = [g["group"] for g in features["groups"] if rational(g["p_table"][1]) == rational(g["p_table"][2])]
    different_groups = [g["group"] for g in features["groups"] if g["group"] not in equal_groups]
    need(len(equal_groups) == 39 and len(different_groups) == 1 and features["equal_target_groups"] == equal_groups
         and features["different_target_group"] == different_groups[0]
         and features["groups"][different_groups[0]]["members"] == [[3, 0]], "target_span_partition")
    base_F.extend(ratio_rows)
    for r in E:
        need(dot(r, x) == rational(r["rhs"]), "baseline_E")
    for r in base_F:
        need(dot(r, x) >= rational(r["rhs"]), "baseline_F")
    need(all(dot(r, x) > rational(r["rhs"]) for r in ratio_rows), "baseline_strict_ratio")
    problem = {"schema": "hepta.continuous-policy-feasibility.matrix.v1", "input_zip_sha256": ZIP_SHA,
               "variables": mapping["variables"], "occupancy_nonnegative": True, "tau_is_free_real": True,
               "E": E, "F": base_F, "A": A, "ranges": ranges, "normalization": normalization,
               "layers": {"original_floor": [["0", "1"] for _ in A], "binary64_margin_counterpart": [r["margin_rhs"] for r in A]},
               "decimal_margin": pair(F(1, 10**10)), "binary64_margin": pair(delta),
               "margin_layer_is_exact_counterpart_not_actual_float_program": True,
               "actual_float_residual_error_bound": None, "shared115_feasibility": None,
               "conditional_prior": ["1", "1"], "original_global_prior": ["1", "8"],
               "global_common_slack_aggregation": "minimum of eight independent conditional-root optima; never average floors"}
    witness = {"schema": "hepta.continuous-policy-feasibility.baseline-witness.v1", "occupancy": [pair(v) for v in x],
               "original_kappa_feasible": True, "ratio21_strict": True, "actual_feature_rank": None,
               "tau_by_layer": {name: pair(min(sub(dot(r, x), rational(d)) for r, d in zip(A, rhs))) for name, rhs in problem["layers"].items()},
               "scientific_source_or_solver_executed": False}
    return problem, witness


def vector(values, length):
    need(type(values) is list and len(values) == length, "certificate_vector_length")
    return [rational(v) for v in values]


def verify_certificates(certificate, problem, witness, features):
    matrix_sha = hashlib.sha256(canonical(problem)).hexdigest()
    result = {"schema": "hepta.continuous-policy-feasibility.certificate-review.v1", "matrix_sha256": matrix_sha,
              "provided": certificate is not None, "layers": [], "baseline_target_span_obstruction": None,
              "shared115_floor_feasibility": None, "rank_computed": False, "LP_executed": False,
              "actual_float_gate_equivalence": None}
    if certificate is None:
        return result
    need(set(certificate) == {"schema", "matrix_sha256", "layers", "span"}, "certificate_fields")
    need(certificate["schema"] == "hepta.continuous-policy-feasibility.certificate.v1" and certificate["matrix_sha256"] == matrix_sha, "certificate_matrix_identity")
    need(type(certificate["layers"]) is list and len(certificate["layers"]) <= 2, "certificate_layer_count")
    used = set()
    for entry in certificate["layers"]:
        need(set(entry) == {"layer", "primal", "dual"}, "layer_fields")
        name = entry["layer"]
        need(name in problem["layers"] and name not in used, "unique_layer")
        used.add(name)
        d = [rational(v) for v in problem["layers"][name]]
        lower = upper = None
        record = {"layer": name, "primal": None, "dual": None, "outer_optimum": None,
                  "outer_gate_feasible": None, "outer_gate_infeasible": None}
        primal = entry["primal"]
        if primal is not None:
            need(set(primal) == {"occupancy", "tau"}, "primal_fields")
            u, tau = vector(primal["occupancy"], 360), rational(primal["tau"])
            need(all(v >= 0 for v in u), "primal_nonnegative")
            er = [sub(dot(r, u), rational(r["rhs"])) for r in problem["E"]]
            fr = [sub(dot(r, u), rational(r["rhs"])) for r in problem["F"]]
            ar = [sub(sub(dot(r, u), tau), rhs) for r, rhs in zip(problem["A"], d)]
            need(all(v == 0 for v in er) and all(v >= 0 for v in fr + ar), "complete_primal_feasibility")
            lower = tau
            record["primal"] = {"tau": pair(tau), "E_residuals": [pair(v) for v in er],
                                "F_slacks": [pair(v) for v in fr], "A_slacks": [pair(v) for v in ar]}
            record["outer_gate_feasible"] = True if tau >= 0 else None
        dual = entry["dual"]
        if dual is not None:
            need(set(dual) == {"y", "z", "lambda"}, "dual_fields")
            y, z, lam = vector(dual["y"], 232), vector(dual["z"], 1832), vector(dual["lambda"], 24)
            need(all(v >= 0 for v in z + lam) and total(lam) == 1, "dual_sign_and_tau_column")
            columns = [F(0)] * 360
            for rows, weights, positive in ((problem["E"], y, True), (problem["F"], z, False), (problem["A"], lam, False)):
                for r, weight in zip(rows, weights):
                    for j, coefficient in terms(r).items():
                        contribution = mul(weight, coefficient)
                        columns[j] = add(columns[j], contribution) if positive else sub(columns[j], contribution)
            need(all(v >= 0 for v in columns), "all_360_dual_columns")
            by = total(mul(v, rational(r["rhs"])) for v, r in zip(y, problem["E"]))
            fz = total(mul(v, rational(r["rhs"])) for v, r in zip(z, problem["F"]))
            dl = total(mul(v, rhs) for v, rhs in zip(lam, d))
            upper = sub(sub(by, fz), dl)
            need(upper >= rational(witness["tau_by_layer"][name]), "dual_contains_known_baseline")
            record["dual"] = {"upper": pair(upper), "b_y": pair(by), "f_z": pair(fz), "d_lambda": pair(dl),
                              "column_slacks": [pair(v) for v in columns]}
            record["outer_gate_infeasible"] = True if upper < 0 else None
        if lower is not None and upper is not None:
            need(lower <= upper, "primal_dual_order")
            if lower == upper:
                record["outer_optimum"] = pair(lower)
                record["outer_gate_feasible"] = lower >= 0
                record["outer_gate_infeasible"] = lower < 0
        result["layers"].append(record)
    span = certificate["span"]
    if span is not None:
        need(set(span) == {"coefficients", "equal_groups", "different_group"}, "span_fields")
        group_ids = features["equal_target_groups"]
        special_id = features["different_target_group"]
        need(span["equal_groups"] == group_ids and span["different_group"] == special_id and len(group_ids) == 39, "span_group_identity")
        weights = vector(span["coefficients"], 39)
        groups = features["groups"]
        special = groups[special_id]
        need(rational(special["p_table"][1]) != rational(special["p_table"][2]), "special_unequal_p")
        need(all(rational(groups[i]["p_table"][1]) == rational(groups[i]["p_table"][2]) for i in group_ids), "equal_p_groups")
        residuals = [sub(total(mul(a, rational(groups[i]["reduced_feature18"][j])) for a, i in zip(weights, group_ids)),
                         rational(special["reduced_feature18"][j])) for j in range(18)]
        need(all(v == 0 for v in residuals), "exact_span_identity")
        result["baseline_target_span_obstruction"] = {"proved": True, "residuals": [pair(v) for v in residuals],
            "scope": "Only this baseline continuous target table is excluded from a shared affine/tanh head; existence of another table meeting the original floors remains unknown."}
    return result


def publish(directory, name, value, cap=2 * 1024 * 1024):
    global PUBLICATION_UNSEALED
    budget()
    need(not PUBLICATION_UNSEALED, "unsealed_publication_prefix")
    raw = canonical(value)
    if len(raw) > cap or sum(x["bytes"] for x in PUBLICATIONS) + len(raw) > MAX_OUTPUT:
        raise Limited("publication_bytes")
    path = directory / name
    PUBLICATION_UNSEALED = True
    with path.open("xb") as stream:
        written = stream.write(raw)
        if written != len(raw):
            raise Limited("partial_publication")
        stream.flush()
        os.fsync(stream.fileno())
    check = path.read_bytes()
    need(check == raw, "publication_readback")
    PUBLICATIONS.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                         "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()})
    PUBLICATION_UNSEALED = False


def main():
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(Limited("alarm")))
    signal.alarm(28)
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024 * 1024, 2 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    directory = None
    owns_directory = False
    status, reason = "UNKNOWN", None
    exit_code = 1
    try:
        request_raw = sys.stdin.buffer.read(65537)
        need(len(request_raw) <= 65536, "request_size")
        request = json_read(request_raw)
        need(set(request) == {"schema", "source", "zip", "audit", "features", "certificate", "output"}, "request_fields")
        need(request["schema"] == SCHEMA and request["source"]["path"] == str(Path(__file__).resolve()), "source_request_identity")
        read_pin(request["source"], 128 * 1024)
        paths = [request[k]["path"] for k in ("source", "zip", "audit", "features")]
        if request["certificate"] is not None:
            paths.append(request["certificate"]["path"])
        need(len(set(paths)) == len(paths), "distinct_input_paths")
        zip_bytes = read_pin(request["zip"], 4 * 1024 * 1024)
        audit = json_read(read_pin(request["audit"], 128 * 1024))
        features = json_read(read_pin(request["features"], 256 * 1024))
        certificate = None if request["certificate"] is None else json_read(read_pin(request["certificate"], 1024 * 1024))
        need(sum(p["bytes"] for p in INPUT_PINS) <= 6 * 1024 * 1024, "total_inputs")
        directory = Path(request["output"])
        need(directory.is_absolute() and not directory.exists(), "new_absolute_output")
        directory.mkdir(mode=0o700)
        owns_directory = True
        contract, mapping, trees = unpack(zip_bytes)
        problem, witness = build(contract, mapping, trees, audit, features)
        review = verify_certificates(certificate, problem, witness, features)
        publish(directory, "MATRICES.json", problem)
        publish(directory, "BASELINE_WITNESS.json", witness)
        publish(directory, "FEATURE_CONDITIONS.json", features)
        publish(directory, "CERTIFICATE_REVIEW.json", review)
        for pin in list(INPUT_PINS):
            path = Path(pin["path"])
            need(path.is_file() and path.stat().st_size == pin["bytes"] and hashlib.sha256(path.read_bytes()).hexdigest() == pin["sha256"], "input_after_hash")
        status = "MATRIX_AND_SAVED_WITNESS_VERIFIED" if certificate is None else "SUPPLIED_EXACT_CERTIFICATES_VERIFIED"
        exit_code = 0
    except Limited as exc:
        status, reason = "UNKNOWN_RESOURCE_LIMIT", str(exc)
    except Rejected as exc:
        status, reason = "REJECTED_INPUT_OR_CERTIFICATE", str(exc)
    except MemoryError:
        status, reason = "UNKNOWN_RESOURCE_LIMIT", "MemoryError"
    except OSError as exc:
        status, reason = "UNKNOWN_IO_OR_PUBLICATION", type(exc).__name__ + ":" + str(exc.errno)
    except Exception as exc:
        status, reason = "UNKNOWN_IMPLEMENTATION", type(exc).__name__ + ":" + str(exc)
    try:
        if directory is None or not owns_directory or PUBLICATION_UNSEALED:
            raise Limited("no_output_directory")
        receipt = {"schema": "hepta.continuous-policy-feasibility.receipt.v1", "status": status, "reason": reason,
                   "complete": exit_code == 0, "counts": dict(COUNTS), "input_pins": INPUT_PINS,
                   "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - BEGIN,
                   "model_calls": 0, "LP_calls": 0, "rank_calls": 0, "exp_calls": 0, "log_calls": 0,
                   "fraction_counter_scope": "checked arithmetic wrappers; not comparisons, constructors or JSON work",
                   "shared115_actual_feasibility": None, "cgroup_enforced": False}
        publish(directory, "RECEIPT.json", receipt, 128 * 1024)
        publish(directory, "MANIFEST.json", {"schema": "hepta.continuous-policy-feasibility.manifest.v1",
                    "files": list(PUBLICATIONS), "manifest_excludes_itself": True,
                    "normal_exit0_and_full_manifest_required": True}, 128 * 1024)
        publication_complete = True
    except Exception:
        publication_complete = False
        status, exit_code = "UNKNOWN_PUBLICATION_PREFIX", 1
    signal.alarm(0)
    print(json.dumps({"status": status, "publication_complete": publication_complete,
                      "files": len(PUBLICATIONS), "bytes": sum(p["bytes"] for p in PUBLICATIONS), "exit_code": exit_code}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
