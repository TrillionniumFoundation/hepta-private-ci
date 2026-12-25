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
import numpy as np
from common import document, feature_definition, member, module, pin, read, require, save, wire
from engine import LABELS, actor_features, build_world, compare_distribution, decode, encoded_distribution, evaluate_law, frozen_actions
from freeze import runtime_profile


class Stream:
    def __init__(self, path, limit):
        self.raw = path.open("xb")
        self.compressed = gzip.GzipFile(filename="", fileobj=self.raw, mode="wb", mtime=0)
        self.limit, self.logical_bytes, self.rows = limit, 0, 0
    def write(self, value):
        body = wire(value)
        require(len(body) <= 1 << 20, "STREAM_RECORD_CAP")
        self.compressed.write(body)
        self.compressed.flush()
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.logical_bytes += len(body)
        self.rows += 1
        require(self.raw.tell() <= self.limit, "STREAM_OUTPUT_CAP")
    def close(self):
        self.compressed.close()
        self.raw.flush()
        os.fsync(self.raw.fileno())
        self.raw.close()


def setup(root, frozen, inputs, protocol):
    for name, expected in frozen["own_sources"].items():
        read(root / name, expected)
    for label, expected in frozen["external"].items():
        read(inputs["external"][label]["path"], expected)
    require(runtime_profile() == frozen["numeric_profile"] and np.__version__ == "2.3.5", "NUMERIC_PROFILE")
    path = lambda label: Path(inputs["external"][label]["path"])
    interfaces = module(path("interface"), "prospective_original_interfaces").load_interfaces(np, Path(inputs["material"]) / "source_closure")
    actor = interfaces.Actor(document(path("model")))
    risk = module(path("reference/risk_graph.py"), "prospective_original_risk")
    policy = module(path("reference/policy.py"), "prospective_original_policy")
    value_core = module(path("value_core"), "prospective_original_value_core")
    feature_rows, feature_pin = feature_definition(read(path("reference/prepare_teacher.py")), risk)
    scientific = document(path("reference/PROTOCOL.json"))
    eta = Fraction(scientific["risk"]["eta"])
    parameters = {label: np.frombuffer(read(path("parameter/" + label)), dtype="<f8").reshape(3, 53) for label in LABELS[2:]}
    manifests = {name: document(path("saved/" + name)) for name in protocol["saved_manifests"]}
    require(manifests["RESULT.json"]["completed"], "SAVED_COMPLETE")
    graphs = manifests["ALL_GRAPHS_BEFORE_EDITED_POLICY.json"]["cases"]
    actions = manifests["ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json"]["cases"]
    pmfs = manifests["ALL_PMFS.json"]["records"]
    require(len(graphs) == len(actions) == len(pmfs) == 512 and tuple(protocol["labels"]) == LABELS, "FIXED_512_FOUR_SCOPE")
    require(Counter(case["split"] for case in graphs) == {"iid": 256, "ood": 256}, "BALANCED_FIXED_WORLD_SET")
    return interfaces, actor, risk, policy, value_core, feature_rows, feature_pin, eta, parameters, graphs, actions, pmfs, manifests["RESULT.json"]


def qualify(root, output, inputs, protocol, frozen, result, phases, counts):
    checkpoint = time.process_time()
    interfaces, actor, risk, policy, value_core, feature_rows, feature_pin, eta, parameters, graphs, action_cases, pmf_cases, historical = setup(root, frozen, inputs, protocol)
    phases["source_and_runtime_validation"] += time.process_time() - checkpoint
    stream = Stream(output / "EXACT_STREAM.private.jsonl.gz", protocol["maximum_output_bytes"])
    saved_root = Path(inputs["saved"])
    receipts = []
    try:
        for index, (case, action_case, pmf_case) in enumerate(zip(graphs, action_cases, pmf_cases, strict=True)):
            result["last_world_index"] = index
            checkpoint = time.process_time()
            require(case["name"] == action_case["name"] and case["world"] == action_case["world"], "GRAPH_ACTION_MANIFEST_BINDING")
            old_world_body = gzip.decompress(member(saved_root, case["world"]))
            old_world = json.loads(old_world_body)
            phases["qualification_reference_world_reads"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            world = build_world(old_world["public"], interfaces, actor)
            counts["existing_worlds_rebuilt"] += 1
            counts["existing_law_graphs_rebuilt"] += 2
            phases["original_state_and_law_graphs"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            require(wire(world) == old_world_body, "ORIGINAL_GRAPH_BYTES_DIFFER")
            phases["qualification_graph_bytes"] += time.process_time() - checkpoint
            del old_world, old_world_body
            checkpoint = time.process_time()
            hidden, parent, actor_actions = actor_features(world, actor)
            counts["full_original_Actor_predict_calls"] += len(world["states"])
            counts["explicit_original_head_reconstructions"] += len(world["states"])
            counts["Actor_head_words_checked"] += 4 * len(world["states"])
            phases["full_original_Actor_and_feature_head"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            learned = value_core.parse_law(world["raw_laws"]["learned"], world["states"], world["masks"])
            phases["exact_learned_law_parsing"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            augmented, selected = decode(world, hidden, parent, actor_actions, learned, risk, feature_rows, policy, parameters, eta, counts)
            phases["fee_augmentation_features_and_four_actions"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            old_actions = json.loads(gzip.decompress(member(saved_root, action_case["action"])))
            require(old_actions["name"] == case["name"] and old_actions["world"] == case["world"], "ACTION_SOURCE_BINDING")
            require(old_actions["keys"] == [[position, str(fee)] for position, fee in augmented["keys"]], "AUGMENTED_KEY_DIFFERENCE")
            require(hashlib.sha256(hidden.tobytes()).hexdigest() == old_actions["hidden49_sha256"], "HIDDEN_WORD_DIFFERENCE")
            require(hashlib.sha256(parent.tobytes()).hexdigest() == old_actions["parent_output_sha256"], "PARENT_OUTPUT_WORD_DIFFERENCE")
            for label in LABELS:
                require(selected[label] == bytes.fromhex(old_actions["actions"][label]), "ACTION_BYTES_DIFFERENCE")
                counts["action_vectors_compared"] += 1
                counts["action_bytes_compared"] += len(selected[label])
            phases["qualification_saved_action_word_checks"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            action_record = dict(frozen_actions(selected, augmented), index=index, split=case["split"])
            stream.write(action_record)
            phases["compact_stream_output"] += time.process_time() - checkpoint
            encoded, exact = {}, {}
            for law_name in ("learned", "independent"):
                checkpoint = time.process_time()
                law = learned if law_name == "learned" else value_core.parse_law(world["raw_laws"][law_name], world["states"], world["masks"])
                if law_name == "independent":
                    for position, mask in enumerate(world["masks"]):
                        for action in (1, 2, 3):
                            if mask[action]:
                                require(sorted((child, fee) for probability, child, fee in law["edges"][position][action]) == sorted((child, fee) for probability, child, fee in learned["edges"][position][action]), "CROSS_LAW_FEE_TOPOLOGY")
                posterior = [Fraction(value) for value in world["raw_laws"][law_name]["posterior"]]
                phases["exact_other_law_parsing_and_topology"] += time.process_time() - checkpoint
                checkpoint = time.process_time()
                distributions, aliases = evaluate_law(law, posterior, augmented, selected, risk.bounded, counts)
                exact[law_name] = (distributions, aliases)
                phases["exact_PMF_execution_with_action_dedup"] += time.process_time() - checkpoint
                checkpoint = time.process_time()
                encoded[law_name] = dict(distributions=[encoded_distribution(value) for value in distributions], aliases=aliases)
                phases["compact_stream_output"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            expected = json.loads(gzip.decompress(member(saved_root, pmf_case)))
            require(expected["name"] == case["name"] and expected["split"] == case["split"], "PMF_SOURCE_BINDING")
            for law_name, (distributions, aliases) in exact.items():
                for label in LABELS:
                    compare_distribution(distributions[aliases[label]], expected["laws"][law_name][label])
                    counts["exact_label_law_comparisons"] += 1
            phases["qualification_reference_PMF_reads_and_exact_comparisons"] += time.process_time() - checkpoint
            checkpoint = time.process_time()
            stream.write(dict(type="pmfs", index=index, split=case["split"], laws=encoded))
            phases["compact_stream_output"] += time.process_time() - checkpoint
            receipts.append(dict(index=index, split=case["split"], action_sha256=hashlib.sha256(wire(action_record)).hexdigest(), PMF_sha256=hashlib.sha256(wire(encoded)).hexdigest(), original_world=case["world"]["sha256"], original_action=action_case["action"]["sha256"], original_PMFS=pmf_case["sha256"]))
            counts["worlds_completed"] += 1
            if counts["worlds_completed"] % 16 == 0:
                progress = dict(worlds_completed=counts["worlds_completed"], CPU_seconds=time.process_time(), phase_CPU_seconds=dict(phases), exact_unique_PMFS=counts["exact_unique_PMF_computations"])
                with (output / "PROGRESS.public.jsonl").open("ab") as target:
                    target.write(wire(progress))
                print(json.dumps(progress, sort_keys=True), flush=True)
    finally:
        stream.close()
        result["retained_stream"] = pin(read(output / "EXACT_STREAM.private.jsonl.gz"))
        result["stream_records"] = stream.rows
        result["logical_stream_bytes"] = stream.logical_bytes
    save(output / "WORLD_RECEIPTS.private.json", receipts)
    require(counts["worlds_completed"] == 512 and counts["action_vectors_compared"] == 2048 and counts["exact_label_law_comparisons"] == 4096, "COMPLETE_QUALIFICATION")
    require(counts["exact_unique_PMF_computations"] + counts["whole_action_PMF_aliases"] == 4096, "DEDUPE_ACCOUNTING")
    require(counts["full_original_Actor_predict_calls"] == historical["counts"]["fresh_original_Actor_predict_calls"], "FULL_ACTOR_COVERAGE")
    runtime_stages = [name for name in phases if not name.startswith("qualification_") and name != "source_and_runtime_validation"]
    runtime_cpu = sum(phases[name] for name in runtime_stages)
    result.update(completed=True, source_feature_AST=feature_pin, original_value_core_counts=dict(value_core.COUNTS), all_graph_bytes_equal=True, Actor_head_word_mismatches=0, hidden_word_hash_mismatches=0, parent_word_hash_mismatches=0, action_byte_mismatches=0, exact_PMF_mismatches=0, runtime_stages=runtime_stages, measured_evaluator_CPU_seconds=runtime_cpu, measured_CPU_seconds_per_world=runtime_cpu / 512, measured_worlds_per_CPU_second=512 / runtime_cpu, projected_68550_four_policy_CPU_hours=runtime_cpu * 68550 / 512 / 3600, historical_15_label_CPU_seconds=historical["CPU_seconds"], historical_68550_CPU_hours=historical["CPU_seconds"] * 68550 / 512 / 3600, projection_scope=protocol["cost_scope"], root_reachable_or_first_divergence_dedup=False)


def main(options):
    started = time.monotonic()
    root, output = Path(__file__).resolve().parent, options.output.resolve()
    require(output.is_relative_to(root), "OUTPUT_SCOPE")
    output.mkdir(exist_ok=False)
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    frozen = document(root / "SOURCE_FREEZE.json")
    inputs = document(root / "INPUTS.private.json", frozen["input_descriptor"])
    protocol = document(root / "PROTOCOL.json", frozen["own_sources"]["PROTOCOL.json"])
    preparation = document(root / "FREEZE_RESULT.public.json")
    ledger = root / "ATTEMPTS.public.jsonl"
    prior = [json.loads(line) for line in ledger.read_bytes().splitlines()] if ledger.exists() else []
    prior_cpu = preparation["CPU_seconds"] + sum(row["CPU_seconds"] for row in prior)
    prior_wall = preparation["wall_seconds"] + sum(row["wall_seconds"] for row in prior)
    available = math.floor(600 - prior_cpu)
    require(available >= 10 and prior_wall < 900, "CUMULATIVE_BUDGET")
    def interrupted(signum, frame):
        raise TimeoutError("RESOURCE_LIMIT")
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    resource.setrlimit(resource.RLIMIT_CPU, (available - 5, available))
    signal.alarm(max(1, math.floor(900 - prior_wall)))
    result = dict(completed=False, frozen_at_UTC=frozen["frozen_at_UTC"], source_freeze=pin(read(root / "SOURCE_FREEZE.json")), new_scientific_worlds=0, new_entropy=0, new_training_steps=0, new_cloud_dispatches=0, production_adoption=False, current_population_qualification=False)
    phases, counts = defaultdict(float), Counter()
    try:
        qualify(root, output, inputs, protocol, frozen, result, phases, counts)
        for name, expected in frozen["own_sources"].items():
            read(root / name, expected)
    except BaseException as error:
        code = str(error)
        result.update(completed=False, error_type=type(error).__name__, error_code=code if code.replace("_", "").isupper() and len(code) <= 80 else "EXECUTION_FAILURE")
        with (output / "FAILURE.private.txt").open("x") as stream:
            stream.write(traceback.format_exc())
    finally:
        signal.alarm(0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        cpu, wall = usage.ru_utime + usage.ru_stime, time.monotonic() - started
        result.update(CPU_seconds=cpu, wall_seconds=wall, cumulative_CPU_seconds=prior_cpu + cpu, cumulative_wall_seconds=prior_wall + wall, phase_CPU_seconds=dict(phases), counts=dict(counts), peak_rss_kib=usage.ru_maxrss, numeric_profile=frozen["numeric_profile"])
        result["completed"] = result["completed"] and prior_cpu + cpu <= 600 and prior_wall + wall <= 900
        result["command_exit"] = 0 if result["completed"] else 1
        save(output / "RESULT.public.json", result)
        with ledger.open("ab") as stream:
            stream.write(wire(dict(run=output.name, command_exit=result["command_exit"], CPU_seconds=cpu, wall_seconds=wall, source_freeze=result["source_freeze"], error_type=result.get("error_type"), error_code=result.get("error_code"), worlds_completed=counts["worlds_completed"])))
        print(json.dumps({name: result.get(name) for name in ("completed", "command_exit", "CPU_seconds", "wall_seconds", "cumulative_CPU_seconds", "measured_evaluator_CPU_seconds", "projected_68550_four_policy_CPU_hours", "error_type", "error_code", "counts")}, sort_keys=True), flush=True)
    return result["command_exit"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    sys.exit(main(parser.parse_args()))
