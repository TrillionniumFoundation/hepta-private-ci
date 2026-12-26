import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import numpy as np
from common import document, feature_definition, member, module, pin, read, require, save, wire
from engine import LABELS, compare_distribution, encoded_distribution
from freeze import runtime_profile
from lazy import ReachableWorld


def load_runtime(inputs, parent_freeze):
    for label, expected in parent_freeze["external"].items():
        read(inputs["external"][label]["path"], expected)
    require(runtime_profile() == parent_freeze["numeric_profile"], "NUMERIC_PROFILE")
    path = lambda label: Path(inputs["external"][label]["path"])
    interfaces = module(path("interface"), "lazy_original_interfaces").load_interfaces(np, Path(inputs["material"]) / "source_closure")
    actor = interfaces.Actor(document(path("model")))
    risk = module(path("reference/risk_graph.py"), "lazy_original_risk")
    policy = module(path("reference/policy.py"), "lazy_original_policy")
    features, feature_pin = feature_definition(read(path("reference/prepare_teacher.py")), risk)
    eta = Fraction(document(path("reference/PROTOCOL.json"))["risk"]["eta"])
    parameters = {label: np.frombuffer(read(path("parameter/" + label)), dtype="<f8").reshape(3, 53) for label in LABELS[2:]}
    return interfaces, actor, risk, features, policy, parameters, eta, feature_pin


def compare_reached(current, world, saved_actions, counts):
    indices = {wire(state): position for position, state in enumerate(world["states"])}
    key_rows = {(position, Fraction(fee)): index for index, (position, fee) in enumerate(saved_actions["keys"])}
    original_actions = {label: bytes.fromhex(saved_actions["actions"][label]) for label in LABELS}
    for law, label, key, fee, selected in current.visits:
        require(key in indices and (indices[key], fee) in key_rows, "REACHED_STATE_FEE_NOT_IN_FULL_FIXTURE")
        require(original_actions[label][key_rows[indices[key], fee]] == selected, "REACHED_ACTION_DIFFERENCE")
        counts["reached_action_comparisons"] += 1
    for (law, key), value in current.posteriors.items():
        require(value.hex() == float(world["raw_laws"][law]["posterior"][indices[key]]).hex(), "POSTERIOR_WORD_DIFFERENCE")
        counts["reached_posterior_word_comparisons"] += 1
    for (law, key, action), actual in current.edge_words.items():
        raw = world["raw_laws"][law]["edges"][indices[key]][action - 1]
        total = sum((Fraction(float(probability)) for probability, child, fee in raw), Fraction())
        positive = [(probability, child, fee) for probability, child, fee in raw if probability > 0]
        require(len(actual) == len(positive), "POSITIVE_BRANCH_EXTENT")
        counts["reference_zero_branches"] += len(raw) - len(positive)
        for (actual_word, normalized, child_key, actual_fee), (probability, child, fee) in zip(actual, positive, strict=True):
            require(actual_word.hex() == float(probability).hex() and normalized == Fraction(float(probability)) / total, "EXACT_EDGE_PROBABILITY_DIFFERENCE")
            require(child_key == wire(world["states"][child]) and actual_fee.hex() == float(fee).hex(), "TRANSITION_FEE_WORD_DIFFERENCE")
            counts["selected_exact_edge_comparisons"] += 1


def qualify(output, protocol, parent_freeze, inputs, result, phases, counts):
    checkpoint = time.process_time()
    interfaces, actor, risk, features, policy, parameters, eta, feature_pin = load_runtime(inputs, parent_freeze)
    saved_root = Path(inputs["saved"])
    publics = document(saved_root / "ALL_PUBLICS_BEFORE_GRAPHS.json", protocol["public_worlds"])
    parent_protocol = document(ROOT.parent / "PROTOCOL.json", parent_freeze["own_sources"]["PROTOCOL.json"])
    manifests = {name: document(saved_root / name, expected) for name, expected in parent_protocol["saved_manifests"].items()}
    cases = manifests["ALL_GRAPHS_BEFORE_EDITED_POLICY.json"]["cases"]
    actions = manifests["ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json"]["cases"]
    pmfs = manifests["ALL_PMFS.json"]["records"]
    require(len(publics) == len(cases) == len(actions) == len(pmfs) == 512 and Counter(row["split"] for row in publics) == {"iid": 256, "ood": 256}, "FIXED_PUBLIC_FIXTURE")
    phases["source_runtime_and_manifest_validation"] += time.process_time() - checkpoint
    maximum_physical, maximum_augmented, traces = 0, 0, []
    raw_stream = (output / "EXACT_STREAM.private.jsonl.gz").open("xb")
    stream = gzip.GzipFile(filename="", fileobj=raw_stream, mode="wb", mtime=0)
    try:
        for index, (public_row, case, action_case, pmf_case) in enumerate(zip(publics, cases, actions, pmfs, strict=True)):
            result["last_world_index"] = index
            require(public_row["name"] == case["name"] == action_case["name"] and public_row["split"] == case["split"], "FIXTURE_PUBLIC_IDENTITY")
            checkpoint = time.process_time()
            current = ReachableWorld(public_row["public"], interfaces, actor, risk, features, policy, parameters, eta, protocol)
            phases["lazy_world_initialization"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            distributions = current.all_policies()
            phases["lazy_all_four_policies_both_laws"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            record = dict(name=public_row["name"], index=index, split=public_row["split"], laws={law: {label: encoded_distribution(distribution) for label, distribution in rows.items()} for law, rows in distributions.items()})
            trace = [[law, label, hashlib.sha256(key).hexdigest(), str(fee), selected] for law, label, key, fee, selected in current.visits]
            record["reached_decisions_sha256"] = hashlib.sha256(wire(trace)).hexdigest()
            stream.write(wire(record))
            stream.flush()
            raw_stream.flush()
            os.fsync(raw_stream.fileno())
            require(raw_stream.tell() <= protocol["maximum_output_bytes"], "STREAM_BYTES")
            phases["exact_stream_encoding_and_output"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            world = json.loads(gzip.decompress(member(saved_root, case["world"])))
            old_actions = json.loads(gzip.decompress(member(saved_root, action_case["action"])))
            expected = json.loads(gzip.decompress(member(saved_root, pmf_case)))
            require(wire(world["public"]) == wire(public_row["public"]), "PUBLIC_GRAPH_BINDING")
            require(old_actions["name"] == expected["name"] == case["name"] and old_actions["world"] == case["world"], "COMPARISON_SOURCE_BINDING")
            compare_reached(current, world, old_actions, counts)
            for law, rows in distributions.items():
                for label, distribution in rows.items():
                    compare_distribution(distribution, expected["laws"][law][label])
                    counts["exact_PMF_comparisons"] += 1
            phases["qualification_full_fixtures_and_exact_checks"] += time.process_time() - checkpoint
            counts.update(current.counts)
            counts["unique_augmented_states"] += len(current.augmented)
            for name, value in current.phases.items():
                phases["detail/" + name] += value
            maximum_physical = max(maximum_physical, len(current.states))
            maximum_augmented = max(maximum_augmented, len(current.augmented))
            traces.append(dict(index=index, split=public_row["split"], reached_decisions=trace, record_sha256=hashlib.sha256(wire(record)).hexdigest(), counts=dict(current.counts)))
            counts["worlds_completed"] += 1
            if counts["worlds_completed"] % 32 == 0:
                progress = dict(worlds_completed=counts["worlds_completed"], CPU_seconds=time.process_time(), Actor_calls=counts["full_original_Actor_predict_calls"], exact_PMFS=counts["exact_PMF_computations"], reached_actions=counts["reached_action_comparisons"])
                with (output / "PROGRESS.public.jsonl").open("ab") as handle:
                    handle.write(wire(progress))
                print(json.dumps(progress, sort_keys=True), flush=True)
    finally:
        stream.close()
        raw_stream.flush()
        os.fsync(raw_stream.fileno())
        raw_stream.close()
        result["retained_stream"] = pin(read(output / "EXACT_STREAM.private.jsonl.gz"))
        with (output / "REACHED_TRACES.private.json.gz").open("xb") as handle:
            handle.write(gzip.compress(wire(traces), mtime=0))
    require(counts["worlds_completed"] == 512 and counts["exact_PMF_computations"] == counts["exact_PMF_comparisons"] == 4096, "COMPLETE_LAZY_QUALIFICATION")
    require(counts["zero_probability_branches_excluded"] == counts["reference_zero_branches"], "ZERO_BRANCH_ACCOUNTING")
    runtime_cpu = sum(phases[name] for name in ("lazy_world_initialization", "lazy_all_four_policies_both_laws", "exact_stream_encoding_and_output"))
    result.update(completed=True, action_mismatches=0, exact_PMF_mismatches=0, Actor_word_mismatches=0, posterior_word_mismatches=0, edge_probability_or_fee_mismatches=0, runtime_full_graph_builds=0, full_graph_fixtures_used_only_after_runtime=True, whole_vector_PMF_aliases=0, first_divergence_PMF_reuse=False, maximum_physical_states_per_world=maximum_physical, maximum_augmented_states_per_world=maximum_augmented, feature_source_AST=feature_pin, measured_evaluator_CPU_seconds=runtime_cpu, CPU_seconds_per_world=runtime_cpu / 512, worlds_per_CPU_second=512 / runtime_cpu, projected_56234_CPU_hours=runtime_cpu * 56234 / 512 / 3600, projected_68550_CPU_hours=runtime_cpu * 68550 / 512 / 3600, numeric_profile=parent_freeze["numeric_profile"], detail_phases_nested_not_additive=True, cost_scope=protocol["cost_scope"])


def main(options):
    started = time.monotonic()
    output = options.output.resolve()
    require(output.is_relative_to(ROOT), "OUTPUT_SCOPE")
    output.mkdir(exist_ok=False)
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    protocol = document(ROOT / "PROTOCOL.json")
    parent_seal = document(ROOT.parent / "QUALIFICATION_SEAL.json", protocol["parent_seal"])
    parent_inventory = document(ROOT.parent / "PUBLICATION_ALLOWLIST.json", parent_seal["publication_allowlist"])
    for name, expected in parent_inventory["files"].items():
        read(ROOT.parent / name, expected)
    parent_freeze = document(ROOT.parent / "SOURCE_FREEZE.json", protocol["parent_source_freeze"])
    inputs = document(ROOT.parent / "INPUTS.private.json", parent_freeze["input_descriptor"])
    sources = {name: read(ROOT / name) for name in ("PROTOCOL.json", "lazy.py", "run.py")}
    freeze = dict(schema="reachable-four-policy-freeze.v2", frozen_at_UTC=datetime.now(timezone.utc).isoformat(), source_pins={name: pin(body) for name, body in sources.items()}, parent_seal=protocol["parent_seal"], parent_source_freeze=protocol["parent_source_freeze"], public_worlds=protocol["public_worlds"], before_any_qualification_Actor_transition_or_PMF=True, no_new_scientific_worlds=True)
    save(output / "SOURCE_FREEZE.json", freeze)
    with (output / "SOURCE_SNAPSHOT.json.gz").open("xb") as handle:
        handle.write(gzip.compress(wire({name: body.decode() for name, body in sources.items()}), mtime=0))
    ledger = ROOT / "ATTEMPTS.public.jsonl"
    prior = [json.loads(line) for line in read(ledger).splitlines()] if ledger.exists() else []
    prior_cpu, prior_wall = sum(row["CPU_seconds"] for row in prior), sum(row["wall_seconds"] for row in prior)
    available = math.floor(600 - prior_cpu)
    require(available >= 10 and prior_wall < 900, "CUMULATIVE_BUDGET")
    def interrupted(signum, frame):
        raise TimeoutError("RESOURCE_LIMIT")
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    resource.setrlimit(resource.RLIMIT_CPU, (available - 5, available))
    signal.alarm(max(1, math.floor(900 - prior_wall)))
    result = dict(completed=False, source_freeze=pin(read(output / "SOURCE_FREEZE.json")), new_scientific_worlds=0, new_entropy=0, new_training_steps=0, new_cloud_dispatches=0, current_population_qualification=False, production_adoption=False)
    phases, counts = defaultdict(float), Counter()
    try:
        qualify(output, protocol, parent_freeze, inputs, result, phases, counts)
        require(all(read(ROOT / name) == body for name, body in sources.items()), "SOURCE_CHANGED")
        for name, expected in parent_inventory["files"].items():
            read(ROOT.parent / name, expected)
        result["parent_v1_unchanged"] = True
    except BaseException as error:
        code = str(error)
        result.update(completed=False, error_type=type(error).__name__, error_code=code if code.replace("_", "").isupper() and len(code) <= 80 else "EXECUTION_FAILURE")
        with (output / "FAILURE.private.txt").open("x") as handle:
            handle.write(traceback.format_exc())
    finally:
        signal.alarm(0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        cpu, wall = usage.ru_utime + usage.ru_stime, time.monotonic() - started
        result.update(CPU_seconds=cpu, wall_seconds=wall, cumulative_CPU_seconds=prior_cpu + cpu, cumulative_wall_seconds=prior_wall + wall, phase_CPU_seconds=dict(phases), counts=dict(counts), peak_rss_kib=usage.ru_maxrss)
        result["completed"] = result["completed"] and prior_cpu + cpu <= 600 and prior_wall + wall <= 900
        result["command_exit"] = 0 if result["completed"] else 1
        save(output / "RESULT.public.json", result)
        with ledger.open("ab") as handle:
            handle.write(wire(dict(run=output.name, command_exit=result["command_exit"], CPU_seconds=cpu, wall_seconds=wall, source_freeze=result["source_freeze"], error_type=result.get("error_type"), error_code=result.get("error_code"), worlds_completed=counts["worlds_completed"])))
        print(json.dumps({name: result.get(name) for name in ("completed", "command_exit", "CPU_seconds", "wall_seconds", "measured_evaluator_CPU_seconds", "projected_56234_CPU_hours", "error_type", "error_code", "counts")}, sort_keys=True), flush=True)
    return result["command_exit"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    sys.exit(main(parser.parse_args()))
