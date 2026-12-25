import argparse
import ast
import copy
from fractions import Fraction
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import resource
import sys
import time


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def original_functions(payload):
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[variable] = "1"
    import numpy
    names = {"validate_public", "initial", "legal", "due_request", "successor"}
    definitions = [node for node in ast.parse(payload).body
                   if isinstance(node, ast.FunctionDef) and node.name in names]
    assert len(definitions) == len(names)
    module = ast.Module(body=definitions, type_ignores=[])
    namespace = {"np": numpy, "copy": copy, "Path": Path,
                 "SCHEMA": "joint-current-at-due-fixed-deadline-v1"}
    exec(compile(module, "pinned_original_control_definitions", "exec"), namespace)
    return namespace, identity(ast.dump(module, include_attributes=False).encode())


def domain_values(domain):
    return (Fraction(max(domain["prices"])), Fraction(domain["repair_price"]),
            Fraction(domain["latency_price"]), Fraction(max(domain["durations"])))


def arithmetic_cases(domain):
    maximum_read, repair_price, latency_price, maximum_duration = domain_values(domain)
    exact_bound = 3 * maximum_read + 3 * repair_price + 6 * latency_price * maximum_duration
    charge_values = {0.0, float(exact_bound)}
    for center in (0.0, 2.0 ** -20, 0.001, 0.1, 0.25, 0.5, 1.0, float(exact_bound)):
        for charge in (math.nextafter(center, -math.inf), center, math.nextafter(center, math.inf)):
            if 0 <= charge <= float(exact_bound) + 2.0 ** -40:
                charge_values.add(charge)
    unit_error = Fraction(1, 1 << 52)
    largest_error = Fraction()
    subtraction_witness = None
    cases = 0
    for charge, duration, special in itertools.product(sorted(charge_values), domain["durations"],
                                                       [None, *domain["prices"], domain["repair_price"]]):
        special_value = 0.0 if special is None else special
        intermediate = charge if special is None else charge + special
        product = domain["latency_price"] * duration
        following = intermediate + product
        edge_fee = following - charge
        exact_increment = Fraction(special_value) + latency_price * Fraction(duration)
        errors = (Fraction(intermediate) - Fraction(charge) - Fraction(special_value),
                  Fraction(product) - latency_price * Fraction(duration),
                  Fraction(following) - Fraction(intermediate) - Fraction(product),
                  Fraction(edge_fee) - Fraction(following) + Fraction(charge))
        assert all(abs(error) <= unit_error for error in errors)
        assert 0 <= charge < 2 and 0 <= intermediate < 2 and 0 <= following < 2
        residual = Fraction(edge_fee) - exact_increment
        assert residual == sum(errors, Fraction())
        assert abs(residual) <= 4 * unit_error and edge_fee >= 0
        largest_error = max(largest_error, abs(residual))
        if errors[-1] and subtraction_witness is None and charge >= 0.001:
            subtraction_witness = {"before": charge.hex(), "after": following.hex(),
                                   "edge_fee": edge_fee.hex(), "subtraction_rounding": str(errors[-1])}
        cases += 1
    assert subtraction_witness is not None
    return {"local_arithmetic_cases": cases, "maximum_edge_error": str(largest_error),
            "nonzero_subtraction_rounding_witness": subtraction_witness}


def control_cases(functions, domain):
    result = {"control_traces": 0, "continuation_edges": 0, "terminal_no_fee_checks": 0,
              "maximum_edge_sum_error": Fraction(), "maximum_charge_error": Fraction(),
              "edge_sum_not_equal_charge_traces": 0, "maximum_repairs": 0}
    maximum_read, repair_price, latency_price, maximum_duration = domain_values(domain)
    exact_bound = 3 * maximum_read + 3 * repair_price + 6 * latency_price * maximum_duration
    for variant, delay, completion_kind, initial_wait in itertools.product(range(3), (1, 2), ("failure", "zero", "one"), (False, True)):
        durations = [domain["durations"][0 if variant == 0 else -1 if variant == 1 else index % len(domain["durations"])] for index in range(6)]
        prices = [domain["prices"][0 if variant == 0 else -1 if variant == 1 else index % len(domain["prices"])] for index in range(6)]
        public = {"schema": functions["SCHEMA"], "id": "independent-control-arithmetic", "deadline": 6,
                  "initial_budget": 3, "target_tick": 6, "duration": durations, "drive": [0] * 6,
                  "reliability": [min(domain["reliabilities"])] * 6, "read_price": prices,
                  "read_delay": [delay] * 6, "prior_distance": 0.125,
                  "latency_price": domain["latency_price"], "repair_price": domain["repair_price"],
                  "failure_probability": domain["failure_probability"],
                  "packets": ["unused_" + str(index) + ".json" for index in range(6)], "packet_sha256": ["0" * 64] * 6}
        state = functions["initial"](public)
        reads = repairs = failures = 0
        exact_fee = edge_sum = Fraction()
        while True:
            assert 0 <= repairs <= failures <= reads <= 3
            assert failures - repairs == int(state["broken"]) and state["budget"] == 3 - reads
            assert not state["broken"] or state["pending"] is None
            assert not state["terminal"] and 0 <= state["tick"] <= 6
            assert abs(Fraction(state["charges"]) - exact_fee) <= 18 * Fraction(1, 1 << 52)
            assert abs(edge_sum - exact_fee) <= 24 * Fraction(1, 1 << 52)
            for terminal_action in (0, 4, 5):
                terminal = functions["successor"](public, state, terminal_action)
                assert terminal["terminal"] and terminal["pending"] is None
                assert terminal["charges"].hex() == state["charges"].hex() and terminal["tick"] == state["tick"]
                result["terminal_no_fee_checks"] += 1
            if state["tick"] == 6:
                break
            legal = functions["legal"](public, state)
            action = 1 if initial_wait and state["tick"] == 0 else 3 if state["broken"] else 2 if legal[2] else 1
            due = functions["due_request"](public, state, action)
            completion = None if due is None else {"observation_tick": due}
            if completion is not None:
                completion.update({"failure": True} if completion_kind == "failure" else {"observation": int(completion_kind == "one")})
            following = functions["successor"](public, state, action, completion)
            exact_increment = latency_price * Fraction(durations[state["tick"]])
            exact_increment += Fraction(prices[state["tick"]]) if action == 2 else repair_price if action == 3 else Fraction()
            edge_fee = following["charges"] - state["charges"]
            assert abs(Fraction(edge_fee) - exact_increment) <= 4 * Fraction(1, 1 << 52)
            exact_fee += exact_increment
            edge_sum += Fraction(edge_fee)
            reads += action == 2
            repairs += action == 3
            failures += completion is not None and completion.get("failure", False)
            state = following
            result["continuation_edges"] += 1
        assert exact_fee <= exact_bound and edge_sum <= exact_bound + Fraction(1, 1 << 40)
        result["maximum_charge_error"] = max(result["maximum_charge_error"], abs(Fraction(state["charges"]) - exact_fee))
        result["maximum_edge_sum_error"] = max(result["maximum_edge_sum_error"], abs(edge_sum - exact_fee))
        result["edge_sum_not_equal_charge_traces"] += edge_sum != Fraction(state["charges"])
        result["maximum_repairs"] = max(result["maximum_repairs"], repairs)
        result["control_traces"] += 1
    assert result["maximum_repairs"] == 3
    for key in ("maximum_charge_error", "maximum_edge_sum_error"):
        result[key] = str(result[key])
    return result


def width_cases(upper_loss):
    thresholds = [Fraction(-1), Fraction(), upper_loss - Fraction(1, 1024), upper_loss,
                  upper_loss + Fraction(1, 1024), Fraction(3)]
    cases = 0
    constant_nonzero = 0
    for parent_eta, candidate_eta, parent_loss, candidate_loss in itertools.product(thresholds, thresholds, (-Fraction(1), upper_loss), (-Fraction(1), upper_loss)):
        lower = parent_eta - candidate_eta - 20 * max(upper_loss - candidate_eta, Fraction())
        upper = parent_eta - candidate_eta + 20 * max(upper_loss - parent_eta, Fraction())
        coordinate = parent_eta - candidate_eta + 20 * (max(parent_loss - parent_eta, Fraction()) - max(candidate_loss - candidate_eta, Fraction()))
        assert lower <= coordinate <= upper
        assert upper - lower == 20 * (max(upper_loss - parent_eta, Fraction()) + max(upper_loss - candidate_eta, Fraction()))
        if parent_eta >= upper_loss and candidate_eta >= upper_loss:
            assert upper == lower == coordinate == parent_eta - candidate_eta
            constant_nonzero += coordinate != 0
        cases += 1
    assert constant_nonzero > 0
    return {"risk_coordinate_endpoint_cases": cases, "zero_width_nonzero_constant_cases": constant_nonzero}


def run(options):
    bindings = {"audit/qualify.py": options.audit / "qualify.py",
                "audit/DERIVATION.zh.md": options.audit / "DERIVATION.zh.md",
                "audit/SOURCE_FREEZE.json": options.audit / "run1/SOURCE_FREEZE.json",
                "audit/RESULT.public.json": options.audit / "run1/RESULT.public.json",
                "joint_task.py": options.reference / "joint_task.py",
                "joint_protocol.json": options.reference / "joint_protocol.json",
                "run_kaggle_holdout.py": options.reference / "run_kaggle_holdout.py",
                "run_audit.py": options.reference / "run_audit.py",
                "fresh_interfaces_4304.py": options.materials / "fresh_interfaces_4304.py",
                "proposal_adapter.py": options.materials / "source_closure/selected/event/source/pinned_proposal_adapter.py",
                "context_loader.py": options.materials / "source_closure/selected/event/inputs/vendor/original.py",
                "SOURCE_IDENTITY.json": options.materials / "source_closure/SOURCE_IDENTITY.json",
                "value_core.py": options.materials / "evaluator/value_core.py",
                "risk_graph.py": options.risk_source,
                "fresh_worlds.py": options.fresh_source / "worlds.py",
                "fresh2_protocol.json": options.fresh_source.parent / "fresh_evaluation_v2/PROTOCOL.json",
                "fresh2_run.py": options.fresh_source.parent / "fresh_evaluation_v2/run.py"}
    preflight = json.loads(options.preflight.read_bytes())
    raw = {name: path.read_bytes() for name, path in bindings.items()}
    pins = {name: identity(payload) for name, payload in raw.items()}
    assert pins == preflight["source_pins"] and identity(Path(__file__).read_bytes()) == preflight["review_source"]
    freeze = json.loads(raw["audit/SOURCE_FREEZE.json"])
    saved = json.loads(raw["audit/RESULT.public.json"])
    assert saved["completed"] and saved["source_freeze"] == pins["audit/SOURCE_FREEZE.json"]
    assert freeze["executable"] == pins["audit/qualify.py"] and freeze["proof_document"] == pins["audit/DERIVATION.zh.md"]
    assert freeze["source_files"] == saved["source_files"] == {name: pins[name] for name in freeze["source_files"]}
    functions, function_ast = original_functions(raw["joint_task.py"])
    assert function_ast == freeze["function_ast"]
    source_identity = json.loads(raw["SOURCE_IDENTITY.json"])
    for name in freeze["source_files"]:
        assert source_identity["files"]["selected/event/inputs/original_sources/" + name] == pins[name]
    assert source_identity["files"]["selected/event/inputs/original_sources/run_audit.py"] == pins["run_audit.py"]
    assert source_identity["files"]["selected/event/source/pinned_proposal_adapter.py"] == pins["proposal_adapter.py"]
    assert source_identity["files"]["selected/event/inputs/vendor/original.py"] == pins["context_loader.py"]
    fresh_protocol = json.loads(raw["fresh2_protocol.json"])
    assert fresh_protocol["source_interface"] == pins["fresh_interfaces_4304.py"]
    assert fresh_protocol["original_source_identity"] == pins["SOURCE_IDENTITY.json"]
    assert fresh_protocol["source_reuse"]["worlds.py"] == pins["fresh_worlds.py"]
    assert pins["risk_graph.py"]["sha256"] == "0e0fb02c2a300b6e661f01e42efd78ce8ec0f85b4f1b521d7c1e280f66aa4c4a"
    assert pins["value_core.py"]["sha256"] == "2f0127f8c9207a15047ec1a46fb6ecefcede8eab64f24c9f616bb2d701c0e82f"
    assert b'fee = after["charges"] - state["charges"]' in raw["run_audit.py"]
    assert b"next_fee = bounded(fee+edge_fee)" in raw["risk_graph.py"]
    assert b"payoff[-1-fee]" in raw["risk_graph.py"]
    protocol = json.loads(raw["joint_protocol.json"])
    result = {"domains": {}, "original_128_fixture_sweep_rerun": False,
              "all_source_pins_before_checks": pins, "review_source": identity(Path(__file__).read_bytes())}
    for label, field in (("iid", "train_domain"), ("ood", "ood_domain")):
        domain = protocol[field]
        assert set(domain["delays"]) == {1, 2}
        maximum_read, repair_price, latency_price, maximum_duration = domain_values(domain)
        exact_fee_bound = 3 * maximum_read + 3 * repair_price + 6 * latency_price * maximum_duration
        allowance = Fraction(1, 1 << 40)
        assert 24 * Fraction(1, 1 << 52) < allowance and exact_fee_bound + 18 * Fraction(1, 1 << 52) < 2
        upper_loss = 1 + exact_fee_bound + allowance
        assert Fraction(saved["domains"][label]["exact_fee_bound_before_rounding"]) == exact_fee_bound
        assert Fraction(saved["domains"][label]["loss_upper"]) == upper_loss
        assert Fraction(saved["domains"][label]["paired_mean_width"]) == 2 * (upper_loss + 1)
        result["domains"][label] = {"exact_fee_bound": str(exact_fee_bound), "loss_upper": str(upper_loss),
                                   **arithmetic_cases(domain), **control_cases(functions, domain), **width_cases(upper_loss)}
    assert all(path.read_bytes() == raw[name] for name, path in bindings.items())
    result.update({"completed": True, "source_bytes_unchanged": True, "source_induction_bound_valid": True,
                   "new_scientific_worlds": 0, "Actor_calls": 0, "policy_PMFS": 0, "rng_calls": 0,
                   "population_or_power_qualification": False,
                   "run1_gaps": ["Charge error checked but edge-difference error not executed in original qualifier",
                                 "Original source-fee freeze excludes graph/proposal/PMF binding; this review adds a later binding, without changing history"],
                   "scope": "Independent exact local arithmetic, deterministic control traces, static source review; no science pipeline"})
    return result


def main():
    parser = argparse.ArgumentParser()
    for option in ("reference", "audit", "materials", "risk-source", "fresh-source", "preflight"):
        parser.add_argument("--" + option, type=Path, required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (15, 18))
    started_cpu = time.process_time()
    try:
        result = run(options)
    except Exception as error:
        result = {"completed": False, "error_type": type(error).__name__, "error": str(error)}
    result["CPU_seconds"] = time.process_time() - started_cpu
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
