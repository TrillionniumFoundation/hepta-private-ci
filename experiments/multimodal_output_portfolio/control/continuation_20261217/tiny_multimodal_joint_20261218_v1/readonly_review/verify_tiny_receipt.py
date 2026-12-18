"""Bounded, read-only posthoc reception audit. Never imports or reruns the science."""
import argparse
import hashlib
import io
import itertools
import json
import math
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
import zipfile
from fractions import Fraction as F

HELPER_SHA = "f31d2671e9ab3ddc3dc7416915b0484df020fd6c39410cb1fbe588fac3585f27"
_helper_path = Path(__file__).with_name("tiny_media_readonly.py")
with _helper_path.open("rb") as _stream:
    _helper_raw = _stream.read(65537)
if len(_helper_raw) != 5026 or hashlib.sha256(_helper_raw).hexdigest() != HELPER_SHA:
    raise ValueError("fixed read-only helper identity")
_helper = {"__name__": "tiny_media_readonly", "__file__": str(_helper_path)}
exec(compile(_helper_raw, str(_helper_path), "exec"), _helper)
MODES, SUFFIXES, inspect_media = _helper["MODES"], _helper["SUFFIXES"], _helper["inspect_media"]

SCIENCE_SHA = "eed469698c80ae5beef2f4583de94e1b3fcde0168642bfffdacb5d3488eb047e"
REQUEST = "ndu-tiny-four-media-joint-20261218-v1"
ARTIFACTS = ("tiny_multimodal_bundle.zip", "tiny_multimodal_receipt.json")
N, PER_CELL, SEEDS = 65536, 1024, (28001, 28002, 28003, 28004)
LOW, HIGH, EPS = (F(5, 8), F(1, 4)), (F(3, 4), F(3, 4)), (F(1, 8), F(1, 16))
START = time.monotonic()
REPORT = {"schema": "hepta.tiny-reception-review.v1", "complete": False,
          "inputs": {}, "rounds": [], "science_executed": False, "rng_replayed": False,
          "complete_trajectory_order_reconstructed": False, "iid_established": False,
          "natural_model_accepted": False, "resource_enforcement_independently_established": False}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def tick():
    need(time.monotonic() - START < 15, "reader computation deadline")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def same(got, expected, why):
    need(canonical(got) == canonical(expected), why)


def integer(x, lower, upper, why):
    need(type(x) is int and lower <= x <= upper, why)
    return x


def hexhash(x):
    need(type(x) is str and len(x) == 64 and all(c in "0123456789abcdef" for c in x), "SHA256 text")
    return x


def enc(x):
    return [str(x.numerator), str(x.denominator)]


def floats(x):
    need(type(x) in (int, float) and math.isfinite(x), "finite numeric observation")
    return x


def json_bytes(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "duplicate JSON key")
            out[key] = value
        return out
    def bounded_int(s):
        need(len(s) <= 32, "JSON integer token size")
        return int(s)
    def bounded_float(s):
        need(len(s) <= 64, "JSON float token size")
        return floats(float(s))
    def constant(s):
        raise ValueError("nonfinite JSON constant: " + s)
    return json.loads(raw, object_pairs_hook=pairs, parse_int=bounded_int,
                      parse_float=bounded_float, parse_constant=constant)


def read_input(label, path, cap):
    p = Path(path)
    need(p.is_file() and not p.is_symlink() and p.stat().st_size <= cap, "input path/size: " + label)
    with p.open("rb") as stream:
        raw = stream.read(cap + 1)
    need(len(raw) <= cap, "input changed size: " + label)
    REPORT["inputs"][label] = {"path": str(p.resolve()), "bytes": len(raw), "sha256": sha(raw)}
    return raw


def zip_members(raw):
    names = {f"{bit}.{ext}" for bit in (0, 1) for ext in SUFFIXES}
    names |= {"media_manifest.json", "rounds.jsonl", "trained_model.json", "summary.json", "artifact_manifest.json"}
    with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
        entries = archive.infolist()
        need(len(entries) == 13 and {x.filename for x in entries} == names, "exact ZIP namespace")
        for x in entries:
            need(not x.is_dir() and not x.flag_bits & 1 and x.compress_type == zipfile.ZIP_STORED,
                 "stored unencrypted ZIP member")
            need(stat.S_IFMT(x.external_attr >> 16) == stat.S_IFREG and 0 <= x.file_size <= 262144 and x.compress_size == x.file_size,
                 "ZIP regular file/size")
        members = {x.filename: archive.read(x) for x in entries}
    inventory = json_bytes(members["artifact_manifest.json"])
    need(set(inventory) == names - {"artifact_manifest.json"}, "inventory namespace")
    total = 0
    for name, item in inventory.items():
        same(item, {"bytes": len(members[name]), "sha256": sha(members[name])}, "inventory bytes: " + name)
        total += len(members[name])
    need(total <= 786432, "original aggregate cap")
    REPORT["zip"] = {"members": len(members), "original_bytes_excluding_inventory": total,
                     "member_hashes": {name: sha(data) for name, data in members.items()}}
    return members


def raw_law(params):
    # Independent eight-path polynomial integration; no sampling or science import.
    w, p = params
    z, gw, gp = F(0), F(0), F(0)
    for m1, b, m2 in itertools.product((0, 1), repeat=3):
        k, weight = m1 + m2, F(1, 2 ** (m1 + int(b == m2)))
        generative = (w * w, w * (1 - w), (1 - w) * (1 - w))[2 - k]
        derivative = (-2 * (1 - w), 1 - 2 * w, 2 * w)[k]
        policy = p if b else 1 - p
        z += weight * generative * policy
        gw += weight * derivative * policy
        gp += weight * generative * (1 if b else -1)
    return z, (gw, gp)


def rng_metadata(record):
    need(record["public_api"] == "Random.randrange" and record["internal_words"] is None, "RNG scope")
    state = record["state"]
    need(type(state) is list and len(state) == 3 and state[2] is None, "MT state shape/version")
    integer(state[0], 3, 3, "MT state version")
    need(type(state[1]) is list and len(state[1]) == 625, "MT state length")
    for word in state[1][:-1]:
        integer(word, 0, 2 ** 32 - 1, "MT word")
    integer(state[1][-1], 0, 624, "MT index")
    need(record["state_sha256"] == sha(canonical(state)), "saved RNG state digest")


def codec_metadata(record, generated, contexts, volume):
    for key in ("emit_calls", "decode_calls"):
        same(record[key], generated, "codec call count")
    for key in ("emitted_bytes", "received_bytes"):
        same(record[key], volume, "codec count-derived byte volume")
    same(record["context_decode_calls"], contexts, "context decode count")
    same(record["per_path_full_format_parser_calls"], 0, "memoized decoder scope")
    same(record["finite_originals_fully_parsed"], 8, "finite original count")
    same(record["all_path_payloads_individually_archived"], False, "trajectory archival scope")
    need(hexhash(record["sent_stream_sha256"]) == hexhash(record["received_stream_sha256"]), "reported send/receive stream equality")


def cell_counts(cells, media):
    need(type(cells) is list and len(cells) == 64, "64 fixed cells")
    total, volume = [0] * 8, 0
    for index, cell in enumerate(cells):
        bits = [(index // 4 >> shift) & 1 for shift in (3, 2, 1, 0)]
        first, target = index % 4, sum(bits) % 2
        pair = [MODES[first], MODES[(first + 1) % 4]]
        for key, expected in (("input_bits", bits), ("decoded_bits", bits), ("modal_pair", pair),
                              ("command1", target), ("external_target", target)):
            same(cell[key], expected, "cell label/order")
        counts = cell["counts_m1_b_m2"]
        need(type(counts) is list and len(counts) == 8, "eight pattern counts")
        for j, (m1, b, m2) in enumerate(itertools.product((0, 1), repeat=3)):
            count = integer(counts[j], 0, PER_CELL, "cell count")
            total[j] += count
            y1 = target if m1 else 1 - target
            c2 = 1 - y1 if b else y1
            y2 = c2 if m2 else 1 - c2
            volume += count * (media[(pair[0], y1)]["bytes"] + media[(pair[1], y2)]["bytes"])
        need(sum(counts) == PER_CELL, "1024 paths per cell")
        first_path = cell["first_path"]
        y1, b, y2 = [integer(first_path[k], 0, 1, "first-path bit") for k in ("y1", "b", "y2")]
        c2 = 1 - y1 if b else y1
        pattern = 4 * int(y1 == target) + 2 * b + int(y2 == c2)
        need(counts[pattern] > 0, "first path represented in aggregate")
        same(first_path, {"command1": target, "y1": y1, "b": b, "command2": c2, "y2": y2,
                         "reward": int(y1 == target) + int(y2 != y1),
                         "payload1_sha256": media[(pair[0], y1)]["sha256"],
                         "payload2_sha256": media[(pair[1], y2)]["sha256"]}, "first-path byte identities")
    need(sum(total) == N, "65536 paths per round")
    return total, volume


def round_arithmetic(params, counts):
    w, p = params
    mass, k_mass, b_mass = F(0), F(0), F(0)
    table = []
    for i, (m1, b, m2) in enumerate(itertools.product((0, 1), repeat=3)):
        reward, k = m1 + int(b == m2), m1 + m2
        weight = F(1, 2 ** reward)
        weighted = F(counts[i], N) * weight
        mass, k_mass, b_mass = mass + weighted, k_mass + k * weighted, b_mass + b * weighted
        scores = (weight * (F(k) / w - F(2 - k) / (1 - w)),
                  weight * (F(b) / p - F(1 - b) / (1 - p)))
        need(abs(scores[0]) <= 8 and abs(scores[1]) <= 4, "pointwise score bounds")
        table.append({"m1_b_m2": [m1, b, m2], "reward": reward, "weight": enc(weight),
                      "weighted_scores": [enc(x) for x in scores]})
    estimate = ((k_mass - 2 * w * mass) / (w * (1 - w)), (b_mass - p * mass) / (p * (1 - p)))
    candidate = tuple(min(HIGH[j], max(LOW[j], params[j] - estimate[j])) for j in range(2))
    d = tuple(candidate[j] - params[j] for j in range(2))
    margin = -sum(estimate[j] * d[j] + EPS[j] * abs(d[j]) + d[j] ** 2 / 2 for j in range(2))
    accepted = margin > 0
    after = candidate if accepted else params
    need(all(max(x.numerator.bit_length(), x.denominator.bit_length()) <= 4096 for x in after), "parameter bit cap")
    before_z, truth = raw_law(params)
    after_z = raw_law(after)[0]
    errors = tuple(abs(estimate[j] - truth[j]) for j in range(2))
    event = all(errors[j] <= EPS[j] for j in range(2))
    gain = before_z - after_z
    proposal = {"before": [enc(x) for x in params], "total_counts": counts,
                "gradient_estimate": [enc(x) for x in estimate], "candidate": [enc(x) for x in candidate],
                "displacement": [enc(x) for x in d], "margin": enc(margin), "accepted": accepted,
                "committed": [enc(x) for x in after], "score_table": table}
    audit = {"used_for_selection": False, "analytic_gradient": [enc(x) for x in truth],
             "gradient_errors": [enc(x) for x in errors], "error_event": event,
             "partition_before": enc(before_z), "partition_after": enc(after_z), "actual_gain": enc(gain),
             "bound_implication": not event or not accepted or gain >= margin,
             "accepted_step_improved": not accepted or gain > 0,
             "same_batch_ungated_candidate_partition": enc(raw_law(candidate)[0]),
             "independent_ungated_training": False}
    return after, proposal, audit


def check_rounds(raw, summary, media):
    lines = raw.splitlines(keepends=True)
    need(len(lines) == 4 and len(raw) <= 262144 and all(x.endswith(b"\n") for x in lines), "four complete JSONL rounds")
    params, volume, previous_stream, completed = (F(5, 8), F(1, 2)), 0, sha(b""), []
    last_codec = None
    for index, line in enumerate(lines):
        tick()
        row = json_bytes(line)
        same(row["round"], index, "round index")
        same(row["seed"], SEEDS[index], "fixed seed metadata")
        same(row["before"], [enc(x) for x in params], "parameter chain")
        same(row["incomplete_path"], None, "no incomplete successful path")
        same(row["complete_paths"], N, "round path count")
        same(row["randrange_calls_returned"], 3 * N, "round RNG call count")
        same(row["selection_fixed"], True, "fixed selection flag")
        rng_metadata(row["rng_before"])
        rng_metadata(row["rng_after"])
        codec_metadata(row["codec_before"], 2 * index * N, 64 * (index + 1), volume)
        need(row["codec_before"]["sent_stream_sha256"] == previous_stream, "stream receipt chain")
        counts, addition = cell_counts(row["cells"], media)
        volume += addition
        codec_metadata(row["codec_after"], 2 * (index + 1) * N, 64 * (index + 1), volume)
        previous_stream = row["codec_after"]["sent_stream_sha256"]
        last_codec = row["codec_after"]
        after, proposal, audit = round_arithmetic(params, counts)
        same(row["proposal"], proposal, "all exact proposal fields")
        same(row["audit_after_selection"], audit, "independent polynomial audit")
        need(audit["bound_implication"], "claimed descent implication")
        completed.append({"round": index, "seed": SEEDS[index], "bytes": len(line), "sha256": sha(line),
                          "proposal": proposal, "audit_after_selection": audit})
        REPORT["rounds"].append({"round": index, "counts": counts, "before": [enc(x) for x in params],
                                 "after": [enc(x) for x in after], "accepted": proposal["accepted"],
                                 "margin": proposal["margin"], "error_event": audit["error_event"],
                                 "exact_gain": audit["actual_gain"], "line_sha256": sha(line)})
        params = after
    same(summary["completed_rounds"], completed, "summary/jsonl original copies")
    same(summary["codec_actual"], last_codec, "final codec receipt copy")
    same(summary["pending_round"], None, "successful report pending scope")
    same(summary["committed_parameters"], [enc(x) for x in params], "final parameters")
    REPORT["stream_scope"] = {"counts_and_byte_volumes_checked": True, "cumulative_receipt_chain_checked": True,
                              "full_stream_digest_recomputed_from_aggregate_counts": False,
                              "archived_first_paths_checked": 256, "emitted_bytes_from_counts": volume}
    return params, completed


def static_value(w, command):
    value = F(0)
    for y1, y2 in itertools.product((0, 1), repeat=2):
        probability = (w if y1 == 0 else 1 - w) * (w if y2 == command else 1 - w)
        value += probability * F(1, 2 ** (int(y1 == 0) + int(y2 != y1)))
    return value


def check_comparisons(summary, params, completed):
    w, p = params
    z = raw_law(params)[0]
    v0, v1 = static_value(w, 0), static_value(w, 1)
    static, fee = min(v0, v1), F(1, 64)
    ratio = z / static
    lower = (1 - ratio if ratio <= 1 else 2 * (1 - ratio)) - fee
    expected = {"omega": enc(w), "p": enc(p), "feedback_z": enc(z), "best_static_z": enc(static),
                "static_command_0_z": enc(v0), "static_command_1_z": enc(v1),
                "full_history_at_same_omega_z": enc((1 - w / 2) ** 2), "feedback_fee": enc(fee),
                "static_policy_fee": enc(F(0)), "net_ce_gain_rational_lower_bound": enc(lower),
                "extra_comparator_training": False}
    observed = summary["same_generator_same_two_step_budget"]
    diagnostic = floats(observed["net_ce_gain_float_diagnostic"])
    same({k: v for k, v in observed.items() if k != "net_ce_gain_float_diagnostic"}, expected, "same-omega exact comparisons")
    oracles = {"shared_box": enc(raw_law((F(3, 4), F(3, 4)))[0]),
               "static_optimized_omega": enc(min(static_value(F(3, 4), 0), static_value(F(3, 4), 1))),
               "omega_fixed_5_8": enc(raw_law((F(5, 8), F(3, 4)))[0]),
               "p_fixed_1_2": enc(raw_law((F(3, 4), F(1, 2)))[0]),
               "full_history_current_two_stage_menu": enc(F(25, 64)),
               "remaining_ce_gap_at_box_optimum": "log2(11/10)"}
    same(summary["different_restricted_class_oracles_not_executed_training"], oracles, "restricted oracles")
    joint = [F(0)] * 4
    for m1, b, m2 in itertools.product((0, 1), repeat=3):
        probability = F(3, 4) ** (m1 + b + m2) * F(1, 4) ** (3 - m1 - b - m2)
        y1 = 1 - m1
        command = 1 - y1 if b else y1
        y2 = command if m2 else 1 - command
        joint[2 * y1 + y2] += probability
    marginal = [(joint[2 * i] + joint[2 * i + 1]) * (joint[j] + joint[2 + j])
                for i, j in itertools.product((0, 1), repeat=2)]
    weights = [F(1, 2 ** (int(i == 0) + int(i != j))) for i, j in itertools.product((0, 1), repeat=2)]
    counterexample = {"predeclared_omega_p": [enc(F(3, 4)), enc(F(3, 4))],
                      "joint_00_01_10_11": [enc(x) for x in joint],
                      "independent_same_marginals": [enc(x) for x in marginal],
                      "true_z": enc(sum(a * b for a, b in zip(joint, weights))),
                      "wrong_factorized_z": enc(sum(a * b for a, b in zip(marginal, weights))),
                      "same_omega_static_z": enc(static_value(F(3, 4), 1)), "new_experiment": False}
    same(summary["factorization_counterexample"], counterexample, "paired output counterexample")
    tail_upper = F(16) / sum(F(8) ** k / math.factorial(k) for k in range(13))
    need(tail_upper < F(3, 500), "rational Hoeffding constant")
    same(summary["conditional_independence_failure_bound"], {"exact": "16*exp(-8)",
         "strict_rational_upper": enc(tail_upper), "less_than": enc(F(3, 500)),
         "actual_prng_proves_independence": False}, "conditional concentration statement")
    accepted = (z < raw_law((F(5, 8), F(1, 2)))[0] and w != F(5, 8) and p != F(1, 2)
                and lower > 0 and all(r["audit_after_selection"]["accepted_step_improved"] for r in completed))
    same(summary["synthetic_mechanism_accepted"], accepted, "recomputed finite-mechanism acceptance")
    REPORT["comparison"] = {**expected, "synthetic_mechanism_accepted": accepted,
                            "original_float_diagnostic_not_recomputed": diagnostic}
    return accepted


def check_transport(raw, worker, summary):
    envelope = json_bytes(raw["collect"])
    same(envelope.get("ok"), True, "normal collect envelope")
    row = envelope["result"]
    intent = {"source_sha256": SCIENCE_SHA, "timeout": 600, "accelerator": "T4",
              "requested_provider": "colab", "requested_account": "qiqian",
              "artifacts": list(ARTIFACTS), "kaggle_internet": False, "kaggle_private": True}
    same(row["intent"], intent, "frozen normal intent")
    need(row["digest"] == sha(canonical(intent).rstrip(b"\n")), "intent digest")
    key = "hc-" + sha(REQUEST.encode())[:40]
    same([row["request_id"], row["provider_request_id"], row["provision_key"], row["provider"], row["account"]],
         [REQUEST, key, key, "colab", "qiqian"], "normal request identity")
    need(type(row["adapter_job_id"]) is str and row["adapter_job_id"], "original adapter job identity")
    obs = row["receipts"]["observation"]
    same([obs["job_id"], obs["state"], obs["cloud_execution_stopped"], row["outcome"]["compute_succeeded"]],
         [row["adapter_job_id"], "succeeded", True, True], "actual terminal collection")
    same([row["state"], row["receipts"]["release"]["phase"]], ["COLLECTED", "released"], "normal release")
    outputs = row["outputs"]
    need(not outputs.get("missing_expected_artifacts"), "no missing artifacts")
    need(len(outputs["files"]) == 2 and {x["name"] for x in outputs["files"]} == set(ARTIFACTS), "two collected artifacts")
    by_name = {ARTIFACTS[0]: raw["bundle"], ARTIFACTS[1]: raw["receipt"]}
    for entry in outputs["files"]:
        data = by_name[entry["name"]]
        same([entry["bytes"], entry["sha256"]], [len(data), sha(data)], "actual collected artifact bytes")
        promise = row["artifact_manifest"][entry["name"]]
        same([promise["size"], promise["sha256"]], [len(data), sha(data)], "terminal artifact promise")
    same(sorted(outputs["logs"]), ["stderr", "stdout"], "complete pair of raw logs")
    for label in ("stdout", "stderr"):
        entry = outputs["logs"][label]
        same([entry["bytes"], entry["sha256"], entry["complete"]],
             [len(raw[label]), sha(raw[label]), True], "actual collected log bytes")
    total = sum(len(raw[k]) for k in ("bundle", "receipt", "collect", "stdout", "stderr"))
    need(total <= 2097152, "aggregate collect envelope/artifacts/log cap")
    same(worker["schema"], "hepta.tiny-multimodal-worker-receipt.v1", "worker receipt schema")
    same([worker["exit_code"], worker["complete"], worker["natural_model_accepted"]], [0, True, False], "successful finite worker only")
    same([worker["bundle_bytes"], worker["bundle_sha256"]], [len(raw["bundle"]), sha(raw["bundle"])], "worker bundle identity")
    same(worker["synthetic_mechanism_accepted"], summary["synthetic_mechanism_accepted"], "worker/summary acceptance copy")
    lines = [line for line in raw["stdout"].splitlines() if line.strip()]
    need(lines, "worker stdout final record")
    same(json_bytes(lines[-1]), {"exit_code": 0, "complete": True,
         "synthetic_mechanism_accepted": worker["synthetic_mechanism_accepted"]}, "worker last stdout record")
    before, after = floats(summary["elapsed_before_publication_seconds"]), floats(worker["elapsed_seconds"])
    need(0 <= before <= after <= 510, "observed worker publication window")
    REPORT["transport"] = {"request_id": REQUEST, "adapter_job_id": row["adapter_job_id"],
                           "collected_bytes_with_logs_and_envelope": total, "release_observed": True,
                           "source_remote_path_metadata": row.get("source"),
                           "provider_and_source_provenance_is_not_independent_execution_attestation": True}


def check_summary(summary, model, media_manifest, media):
    fixed = {"schema": "hepta.tiny-four-media-joint-ndu.v1", "complete": True,
             "natural_model_accepted": False, "full_modality_foundation_accepted": False,
             "source_initialized_model": True, "external_model_or_input_refs": [], "downloaded_weights": False,
             "source_sha256_before": SCIENCE_SHA, "source_sha256_after": SCIENCE_SHA, "source_bytes": 26685,
             "fixed_seeds": list(SEEDS), "rounds": 4, "paths_per_round": N, "paths_per_cell": PER_CELL,
             "eta": "ln(2)", "epsilon": [enc(x) for x in EPS], "gradient_lipschitz_bound": "1",
             "generation_calls_per_path": 2, "learned_parameter_count": 2, "learned_modality_allocation": False,
             "learned_encoder": False, "STOP_implemented": False, "held_or_failed_rounds_may_not_be_replaced": True,
             "resource_profile_changed": False, "normal_profile_required": "legacy-600s-32m-v1",
             "initial_parameters": [enc(F(5, 8)), enc(F(1, 2))], "complete_paths": 4 * N,
             "randrange_calls_returned": 12 * N}
    for key, value in fixed.items():
        same(summary[key], value, "summary contract: " + key)
    need("error_type" not in summary and "traceback" not in summary, "no successful error overwrite")
    same(model, {"model": "two shared stochastic-neuron parameters; fixed XOR frontend",
                 "omega_p": summary["committed_parameters"], "parameter_count": 2}, "saved model identity")
    records = []
    for bit in (0, 1):
        for mode in MODES:
            observed = media[(mode, bit)]
            records.append({"modality": mode, "bit_fixture": bit, "file": observed["file"],
                            "bytes": observed["bytes"], "sha256": observed["sha256"], "decoded_feature": float(2 * bit - 1)})
    same(media_manifest["files"], records, "media manifest complete finite decode")
    same([media_manifest["decoder"], media_manifest["synthetic_media"], media_manifest["learned_frontend"]],
         ["frozen limited-format stdlib decoder", True, False], "finite frontend scope")
    need(type(media_manifest["zlib"]) is str and media_manifest["zlib"], "original zlib version recorded")
    need(type(summary["python"]) is str and type(summary["platform"]) is str and summary["platform"].startswith("Linux"), "declared Colab Linux reception domain")
    user, system, total = [floats(summary[k]) for k in ("cpu_user_seconds", "cpu_system_seconds", "cpu_total_seconds")]
    need(min(user, system) >= 0 and total == user + system, "reported pre-publication process CPU")
    rss = integer(summary["maxrss_raw"], 1, 2 ** 63 - 1, "Linux maxrss observation")
    same(summary["maxrss_bytes"], 1024 * rss, "Linux RSS units")
    limits = summary["observed_rlimits"]
    need(type(limits) is dict and len(limits) == 3, "three recorded resource limits")
    for pair in limits.values():
        need(type(pair) is list and len(pair) == 2, "rlimit pair")
        for value in pair:
            integer(value, -1, 2 ** 64 - 1, "rlimit value")
    REPORT["worker_resources"] = {k: summary[k] for k in ("python", "platform", "cpu_user_seconds",
        "cpu_system_seconds", "cpu_total_seconds", "maxrss_raw", "maxrss_bytes", "observed_rlimits", "elapsed_before_publication_seconds")}
    REPORT["worker_resources"]["cpu_sample_is_before_publication_not_full_cloud_cost"] = True


def main(args):
    tick()
    caps = {"source": 65536, "bundle": 1048576, "receipt": 65536,
            "collect": 2097152, "stdout": 2097152, "stderr": 2097152}
    raw = {label: read_input(label, getattr(args, label), cap) for label, cap in caps.items()}
    need(len(raw["source"]) == 26685 and sha(raw["source"]) == SCIENCE_SHA, "frozen science raw bytes; never imported")
    members = zip_members(raw["bundle"])
    worker = json_bytes(raw["receipt"])
    summary = json_bytes(members["summary.json"])
    REPORT["observed_worker_status"] = {k: summary.get(k) for k in ("complete", "synthetic_mechanism_accepted", "error_type", "error")}
    need(summary.get("complete") is True, "worker incomplete: preserve original bundle; no fabricated missing rounds")
    media = inspect_media(members)
    check_summary(summary, json_bytes(members["trained_model.json"]), json_bytes(members["media_manifest.json"]), media)
    params, completed = check_rounds(members["rounds.jsonl"], summary, media)
    accepted = check_comparisons(summary, params, completed)
    check_transport(raw, worker, summary)
    tick()
    for label, cap in caps.items():
        with Path(getattr(args, label)).open("rb") as stream:
            need(stream.read(cap + 1) == raw[label], "input changed during read-only review: " + label)
    for name, expected in REPORT["reader_sources"].items():
        need(sha(Path(__file__).with_name(name).read_bytes()) == expected, "reader source changed")
    REPORT.update(complete=True, status="COMPLETE_RECEIPT_AND_EXACT_ARITHMETIC_VALIDATED",
                  synthetic_mechanism_accepted_as_original=accepted, input_bytes_unchanged=True,
                  conditional_sampling_bound_is_not_empirical_iid_proof=True,
                  fixed_strata_are_not_random_context_iid_trajectories=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("source", "bundle", "receipt", "collect", "stdout", "stderr", "output-dir"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    owned, code = False, 2
    try:
        os.umask(0o077)
        out = Path(args.output_dir)
        out.mkdir(mode=0o700, parents=False, exist_ok=False)
        owned = True
        REPORT["reader_sources"] = {name: sha(Path(__file__).with_name(name).read_bytes())
                                    for name in ("verify_tiny_receipt.py", "tiny_media_readonly.py")}
        main(args)
        code = 0
    except BaseException as exc:
        REPORT.update(complete=False, status="REVIEW_FAILED_OR_INCOMPLETE_INPUT", error_type=type(exc).__name__,
                      error=str(exc), traceback=traceback.format_exc(), original_inputs_modified=False)
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        REPORT["reader_observations_before_publication"] = {"wall_seconds": time.monotonic() - START,
            "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
            "maxrss_raw": usage.ru_maxrss, "platform": sys.platform}
        if owned:
            encoded = canonical(REPORT)
            need(len(encoded) <= 262144, "bounded reader output")
            with (out / "reception_review.json").open("xb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
        print(json.dumps({"reader_exit_code": code, "complete": REPORT["complete"],
                          "original_synthetic_acceptance": REPORT.get("synthetic_mechanism_accepted_as_original")}))
    raise SystemExit(code)
