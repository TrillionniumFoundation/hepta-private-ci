"""Exact containment, budget prefixes, stopping and malformed-input checks."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from bounded_action import plan
from qualification_cases import cases, reject, stage_cap
from research.cell_system_audit_20261223.finite_future_v1.finite_future import loss, plan as full_plan, transition
from research.cell_system_audit_20261223.moment_future_v1.moment_future import from_belief
SOURCES = ("THEORY_ZH.md", "PROTOCOL.json", "REFERENCE_PINS.json", "bounded_action.py",
           "qualification_cases.py", "qualify.py")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def require(condition, message):
    if not condition:
        raise AssertionError(message)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    report = dict(schema="hepta.bounded-action.qualification.v1", status="FAIL", records=[],
                  reference_runs=[], new_training=0, T_D_E_reads=0, native_calls=0, owner_calls=0,
                  python=sys.version, platform=platform.platform())
    try:
        frozen = {n: sha(HERE / n) for n in SOURCES}
        pins = json.loads((HERE / "REFERENCE_PINS.json").read_bytes())
        for name, pin in pins.items():
            data = (HERE.parent / name).read_bytes()
            require(len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"], "reference identity")
        protocol = json.loads((HERE / "PROTOCOL.json").read_bytes())
        prior_protocol = json.loads((HERE.parent / "unnormalized_moment_v1/PROTOCOL.json").read_bytes())
        prior = json.loads((HERE.parent / "unnormalized_moment_v1/QUALIFICATION.json").read_bytes())
        snapshot = args.output / "source_snapshot"
        snapshot.mkdir()
        for name in SOURCES:
            (snapshot / name).write_bytes((HERE / name).read_bytes())
        dataset = cases(prior_protocol)
        require(len(dataset) == protocol["reference_case_count"] == len(prior["reference_runs"]), "25 fixed references")
        original = repr(dataset)
        count, references, kwargs_list = 0, [], []

        def measure(case_id, group, kwargs, reference_costs, reference_action, mass,
                    budget, *, epsilon=F(0), early=False, storage=100000):
            nonlocal count
            inputs = dict(kwargs, root_mass=mass, max_expansions=budget, max_nodes=storage,
                          max_work=protocol["max_work"], epsilon=epsilon, stop_when_decided=early)
            before = repr(inputs)
            wall, local_cpu = time.perf_counter_ns(), time.process_time_ns()
            actual = plan(**inputs)
            elapsed = dict(wall_ns=time.perf_counter_ns()-wall, process_cpu_ns=time.process_time_ns()-local_cpu)
            require(repr(inputs) == before, "planner input mutated")
            counters = dict(actual.counters)
            require(counters["expansions"] <= budget and counters["allocated_nodes"] <= storage
                    and counters["work_units"] <= protocol["max_work"], "logical resource bounds")
            require(len(actual.expanded_order) == counters["expansions"]
                    and len(set(actual.expanded_order)) == len(actual.expanded_order), "unique expansion sequence")
            require(actual.candidate == min(range(3), key=actual.upper.__getitem__), "smallest minimal upper index")
            expected = tuple(mass * value for value in reference_costs)
            require(all(lo <= q <= hi for lo, q, hi in zip(actual.lower, expected, actual.upper, strict=True)),
                    "exact full-posterior cost containment")
            require(actual.candidate_gap_upper == actual.upper[actual.candidate]-min(actual.lower), "reported gap")
            if mass:
                candidate_regret = (expected[actual.candidate]-min(expected))/mass
                require(actual.positive_mass and candidate_regret <= actual.normalized_regret_upper,
                        "true candidate regret within bound")
                tie_condition = all(actual.upper[actual.candidate] < actual.lower[b] if b < actual.candidate
                                    else actual.upper[actual.candidate] <= actual.lower[b]
                                    for b in range(3) if b != actual.candidate)
                if actual.status == "exact_action":
                    require(tie_condition and actual.action == reference_action and candidate_regret == 0
                            and actual.normalized_regret_upper == 0, "exact reference tie choice")
                elif actual.status == "epsilon_action":
                    require(not tie_condition and epsilon > 0 and actual.action == actual.candidate
                            and candidate_regret <= actual.normalized_regret_upper <= epsilon, "epsilon choice bound")
                else:
                    require(actual.status == "unresolved" and actual.action is None and not tie_condition,
                            "unresolved result exposes no choice")
            else:
                require(actual.status == "formal_zero" and actual.action == 0 and not actual.positive_mass
                        and actual.lower == actual.upper == (F(0),)*3 and actual.normalized_regret_upper is None,
                        "formal zero measure")
                candidate_regret = None
            count += 1
            report["records"].append(dict(call=count, case_id=case_id, group=group, root_mass=str(mass),
                budget=budget, epsilon=str(epsilon), max_nodes=storage, stop_when_decided=early,
                status=actual.status, stop_reason=actual.stop_reason, action=actual.action, candidate=actual.candidate,
                lower=list(map(str, actual.lower)), upper=list(map(str, actual.upper)),
                reference_costs=list(map(str, expected)), reference_action=reference_action,
                true_candidate_regret=None if candidate_regret is None else str(candidate_regret),
                candidate_gap_upper=str(actual.candidate_gap_upper),
                normalized_regret_upper=None if actual.normalized_regret_upper is None else str(actual.normalized_regret_upper),
                expanded_order=actual.expanded_order, counters=counters, execution_cost=elapsed))
            return actual

        for case_id, (row, horizon, cost, discount, normal_mass) in enumerate(dataset):
            name, model, full, memory, payload = row
            kwargs = dict(model=model, belief=from_belief(full, model.payload_scale), memory=memory,
                          payload=payload, future_steps=horizon, cost=cost, discount=discount)
            kwargs_list.append(kwargs)
            wall, local_cpu = time.perf_counter_ns(), time.process_time_ns()
            reference = full_plan(model, full, memory, payload, future_steps=horizon, cost=cost, discount=discount)
            references.append(reference)
            old = prior["reference_runs"][case_id]
            require((name, horizon, str(cost), str(discount)) == (old["case"], old["future_steps"], old["cost"], old["discount"])
                    and reference.costs == tuple(F(v) for v in old["costs"]) and reference.action == old["action"],
                    "pinned earlier exact costs unchanged")
            report["reference_runs"].append(dict(case_id=case_id, case=name, horizon=horizon,
                cost=str(cost), discount=str(discount), action=reference.action, costs=list(map(str, reference.costs)),
                wall_ns=time.perf_counter_ns()-wall, process_cpu_ns=time.process_time_ns()-local_cpu))
            baseline = {}
            masses = list(map(F, protocol["base_masses"])) if case_id < 22 else [normal_mass]
            for mass in masses:
                previous = None
                for budget in protocol["prefix_budgets"]:
                    result = measure(case_id, "prefix", kwargs, reference.costs, reference.action, mass, budget)
                    if previous is not None:
                        require(all(a <= b for a,b in zip(previous.lower, result.lower, strict=True))
                                and all(a >= b for a,b in zip(previous.upper, result.upper, strict=True)), "prefix monotonicity")
                    previous = result
                    if mass == masses[0]:
                        baseline[budget] = result
                    elif case_id < 22:
                        first = baseline[budget]
                        require(result.lower == tuple(mass*v for v in first.lower)
                                and result.upper == tuple(mass*v for v in first.upper)
                                and result.expanded_order == first.expanded_order and result.status == first.status
                                and result.action == first.action, "positive-mass homogeneity")
                require(previous.stop_reason == "tree_exhausted" and previous.lower == previous.upper
                        == tuple(mass*v for v in reference.costs), "largest frozen budget completes finite case")
            for epsilon in map(F, protocol["early_stop_epsilons"]):
                chosen = measure(case_id, "early_stop", kwargs, reference.costs, reference.action, normal_mass,
                                 protocol["prefix_budgets"][-1], epsilon=epsilon, early=True)
                require(chosen.action is not None, "fixed case reaches a justified action")
        for horizon in protocol["zero_plan"]["horizons"]:
            for budget in protocol["zero_plan"]["budgets"]:
                measure(horizon, "zero_mass", kwargs_list[horizon], references[horizon].costs,
                        references[horizon].action, F(0), budget)
        for limit in protocol["storage_plan"]["max_nodes"]:
            result = measure(2, "storage_limit", kwargs_list[2], references[2].costs, references[2].action,
                             F(1), protocol["storage_plan"]["max_expansions"], storage=limit)
            require(result.stop_reason == "storage_limit" and dict(result.counters)["expansions"] == 0,
                    "storage exhaustion publishes no partial root expansion")
        zero_work, row = dict(kwargs_list[0], cost=F(0)), dataset[0][0]
        literal = []
        for action in range(3):
            after, _ = transition(row[3], action, row[4])
            literal.append(sum((p*loss(after, hidden.ideal, row[1].payload_scale) for hidden,p in row[2].mass), F(0)))
        chosen = measure(0, "epsilon_zero_work", zero_work, tuple(literal), min(range(3), key=literal.__getitem__),
                         F(1), 0, epsilon=F(1), early=True)
        require(chosen.status == "epsilon_action" and dict(chosen.counters)["expansions"] == 0,
                "explicit loose-error-budget branch")
        report["stage_cap"] = stage_cap(require)
        require(report["stage_cap"]["cases"] == protocol["stage_cap_literal_cases"], "1800 fixed literal comparisons")
        report["rejections"] = reject(plan, kwargs_list[0], protocol["rejections"], require)
        require(count == protocol["legal_calls"], "fixed legal call count")
        require(repr(dataset) == original, "all inputs unchanged")
        require(frozen == {n:sha(HERE/n) for n in SOURCES}, "scientific source unchanged")
        require(all(sha(HERE.parent/n) == p["sha256"] for n,p in pins.items()), "references unchanged")
        report.update(status="PASS", legal_calls=count, full_reference_calls=len(references),
            cost_containment_checks=3*count, input_mutations=0, exact_interval_violations=0,
            source_files=frozen, reference_files=pins,
            scope="Finite model interval correctness/logical budgets, no wall speedup/model adequacy/native/RSI claim")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report.update(wall_ns=time.perf_counter_ns()-started, process_cpu_ns=time.process_time_ns()-cpu)
        with (args.output/"QUALIFICATION.json").open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps({k:report[k] for k in ("status","legal_calls","cost_containment_checks","wall_ns","error") if k in report}))

if __name__ == "__main__":
    main()
