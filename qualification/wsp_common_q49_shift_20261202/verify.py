"""Actual whole-checkpoint and two-law verification for one frozen Q proposal."""
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
import gzip
import hashlib
import importlib
import json
import os
import resource
import subprocess
import sys
import time
import types
import zipfile
import numpy as np

from proposal import checked, head_rows, sha, write

TERMINAL = (0, 4, 5)


def reverse_value(graph, actions):
    values = [None] * len(actions)
    for i in sorted(range(len(actions)), key=lambda j: (-graph["states"][j]["tick"], j)):
        action = int(actions[i])
        assert graph["masks"][i][action]
        if action in TERMINAL:
            values[i] = F(graph["terminal"][i][action])
        else:
            total = F(0)
            for mass, child, fee in graph["edges"][i][action - 1]:
                assert mass >= 0 and graph["states"][child]["tick"] == graph["states"][i]["tick"] + 1
                assert values[child] is not None
                total += F(mass) * (values[child] - F(fee))
            values[i] = total
    return values


def recursive_value(graph, actions):
    @lru_cache(None)
    def value(i):
        action = int(actions[i])
        if action in TERMINAL:
            return F(graph["terminal"][i][action])
        terms = []
        for probability, child, charge in graph["edges"][i][action - 1]:
            assert probability >= 0
            assert graph["states"][child]["tick"] > graph["states"][i]["tick"]
            terms.append(F(probability) * (value(child) - F(charge)))
        return sum(terms, F(0))
    return [value(i) for i in range(len(actions))]


def differing_words(a, b):
    assert a.shape == b.shape and a.dtype == b.dtype == np.dtype("float64")
    return int(np.count_nonzero(a.view("<u8") != b.view("<u8")))


def run(root, out, protocol, problem, candidate, budget):
    begin, wall = time.process_time(), time.monotonic()
    provenance = problem["provenance"]
    source = Path(provenance["source_root"])
    for name, pin in provenance["source_pins"].items():
        raw = checked(source / name, pin["sha256"])
        assert len(raw) == pin["bytes"]
    reference = source / "authenticated_v1/044/outer/source/reference"
    sys.path.insert(0, str(reference))
    import value_graph as vg
    import data_contract as dc
    import own_context
    semantic = source / "authenticated_v1/044/outer/source/semantic"
    context = own_context.load({name: dc.pin(semantic / (name + ".py")) for name in
                               ("checked_replay", "legacy_task", "joint_task", "joint_deploy", "run_head_edit", "planning")})
    original = problem["original"]
    model = context.NumpyPolicy(original)
    old_rows, new_rows = head_rows(original), head_rows(candidate)
    pins = protocol["normalized_kernel"]
    replay_raw = checked(pins["replay_path"], pins["replay_sha256"])
    replay = types.ModuleType("frozen_normalized_replay")
    exec(compile(replay_raw, pins["replay_path"], "exec"), replay.__dict__)
    binary = Path(pins["binary_path"])
    checked(binary, pins["binary_sha256"])
    (out / "worlds").mkdir()
    counts = {"worlds": 0, "states": 0, "body_forward_calls": 0, "readout_forward_calls": 0,
              "original_hidden_mismatched_words": 0, "original_scores_mismatched_words": 0,
              "fixed_B_terminal_mismatched_words": 0, "original_action_mismatched_states": 0,
              "baseline_archived_value_mismatched_states": 0, "unsafe_actual_winner_states": 0,
              "raw_reverse_DPs": 0, "raw_recursive_DPs": 0, "raw_value_equalities": 0,
              "new_worlds": 0, "gradient_calls": 0, "normalized_native_calls": 0}
    reports, actual_actions = [], []
    forward_cpu, raw_dp_cpu = 0., 0.
    arms = ["KEEP", "Q147"]
    tables = original["core"]["tables"]
    selectors = {(t["dt"], t["drive"]) for t in tables}
    input_path, output_path = out / "NORMALIZED_INPUT.bin", out / "NORMALIZED_OUTPUT.bin"
    with zipfile.ZipFile(problem["archive_path"]) as archive, zipfile.ZipFile(problem["packet_path"]) as packet, input_path.open("xb") as target:
        target.write(b"HNDPv001" + replay.uints(len(tables)))
        for table in tables:
            assert len(table["matrix"]) == 33 and all(len(row) == 33 for row in table["matrix"])
            for row in table["matrix"]:
                target.write(replay.words(row))
        for row in original["confusion"]:
            target.write(replay.words(row))
        target.write(replay.uints(128, len(arms)))
        for item in problem["contexts"]:
            budget()
            ordinal, lo, hi = item["ordinal"], item["start"], item["end"]
            graph_raw = gzip.decompress(archive.read(f"repair/confirmation/world_{ordinal:03}/graph.private.json.gz"))
            graph = json.loads(graph_raw)
            assert all((dt, drive) in selectors for dt, drive in zip(graph["public"]["duration"], graph["public"]["drive"]))
            forward_before = time.process_time()
            inputs, _ = vg.semantic_inputs(context, graph["public"], model, graph["states"], budget)
            H = vg.strict_hidden(original, inputs)
            old_scores, old_belief, old_logits = vg.strict_scores(old_rows, H)
            new_scores, new_belief, new_logits = vg.strict_scores(new_rows, H)
            forward_cpu += time.process_time() - forward_before
            masks = np.asarray(graph["masks"], dtype=bool)
            old_action = np.where(masks, old_scores, -np.inf).argmax(1)
            new_action = np.where(masks, new_scores, -np.inf).argmax(1)
            archived_action = np.where(masks, problem["old_scores"][lo:hi], -np.inf).argmax(1)
            n = hi - lo
            counts["worlds"] += 1
            counts["states"] += n
            counts["body_forward_calls"] += 1
            counts["readout_forward_calls"] += 2
            counts["original_hidden_mismatched_words"] += differing_words(H, problem["H"][lo:hi])
            counts["original_scores_mismatched_words"] += differing_words(old_scores, problem["old_scores"][lo:hi])
            counts["fixed_B_terminal_mismatched_words"] += differing_words(new_scores[:, 4:].copy(), problem["new_terminal"][lo:hi])
            counts["original_action_mismatched_states"] += int(np.count_nonzero(old_action != archived_action))
            unsafe = (problem["safe"][lo:hi] & np.left_shift(np.uint8(1), new_action.astype(np.uint8))) == 0
            counts["unsafe_actual_winner_states"] += int(np.count_nonzero(unsafe))
            raw_before = time.process_time()
            baseline = reverse_value(graph, old_action)
            independent_base = recursive_value(graph, old_action)
            values = reverse_value(graph, new_action)
            independent = recursive_value(graph, new_action)
            assert baseline == independent_base and values == independent
            raw_dp_cpu += time.process_time() - raw_before
            counts["raw_reverse_DPs"] += 2
            counts["raw_recursive_DPs"] += 2
            counts["raw_value_equalities"] += 2 * n
            prior = json.loads(gzip.decompress(packet.read(f"experiment/result/worlds/world_{ordinal:03}/RAW_VALUES.private.json.gz")))
            counts["baseline_archived_value_mismatched_states"] += sum(v != F(old) for v, old in zip(baseline, prior["KEEP"]))
            delta = [v - b for v, b in zip(values, baseline)]
            report = {"world": ordinal, "domain": item["domain"], "states": n,
                      "root_gain_exact": str(delta[graph["initial"]]), "root_gain": float(delta[graph["initial"]]),
                      "raw_all_state_noninferior": all(v >= 0 for v in delta),
                      "raw_negative_states": sum(v < 0 for v in delta),
                      "changed_actions": int(np.count_nonzero(new_action != old_action)),
                      "unsafe_actual_winners": int(np.count_nonzero(unsafe))}
            reports.append(report)
            path = out / "worlds" / f"world_{ordinal:03}"
            path.mkdir()
            np.savez_compressed(path / "ACTUAL.private.npz", hidden=H, old_logits=old_logits, new_logits=new_logits,
                                old_scores=old_scores, new_scores=new_scores, old_belief=old_belief, new_belief=new_belief,
                                old_actions=old_action, new_actions=new_action, unsafe_actual_winner=unsafe)
            raw_values = {"KEEP": [str(v) for v in baseline], "Q147": [str(v) for v in values], "delta": [str(v) for v in delta]}
            with (path / "RAW_VALUES.private.json.gz").open("xb") as stream:
                stream.write(gzip.compress(json.dumps(raw_values, separators=(",", ":")).encode(), mtime=0))
            clean = {"KEEP": replay.clean_scores(old_scores.tolist(), graph["masks"]),
                     "Q147": replay.clean_scores(new_scores.tolist(), graph["masks"])}
            target.write(replay.pack_world(graph, clean, arms=arms))
            actual_actions.append((old_action, new_action))
        target.flush()
        os.fsync(target.fileno())
    assert counts["worlds"] == 128 and counts["states"] == 59256
    write(out / "RAW_RESULTS.private.json", reports)
    write(out / "ACTUAL_FORWARD_COUNTS.json", {"counts": counts, "source_counters": vg.WORK,
          "shared_body_once_per_world_justification": "All serialized body words are identical; same actual computed H feeds both complete four-head decoders."})
    budget()
    command = [str(binary), str(input_path), str(output_path)]
    write(out / "NORMALIZED_INTENT.json", {"command": command, "binary_sha256": pins["binary_sha256"],
          "input_sha256": sha(input_path.read_bytes()), "arms": arms,
          "external_actual_scores_are_research_input": True,
          "this_is_not_the_native_checkpoint_admission_tool": True})
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    wall_before = time.monotonic()
    counts["normalized_native_calls"] += 1
    completed = None
    partial_stdout, partial_stderr, child_error = b"", b"", None
    try:
        completed = subprocess.run(command, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired as error:
        partial_stdout, partial_stderr = error.stdout or b"", error.stderr or b""
        child_error = {"kind": "TimeoutExpired", "timeout_seconds": error.timeout}
        raise
    except BaseException as error:
        child_error = {"kind": type(error).__name__, "message": str(error)}
        raise
    finally:
        usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        stdout = completed.stdout if completed is not None else partial_stdout
        stderr = completed.stderr if completed is not None else partial_stderr
        (out / "NORMALIZED.stdout").write_bytes(stdout)
        (out / "NORMALIZED.stderr").write_bytes(stderr)
        native_receipt = {"requested_calls": 1,
                          "returncode": completed.returncode if completed is not None else None,
                          "error": child_error,
                          "cpu_seconds": usage1.ru_utime + usage1.ru_stime - usage0.ru_utime - usage0.ru_stime,
                          "wall_seconds": time.monotonic() - wall_before,
                          "stdout_bytes": len(stdout), "stderr_bytes": len(stderr),
                          "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr),
                          "output_sha256": sha(output_path.read_bytes()) if output_path.exists() else None,
                          "output_may_be_partial": completed is None or completed.returncode != 0}
        write(out / "NORMALIZED_RECEIPT.json", native_receipt)
    assert completed.returncode == 0
    normalized, action_checks = [], 0
    with zipfile.ZipFile(problem["archive_path"]) as archive, output_path.open("rb") as stream:
        reader = replay.Reader(stream)
        assert reader.take(8) == b"HNDOv001" and reader.word() == 128 and reader.word() == 2
        law_extrema = [reader.number() for _ in range(4)]
        for item in problem["contexts"]:
            budget()
            ordinal = item["ordinal"]
            graph = json.loads(gzip.decompress(archive.read(f"repair/confirmation/world_{ordinal:03}/graph.private.json.gz")))
            n, initial = reader.word(), reader.word()
            assert n == len(graph["states"]) and initial == graph["initial"]
            for i in range(n):
                reader.band()
                for edge_row in graph["edges"][i]:
                    assert reader.word() == len(edge_row)
                    for _ in edge_row:
                        lower, upper = reader.band()
                        assert 0 <= lower <= upper <= 1
            for _ in range(n):
                reader.band()
            for arm_index, arm in enumerate(arms):
                rows = []
                for i in range(n):
                    assert reader.take(1)[0] == actual_actions[ordinal][arm_index][i]
                    action_checks += 1
                    rows.append([reader.band() for _ in range(5)])
                deltas = [row[4] for row in rows]
                if arm == "KEEP":
                    assert all(band == (0., 0.) for band in deltas)
                else:
                    normalized.append({"world": ordinal, "domain": item["domain"], "states": n,
                                       "root_gain_lower": deltas[initial][0], "root_gain_upper": deltas[initial][1],
                                       "all_state_noninferior": all(band[0] >= 0 for band in deltas),
                                       "negative_states": sum(band[1] < 0 for band in deltas),
                                       "unresolved_states": sum(band[0] < 0 <= band[1] for band in deltas)})
        assert stream.read(1) == b""
    assert action_checks == 2 * 59256 and len(normalized) == 128
    write(out / "NORMALIZED_RESULTS.private.json", normalized)
    groups = []
    for domain in ("IID", "OOD", "POOLED"):
        raw = [row for row in reports if domain == "POOLED" or row["domain"] == domain]
        norm = [row for row in normalized if domain == "POOLED" or row["domain"] == domain]
        assert len(raw) == len(norm) == (128 if domain == "POOLED" else 64)
        mean = sum((F(row["root_gain_exact"]) for row in raw), F(0)) / len(raw)
        lower = sum((F(row["root_gain_lower"]) for row in norm), F(0)) / len(norm)
        upper = sum((F(row["root_gain_upper"]) for row in norm), F(0)) / len(norm)
        groups.append({"domain": domain, "raw_mean_gain_exact": str(mean), "raw_mean_gain": float(mean),
                       "normalized_mean_gain_lower": replay.outward(lower, False),
                       "normalized_mean_gain_upper": replay.outward(upper, True),
                       "raw_positive": mean > 0, "normalized_positive_proved": lower > 0,
                       "raw_above_tau": mean > F(1, 2**20), "normalized_above_tau_proved": lower > F(1, 2**20)})
    identity = all(counts[key] == 0 for key in (
        "original_hidden_mismatched_words", "original_scores_mismatched_words",
        "fixed_B_terminal_mismatched_words", "original_action_mismatched_states",
        "baseline_archived_value_mismatched_states"))
    safe = counts["unsafe_actual_winner_states"] == 0
    raw_NI = all(row["raw_all_state_noninferior"] for row in reports)
    normalized_NI = all(row["all_state_noninferior"] for row in normalized)
    pooled = next(row for row in groups if row["domain"] == "POOLED")
    return {"qualified": identity and safe and raw_NI and normalized_NI and pooled["raw_above_tau"] and pooled["normalized_above_tau_proved"],
            "original_program_identity": identity, "safe_actual_winners_everywhere": safe,
            "raw_all_state_noninferiority": raw_NI, "normalized_all_state_noninferiority": normalized_NI,
            "normalized_negative_states": sum(row["negative_states"] for row in normalized),
            "normalized_unresolved_states": sum(row["unresolved_states"] for row in normalized),
            "raw_negative_states": sum(row["raw_negative_states"] for row in reports),
            "groups": groups, "counts": counts, "normalized_action_equalities": action_checks,
            "normalized_law_extrema": law_extrema, "normalized_native_receipt": native_receipt,
            "actual_semantic_and_forward_cpu_seconds": forward_cpu, "raw_DP_cpu_seconds": raw_dp_cpu,
            "python_cpu_seconds": time.process_time() - begin, "wall_seconds": time.monotonic() - wall,
            "not_a_new_native_4324_checkpoint_handler_execution": True,
            "same_four_heads_no_added_online_head": True,
            "measured_cost_to_NDU_utility_conversion": None,
            "all_state_net_gain_claimed": False, "production_adoption": False}
