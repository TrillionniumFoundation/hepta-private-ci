"""Check saved training tensors and rational arithmetic without executing models."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import collections
from fractions import Fraction as Q
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import sys
import time
import traceback

resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("saved_tensor_reader", HERE / "saved_tensor_reader.py")
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
np = reader.np
OUT = HERE / "actual_v1"
OWNED = False
START = time.monotonic()
S = {"schema": "hepta.r378.independent-saved-training-verification.v1", "passed": False,
     "checks": 0, "tensor_files_read": 0, "tensor_byte_comparisons": 0,
     "dot_pair_inspections": 0, "nonzero_integer_products": 0, "exact_dot_calls": 0,
     "maximum_dot_fraction_bits": 0, "saved_risk_nodes_verified": 0,
     "saved_risk_leaves_verified": 0, "saved_forward_records_verified": 0,
     "new_model_forwards": 0, "new_model_backwards": 0, "new_risk_optimizer_calls": 0,
     "new_H_inverse_calls": 0, "new_integer_sqrt_calls": 0, "first_error": None,
     "cleanup_errors": [], "output_error": None}


def check(ok, reason):
    S["checks"] += 1
    if not ok:
        raise ValueError(reason)


def fraction(value):
    check(isinstance(value, list) and len(value) == 2, "rational pair")
    return Q(int(value[0]), int(value[1]))


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def equal_tensors(a, b, label):
    S["tensor_byte_comparisons"] += 1
    check(a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes(), label)


def equal_maps(a, b, label):
    check(set(a) == set(b), label + " tensor names")
    for name in a:
        equal_tensors(a[name], b[name], label + ": " + name)


def group(name):
    modality, suffix = name.split(".", 1)
    check(modality in ("image", "speech"), "known modality")
    part = "input_encoder" if suffix.startswith("stem.input_projection.") else (
        "output_decoder" if suffix.startswith("decoder.") else "recurrent_body")
    return modality + "." + part


def exact_dot(a, b):
    check(a.shape == b.shape and a.dtype == b.dtype == np.dtype("<f8"), "dot layout")
    x, y = a.reshape(-1), b.reshape(-1)
    S["dot_pair_inspections"] += x.size
    check(S["dot_pair_inspections"] <= 30000000, "dot inspection cap")
    used = (x != 0) & (y != 0)
    xbits, ybits = x.view("<u8")[used].tolist(), y.view("<u8")[used].tolist()
    S["nonzero_integer_products"] += len(xbits)
    check(S["nonzero_integer_products"] <= 20000000, "integer multiplication cap")
    bins = collections.defaultdict(int)
    for left, right in zip(xbits, ybits):
        el, er = (left >> 52) & 2047, (right >> 52) & 2047
        ml, mr = left & ((1 << 52) - 1), right & ((1 << 52) - 1)
        if el:
            ml += 1 << 52
        if er:
            mr += 1 << 52
        power = (el - 1075 if el else -1074) + (er - 1075 if er else -1074)
        product = ml * mr
        bins[power] += -product if ((left ^ right) >> 63) else product
    if not bins:
        value = Q(0)
    else:
        exponent = min(bins)
        integer = sum(coefficient << (power - exponent) for power, coefficient in bins.items())
        value = Q(integer << exponent) if exponent >= 0 else Q(integer, 1 << -exponent)
    S["exact_dot_calls"] += 1
    S["maximum_dot_fraction_bits"] = max(S["maximum_dot_fraction_bits"],
        abs(value.numerator).bit_length(), value.denominator.bit_length())
    check(S["maximum_dot_fraction_bits"] <= 1024 and time.monotonic() - START < 110, "arithmetic cap")
    return value


def map_dot(a, b, multipliers=None):
    total = Q(0)
    for name in sorted(set(a) & set(b)):
        value = exact_dot(a[name], b[name])
        total += value if multipliers is None else value * Q.from_float(multipliers[group(name)])
    return total


def state_values(obj):
    values = {}
    check(set(obj["models"]) == {"image", "speech"} and obj["complete_full_state"], "full two-model state")
    for modality, model in obj["models"].items():
        check(model["head"] is None, "original architecture has no added context head")
        values.update({modality + "." + name: value for name, value in model["model"].items()})
    identities = {name: reader.tensor_identity(value) for name, value in values.items()}
    check(identities == obj["parameter_buffer_identities"], "full state tensor identities")
    raw = json.dumps(identities, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    check(hashlib.sha256(raw).hexdigest() == obj["value_identity_sha256"], "full state value identity")
    return values


def verify_nodes(rows):
    verified = {}
    for row in rows:
        check(row["label"] not in verified, "unique saved risk label")
        profile = row["original_profile"]
        check(profile["beta"] in (0.0, 0.1) and profile == dict(beta=profile["beta"],
              bound=4.0, delta=1.0, lam=0.005, rate_bound=0.02, rho=0.02), "fixed original risk profile")
        check(tuple(map(fraction, row["support_box"])) == (Q(-9, 4), Q(-1, 4)), "fixed original risk support")
        values = [Q.from_float(v) for v in row["machine_continuation"]]
        p, beta = fraction(row["probability_per_atom"]), Q.from_float(row["original_profile"]["beta"])
        check(all(Q(-9, 4) <= v <= Q(-1, 4) for v in values), "every original risk leaf in support")
        check(fraction(row["box_uniform_density_lower"]) == 1 - 2 * beta, "uniform box density lower bound")
        check(p * len(values) == 1, "uniform complete saved law")
        mean = sum(values, Q(0)) * p
        variance = sum(((v - mean) ** 2 for v in values), Q(0)) * p
        check(mean == fraction(row["exact_mean"]) and variance == fraction(row["exact_variance"]), "saved moments")
        tensor = np.asarray(row["machine_continuation"], dtype="<f8")
        check(reader.tensor_identity(tensor) == row["continuation_identity"], "continuation bytes")
        if beta:
            lo, hi = map(fraction, row["sqrt_interval"])
            check(0 < lo <= hi and lo * lo <= 1 + variance <= hi * hi, "saved sqrt squares")
            check(hi - lo <= Q(1, 1 << 128), "saved sqrt precision")
            f_bounds = (mean - beta * (hi - 1), mean - beta * (lo - 1))
        else:
            check(row["sqrt_interval"] is None, "zero-beta bracket omission")
            lo = hi = Q(1)
            f_bounds = (mean, mean)
        check(tuple(map(fraction, row["original_F_interval"])) == f_bounds, "signed F enclosure")
        density_sum_lo = density_sum_hi = Q(0)
        check(len(row["density_intervals"]) == len(row["probability_intervals"]) == len(values), "all density leaves")
        for value, density, probability in zip(values, row["density_intervals"], row["probability_intervals"]):
            expected = sorted((1 - beta * (value - mean) / lo, 1 - beta * (value - mean) / hi))
            check(list(map(fraction, density)) == expected and expected[0] >= 0, "nonnegative saved density")
            check(list(map(fraction, probability)) == [p * v for v in expected], "saved probability interval")
            density_sum_lo += p * expected[0]
            density_sum_hi += p * expected[1]
        check(tuple(map(fraction, row["normalization"]["sum_q_enclosure"])) == (density_sum_lo, density_sum_hi), "probability sum enclosure")
        check(fraction(row["normalization"]["exact_sum_q"]) == 1 and
              sum((p * (v - mean) for v in values), Q(0)) == 0, "exact normalization identity")
        verified[row["label"]] = f_bounds
        S["saved_risk_nodes_verified"] += 1
        S["saved_risk_leaves_verified"] += len(values)
    return verified


def verify_forward_leaves(forward):
    leaves = []
    for kind, scale in (("image", 1.0), ("speech", 0.5)):
        losses = np.asarray(forward[kind]["per_example_mse"], dtype="<f8")
        check(losses.shape == (64,) and np.isfinite(losses).all() and (losses >= 0).all(),
              "same sixty-four finite nonnegative quality leaves")
        leaves.extend(np.subtract(-0.25, np.multiply(scale, losses)).tolist())
    equal_tensors(np.asarray(leaves, dtype="<f8"), np.asarray(forward["continuation"], dtype="<f8"),
                  "saved quality leaves produce the same risk continuation")


def verify_strata(strata_doc, baselines):
    rows, keys = strata_doc["rows"], strata_doc["ordered_keys"]
    expected_keys = ["image.train.row." + str(i) for i in range(64)] + [
        "speech.train.row." + str(block * 64 + i) for block in range(4) for i in range(16)]
    check(keys == expected_keys, "original complete ordered train sample keys")
    raw = dict(strata_doc)
    digest = raw.pop("content_sha256")
    check(hashlib.sha256(json.dumps(raw, sort_keys=True, separators=(",", ":"),
          allow_nan=False).encode()).hexdigest() == digest, "complete strata content digest")
    check(strata_doc["fixed_before_model_training"] and not strata_doc["test_used"]
          and not strata_doc["validation_used"] and strata_doc["task_mixture"]
          and not strata_doc["same_event_joint_multimodal_law"], "train-only task mixture scope")
    check(fraction(strata_doc["image_probability"]) == fraction(strata_doc["speech_probability"]) == Q(1, 2),
          "fixed two-task probabilities")
    check(baselines["fitted_from_split"] == "train" and baselines["neural_calls"] == 0, "fixed baseline source")
    matches = [r for r in baselines["rows"] if r["name"] == "mean_image_silence"]
    check(len(matches) == 1 and matches[0]["split"] == "train", "unique train silence baseline")
    content = matches[0]["content"]
    verify_forward_leaves(content)
    losses = {k: list(map(Q.from_float, content[k]["per_example_mse"])) for k in ("image", "speech")}
    order = sorted(range(64), key=lambda i: (losses["speech"][i], keys[64 + i]))
    check(strata_doc["speech_rank_order"] == order and
          strata_doc["contains_zero_energy_training_row"] == any(x == 0 for x in losses["speech"]), "exact speech energy order")
    check([r["name"] for r in rows] == ["image_all64"] + ["speech_energy_q" + str(i) for i in range(4)],
          "fixed five strata")
    for i, row in enumerate(rows):
        kind, indices = ("image", list(range(64))) if i == 0 else ("speech", order[(i - 1) * 16:i * 16])
        check(row["kind"] == kind and row["indices"] == indices and row["denominator"] == len(indices), "exact stratum membership")
        check(row["keys"] == [keys[(0 if kind == "image" else 64) + k] for k in indices], "stratum original key binding")
        values = [losses[kind][k] for k in indices]
        check(fraction(row["baseline_mean"]) == sum(values, Q(0)) / len(values)
              and fraction(row["minimum_baseline_leaf"]) == min(values)
              and fraction(row["maximum_baseline_leaf"]) == max(values), "original exact baseline means and range")
    check(sorted(k for row in rows[1:] for k in row["indices"]) == list(range(64)), "disjoint exhaustive speech strata")
    backwards = 16 + 8 + sum(any(start <= k < start + 8 for k in row["indices"])
                           for row in rows[1:] for start in range(0, 64, 8))
    check(backwards == strata_doc["expected_backward_per_arm"] == 46, "stratum chunk backward coverage")
    return rows


def run():
    global OWNED
    OUT.mkdir(mode=0o700, exist_ok=False)
    OWNED = True
    S["sources_before"] = {n: reader.identity((HERE / n).read_bytes()) for n in
                           ("saved_tensor_reader.py", "verify_saved_training.py")}
    with reader.open_original() as archive:
        names = archive.namelist()
        index = json.loads(archive.read("ARCHIVE_INDEX.json"))
        check(len(names) == 141 and len(index["members"]) == 140, "complete original member count")
        check(set(names) == {r["name"] for r in index["members"]} | {"ARCHIVE_INDEX.json"}, "complete original member menu")
        for row in index["members"]:
            check(reader.identity(archive.read(row["name"])) == {"bytes": row["bytes"], "sha256": row["sha256"]}, "original member pin")
        def document(name):
            return json.loads(archive.read("science/" + name))
        def pin_reference(ref):
            check(reader.identity(archive.read("science/" + ref["file"])) ==
                  {"bytes": ref["bytes"], "sha256": ref["sha256"]}, "reference full bytes: " + ref["file"])
        objects = {}
        for name in names:
            if name.endswith(".pt"):
                objects[name] = reader.read_tensor_artifact(archive.read(name))[0]
                S["tensor_files_read"] += 1
        check(S["tensor_files_read"] == 34, "complete saved tensor set")
        nodes = [json.loads(line) for line in archive.read("science/RISK_CERTIFICATES.jsonl").splitlines()]
        check(len(nodes) == 21 and [r["index"] for r in nodes] == list(range(21)), "saved node menu")
        f_bounds = verify_nodes(nodes)
        events = [json.loads(line) for line in archive.read("science/EVENTS.000.jsonl").splitlines()]
        forward_rows = [r["payload"] for r in events if r["phase"] == "full_distribution.forward_complete"]
        forwards = {r["label"]: r for r in forward_rows}
        check(len(forwards) == len(forward_rows) == 14, "fourteen unique saved full distributions")
        for forward in forward_rows:
            verify_forward_leaves(forward)
        cotangent_rows = [r["payload"] for r in events if r["phase"] == "scalar.global_cotangents"]
        cotangents = {r["label"]: r for r in cotangent_rows}
        check(len(cotangents) == len(cotangent_rows) == 2, "two unique saved cotangent laws")
        strata = verify_strata(document("TRAINING_STRATA.json"), document("BASELINES.json"))
        arms = ("stratified_global_only", "stratified_stratified_qp")
        retained = {}
        for arm in arms:
            record = document("ARM." + arm + ".json")
            detail = document("DIRECTION." + arm + ".g000.json")
            gradients = document("GRADIENTS." + arm + ".g000.json")
            prefix = "science/private/"
            initial_obj = objects[prefix + "STATE." + arm + ".g000.initial.pt"]
            initial = state_values(initial_obj)
            u_obj = objects[prefix + "GRADIENT_U." + arm + ".g000.pt"]
            u = u_obj["gradient_u"]
            f_obj = objects[prefix + "GRADIENT_F." + arm + ".g000.pt"]
            f = f_obj["gradient_f"]
            d_obj = objects[prefix + "DIRECTION." + arm + ".g000.pt"]
            d = d_obj["direction"]
            h_objs = [objects[prefix + "GRADIENT_H." + arm + ".g000.s%d.pt" % i] for i in range(5)]
            hs = [obj["gradient_h"] for obj in h_objs]
            check(detail["gradient_point"] == gradients["gradient_point"] == record["gradient_point"], "same recorded gradient point")
            check(gradients["gradient_point"]["file"] == "GRADIENT_POINT." + arm + ".g000.json", "actual arm gradient-point file")
            for obj in [u_obj, f_obj, d_obj, *h_objs]:
                check(obj["gradient_point"] == gradients["gradient_point"], "saved tensor actual gradient point")
            for obj in [u_obj, *h_objs]:
                check(obj["actual_fence_generation"] == initial_obj["actual_fence_generation"], "saved gradient initial fence")
                for key in ("arm", "logical_generation", "complete", "actual_counts", "per_stratum_covered_indices", "law_digest"):
                    check(obj[key] == gradients[key], "complete gradient metadata: " + key)
            check(gradients["complete"] and gradients["arm"] == arm and gradients["logical_generation"] == 0,
                  "complete original gradient generation")
            check(gradients["actual_counts"] == dict(global_backwards=16, replay_predictions=16, stratum_backwards=30),
                  "actual complete gradient replay counts")
            for actual, stratum in zip(gradients["per_stratum_covered_indices"], strata):
                check(sorted(actual) == sorted(stratum["indices"]) and len(actual) == stratum["denominator"], "gradient stratum coverage")
            check(len(gradients["per_stratum_covered_indices"]) == 5, "all five gradient strata covered")
            check(gradients["law_digest"] == cotangents[arm + ".g000.incumbent"]["law_digest"], "gradient law to saved cotangent event")
            check(f_obj["denominator"] == record["update"]["old_value"]["denominator"], "old saved H denominator")
            for ref in [detail["actual_direction_file"], detail["gradient_f_file"], detail["gradient_point"],
                        gradients["files"]["global_u"], *gradients["files"]["strata"],
                        record["initial_current"], record["gradient_point"], record["update"]["current_binding"]]:
                pin_reference(ref)
            for values, identities in [(u, gradients["global_u_identities"]), (f, detail["gradient_f_identities"]),
                                       (d, detail["actual_direction_identities"]), *zip(hs, gradients["stratum_gradient_identities"])]:
                check({n: reader.tensor_identity(t) for n, t in values.items()} == identities, "gradient/direction tensor identities")
            check(set(u) == set(f) == set(d) and len(d) == 36, "same active tensors")
            for name in d:
                check(name in initial and initial[name].shape == u[name].shape == f[name].shape == d[name].shape,
                      "active tensor same full-state shape")
            for obj, values, stratum in zip(h_objs, hs, strata):
                check(obj["stratum"] == stratum and set(values) == {n for n in d if n.startswith(stratum["kind"] + ".")},
                      "exact stratum active tensor names")
                check(all(values[n].shape == d[n].shape for n in values), "stratum tensor shapes")
            check(sum(t.size for t in d.values()) == 349392 and len(initial) == 44, "complete parameter counts")
            p = detail["positive_P"]
            check(d_obj["P"] == p and all(math.isfinite(v) and v > 0 for v in p.values()), "positive saved preconditioner")
            for name in d:
                equal_tensors(np.multiply(u[name], f_obj["denominator"]), f[name], "actual gF materialization")
                equal_tensors(np.multiply(f[name], p[group(name)]), d[name], "empty-active QP direction materialization")
            for label, row in detail["groups"].items():
                check(fraction(row["exact_lift_multiplier"]) == Q.from_float(p[label]), "exact diagonal P lift")
            for role in ("CURRENT", "GRADIENT_POINT"):
                binding = document(role + "." + arm + ".g000.json")
                pin_reference(binding["full_state"])
                check(binding["full_state"]["file"] == "private/STATE." + arm + ".g000.initial.pt", "initial binding points to actual full state")
                check(binding["parameter_buffer_identities"] == initial_obj["parameter_buffer_identities"]
                      and binding["value_identity_sha256"] == initial_obj["value_identity_sha256"], "initial immutable role")
                check(binding["actual_fence_generation"] == initial_obj["actual_fence_generation"]
                      and binding["logical_generation"] == 0 and binding["role"] == role, "initial role identity")
            incumbent = forwards[arm + ".g000.first"]
            incumbent_node = next(row for row in nodes if row["label"] == arm + ".g000.incumbent")
            check(incumbent["generation"] == initial_obj["actual_fence_generation"], "incumbent forward initial state")
            check(incumbent["continuation"] == incumbent_node["machine_continuation"], "incumbent forward to risk leaves")
            equal_tensors(np.asarray(incumbent["continuation"], dtype="<f8"), u_obj["continuation"], "gradient continuation at incumbent")
            S["saved_forward_records_verified"] += 1
            accepted = []
            for j, trial in enumerate(record["update"]["trials"]):
                check(trial["trial"] == j and trial["eta"] == 2.0 ** (-6 - j), "frozen six-step menu")
                pin_reference(trial["candidate_full_state"])
                candidate_obj = objects["science/" + trial["candidate_full_state"]["file"]]
                candidate = state_values(candidate_obj)
                check(set(candidate) == set(initial), "candidate complete names")
                for name in initial:
                    expected = np.add(initial[name], np.multiply(trial["eta"], d[name])) if name in d else initial[name]
                    equal_tensors(expected, candidate[name], "actual retained candidate: " + name)
                forward = forwards[arm + ".g000.trial." + str(j)]
                node = next(r for r in nodes if r["label"] == forward["label"])
                check(forward["continuation"] == node["machine_continuation"], "forward to risk leaves")
                check(forward["generation"] == candidate_obj["actual_fence_generation"], "forward to candidate state")
                S["saved_forward_records_verified"] += 1
                old_bounds, new_bounds = f_bounds[arm + ".g000.incumbent"], f_bounds[forward["label"]]
                gain = (new_bounds[0] - old_bounds[1], new_bounds[1] - old_bounds[0])
                check(tuple(map(fraction, trial["F_gain_interval"])) == gain, "exact saved F gain")
                required = Q.from_float(1e-4) * Q.from_float(trial["eta"]) * Q.from_float(detail["machine_armijo_slope"]) + Q.from_float(8e-12)
                check(fraction(trial["required_F_gain"]) == required, "exact Armijo threshold")
                relative, absolute = [], []
                for i, stratum in enumerate(strata):
                    old_losses = incumbent[stratum["kind"]]["per_example_mse"]
                    new_losses = forward[stratum["kind"]]["per_example_mse"]
                    old_mean = sum((Q.from_float(old_losses[k]) for k in stratum["indices"]), Q(0)) / stratum["denominator"]
                    new_mean = sum((Q.from_float(new_losses[k]) for k in stratum["indices"]), Q(0)) / stratum["denominator"]
                    baseline = fraction(stratum["baseline_mean"])
                    check(old_mean == fraction(trial["stratum_old_means"][i]) and new_mean == fraction(trial["stratum_candidate_means"][i]), "exact stratum mean")
                    relative.append(new_mean <= old_mean)
                    absolute.append(new_mean <= baseline)
                global_ok = gain[0] >= required
                stratified_ok = global_ok and all(relative) and all(absolute)
                check(trial["stratum_relative_nonregression"] == relative and trial["stratum_baseline_feasible"] == absolute, "saved stratum decisions")
                check(trial["global_NDU_gate"] == global_ok and trial["stratified_rule_accepted"] == stratified_ok, "saved acceptance rules")
                chosen_rule = global_ok if arm == arms[0] else stratified_ok
                check(trial["accepted"] == chosen_rule, "actual arm acceptance")
                if chosen_rule:
                    accepted.append(j)
            chosen = record["update"]["chosen_trial"]
            check(len(record["update"]["trials"]) == 6 and chosen == min(accepted) == 1, "first accepted candidate")
            current = document("CURRENT." + arm + ".g001.json")
            pin_reference(current["full_state"])
            check(current["full_state"] == record["update"]["trials"][chosen]["candidate_full_state"], "accepted original full state retained")
            check(current["parameter_buffer_identities"] == record["final_parameter_identities"], "final immutable binding")
            chosen_obj = objects["science/" + current["full_state"]["file"]]
            check(current["parameter_buffer_identities"] == chosen_obj["parameter_buffer_identities"]
                  and current["value_identity_sha256"] == chosen_obj["value_identity_sha256"]
                  and current["actual_fence_generation"] == chosen_obj["actual_fence_generation"], "accepted binding to actual chosen tensor values")
            check(current["logical_generation"] == 1 and current["role"] == "CURRENT", "accepted generation role")
            retained[arm] = {"initial": initial, "u": u, "f": f, "d": d, "hs": hs, "detail": detail,
                             "current": state_values(objects["science/" + current["full_state"]["file"]])}
        left, right = (retained[a] for a in arms)
        for name in ("initial", "u", "f", "d", "current"):
            equal_maps(left[name], right[name], "paired exact equality " + name)
        for i in range(5):
            equal_maps(left["hs"][i], right["hs"][i], "paired stratum gradients")
        check(left["detail"]["positive_P"] == right["detail"]["positive_P"], "paired P equality")
        detail, p = right["detail"], right["detail"]["positive_P"]
        gram = [[Q(0) for _ in range(5)] for _ in range(5)]
        for i in range(5):
            for j in range(i, 5):
                gram[i][j] = gram[j][i] = map_dot(right["hs"][i], right["hs"][j], p)
        b = [map_dot(row, right["f"], p) for row in right["hs"]]
        check([[pair(x) for x in row] for row in gram] == detail["gram"] and [pair(x) for x in b] == detail["b"], "exact retained QP Gram and b")
        tau = fraction(detail["tau"])
        check(all(v + tau * gram[i][i] < 0 for i, v in enumerate(b)), "strict feasibility of unconstrained direction")
        check(all(fraction(v) == 0 for v in detail["multipliers_exact"]), "zero QP correction")
        ascent = map_dot(right["f"], right["d"])
        dots = [map_dot(h, right["d"]) for h in right["hs"]]
        check(ascent > 0 and all(v < 0 for v in dots), "actual ascent and every stratum descent")
        for arm in arms:
            check(fraction(retained[arm]["detail"]["actual_gF_dot_d"]) == ascent and
                  list(map(fraction, retained[arm]["detail"]["actual_h_dot_d"])) == dots, "exact actual recorded dots")
        S.update(exact_ascent=pair(ascent), exact_stratum_directional_derivatives=[pair(x) for x in dots],
                 actual_qp_active_set=[], paired_direction_bitwise_equal=True, paired_accepted_state_bitwise_equal=True,
                 candidate_states_verified=12, full_state_tensors=44, active_tensors=36, active_parameters=349392,
                 inactive_tensors_unchanged_per_candidate=8, chosen_trial_per_arm=1,
                 speech_upstream_gradient_all_zero=all(not np.any(t) for n,t in right["f"].items() if n.startswith("speech.stem.")),
                 all_model_upstream_gradients_zero=all(not np.any(t) for n,t in right["f"].items() if ".stem." in n),
                 gradient_scope="saved machine autograd; arithmetic is not an exact real neural derivative proof",
                 preconditioner_scope="saved strictly positive P; its norm/sqrt construction is not independently rerun",
                 scientific_scope="one retained train-only paired round; task mixture, not one-event joint generation",
                 H_inverse_interval_proof=False, future_generalization_or_QP_superiority_claim=False)
    S["passed"] = True


try:
    run()
except BaseException as error:
    S["first_error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
finally:
    if S.get("sources_before") is not None:
        try:
            S["sources_after"] = {n: reader.identity((HERE / n).read_bytes()) for n in S["sources_before"]}
            check(S["sources_after"] == S["sources_before"], "checker sources unchanged")
        except BaseException as error:
            S["passed"] = False
            S["cleanup_errors"].append({"phase":"sources_after", "type":type(error).__name__, "message":str(error)})
    S["wall_seconds"] = time.monotonic() - START
    data = (json.dumps(S, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if OWNED:
        fd = None
        try:
            fd = os.open(OUT / "RESULT.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            offset = 0
            while offset < len(data):
                written = os.write(fd, data[offset:])
                if written <= 0:
                    raise OSError("non-progressing result write")
                offset += written
            os.fsync(fd)
        except BaseException as error:
            S["output_error"] = {"phase":"write", "type":type(error).__name__, "message":str(error)}
            S["passed"] = False
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    S["cleanup_errors"].append({"phase":"result_close", "type":type(error).__name__, "message":str(error)})
                    S["passed"] = False
        if S["output_error"] is None and not S["cleanup_errors"]:
            try:
                if (OUT / "RESULT.json").read_bytes() != data:
                    raise ValueError("result full readback")
            except BaseException as error:
                S["output_error"] = {"phase":"readback", "type":type(error).__name__, "message":str(error)}
                S["passed"] = False
    if not OWNED or S["output_error"] is not None or S["cleanup_errors"]:
        data = (json.dumps(S, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    print(data.decode(), end="", flush=True)
sys.exit(0 if S["passed"] else 1)
