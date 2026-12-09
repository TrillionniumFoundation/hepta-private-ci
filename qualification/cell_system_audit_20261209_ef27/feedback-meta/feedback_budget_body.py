"""Finite, native-receipt feedback-budget preflight; not a production agent.

This body is embedded after SOURCE_BUNDLE and PROTOCOL by build_feedback_job.py.
The default and only mode is bounded preflight. No confirmation campaign runs.
"""

import argparse
import base64
import collections
from fractions import Fraction
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import random
import resource
import shutil
import subprocess
import sys
import tarfile
import time
import traceback

PERMUTATIONS = tuple(itertools.permutations(range(5)))
EMPTY = (-1,) * 5
DENOMINATOR = 256
ALIASES = tuple("tool." + c for c in "abcde")
LEDGER = collections.Counter()
OBJECTIVES = []
SEARCHES = []
NATIVE = []
FACTORIES = []


def canonical(value):
    def encode(x):
        if isinstance(x, Fraction):
            return dict(numerator=x.numerator, denominator=x.denominator, decimal=float(x))
        raise TypeError(type(x).__name__)
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, default=encode) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = canonical(value)
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return dict(path=path.name, bytes=len(raw), sha256=digest(raw))


def children_cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def import_source(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def install_sources(out):
    vendor = out / "vendor"
    vendor.mkdir()
    for name, item in sorted(SOURCE_BUNDLE.items()):
        raw = base64.b64decode(item["base64"], validate=True)
        if digest(raw) != item["sha256"]:
            raise ValueError("source bundle hash mismatch: " + name)
        (vendor / name).write_bytes(raw)
    sys.path.insert(0, str(vendor))
    common = import_source(vendor / "common.py", "common")
    # The unchanged original module reads argv[2] once to locate its owner root.
    original_argv = sys.argv
    sys.argv = ["native_owner_source", "preflight", str(out)]
    try:
        owner = import_source(vendor / "run.py", "native_owner_source")
    finally:
        sys.argv = original_argv
    meta = import_source(vendor / "meta_fit.py", "native_meta_fit_source")
    return owner, common, meta


def rng_for(master, label):
    return random.Random(hashlib.sha256(master + b"\0" + label.encode()).digest())


def make_family(master, phase, index, backend, anchors):
    rng = rng_for(master, f"family:{phase}:{index}:{backend}")
    masses = [1] * len(PERMUTATIONS)
    extra = {1: (480,), 2: (360, 120), 3: (240, 160, 80)}[anchors]
    for chosen, count in zip(rng.sample(range(120), anchors), extra, strict=True):
        masses[chosen] += count
    base = rng.choice({1: (8, 16, 32), 2: (12, 24, 48), 3: (10, 20, 40)}[anchors])
    result = dict(id=f"{phase}-{index}-{backend}", phase=phase, backend=backend,
        prior_masses=masses, query_cost_units=[base * rng.choice((1, 2, 3)) for _ in range(5)],
        cost_denominator=DENOMINATOR, goal=rng.randrange(5), max_probes=4,
        prior_family=f"{anchors}-anchor-plus-uniform", prior_total_mass=sum(masses))
    if sum(masses) != 600 or min(masses) < 1:
        raise AssertionError("closed public prior family changed")
    return result


def make_world(out, owner, common, master, family, index):
    """Real immutable Git/ZIP/Decimal fixtures and 10 actual owner operations."""
    uid = family["id"] + f"-w{index}"
    rng = rng_for(master, "world:" + uid)
    permutation = rng.choices(PERMUTATIONS, weights=family["prior_masses"], k=1)[0]
    parent = out / "private" / uid
    parent.mkdir()
    wall, cpu, child = time.perf_counter(), time.process_time(), children_cpu()
    phases = {}
    for phase in ("support", "query"):
        meta, targets, description = owner.inputs(family["backend"], parent / phase, rng)
        if len(set(targets)) != 5:
            raise AssertionError("native fixture no longer identifies its five output contracts")
        receipts = {}
        for alias, operation in enumerate(permutation):
            before_cpu, before_child = time.process_time(), children_cpu()
            receipt = owner.observed(uid, phase, ALIASES[alias], common.call(family["backend"], meta, operation))
            receipt.update(family=family["id"], phase=phase, root_cpu_seconds=time.process_time()-before_cpu,
                complete_reaped_child_cpu_seconds=children_cpu()-before_child,
                native_call_id=len(NATIVE), actual_source_method="run.observed -> common.call")
            if receipt["output"] != targets[operation] or receipt["exit"] != 0:
                raise AssertionError("native owner returned a result inconsistent with its independent fixture contract")
            receipt["sha256"] = digest(canonical(receipt))
            receipts[alias] = receipt
            NATIVE.append(receipt)
            with (out / "NATIVE-OWNER-OPERATIONS.jsonl").open("ab") as journal:
                journal.write(canonical(receipt))
                journal.flush()
                os.fsync(journal.fileno())
            LEDGER["physical_owner_operations"] += 1
        phases[phase] = dict(metadata=meta, expected_operation_outputs=targets, description=description, receipts=receipts)
    FACTORIES.append(dict(world=uid, family=family["id"], root_cpu_seconds=time.process_time()-cpu,
        complete_reaped_child_cpu_seconds=children_cpu()-child, wall_seconds=time.perf_counter()-wall,
        native_operations=10, setup_included=True, immutable_fixture=True))
    return dict(id=uid, family=family, phases=phases, owner_permutation=list(permutation))


class Belief:
    """Exact integer posterior and Bellman calculation for the NEW finite task."""
    def __init__(self, family):
        self.family = family
        self.state_cache = {}
        self.feature_cache = {}
        self.bayes_cache = {}

    def state(self, observed):
        if observed not in self.state_cache:
            ids = tuple(i for i, p in enumerate(PERMUTATIONS)
                if all(v < 0 or p[a] == v for a, v in enumerate(observed)))
            mass = sum(self.family["prior_masses"][i] for i in ids)
            if not ids or mass <= 0:
                raise AssertionError("unreachable posterior")
            target = tuple(sum(self.family["prior_masses"][i] for i in ids
                if PERMUTATIONS[i][a] == self.family["goal"]) for a in range(5))
            action = max(range(5), key=lambda a: (target[a], -a))
            self.state_cache[observed] = ids, mass, target, action
        return self.state_cache[observed]

    def branches(self, observed, alias):
        if observed[alias] >= 0:
            raise AssertionError("query cannot rebuy an observed alias")
        ids = self.state(observed)[0]
        result = []
        for outcome in sorted({PERMUTATIONS[i][alias] for i in ids}):
            child = list(observed)
            child[alias] = outcome
            result.append(tuple(child))
        return result

    def features(self, observed, alias):
        key = observed, alias
        if key not in self.feature_cache:
            _, mass, target, _ = self.state(observed)
            best_sum = 0
            post_purity = Fraction(0)
            for child in self.branches(observed, alias):
                _, branch_mass, branch_target, _ = self.state(child)
                best_sum += max(branch_target)
                post_purity += Fraction(sum(v*v for v in branch_target), mass * branch_mass)
            success_gain = Fraction(best_sum - max(target), mass)
            purity_gain = post_purity - Fraction(sum(v*v for v in target), mass*mass)
            self.feature_cache[key] = success_gain, purity_gain
        return self.feature_cache[key]

    def bayes(self, observed):
        if observed not in self.bayes_cache:
            _, mass, target, answer = self.state(observed)
            # This is mass times reward in units of 1/256; every operation is integer.
            best_value, best_action = DENOMINATOR * max(target), ("answer", answer)
            if sum(v >= 0 for v in observed) < self.family["max_probes"]:
                for alias in range(5):
                    if observed[alias] >= 0:
                        continue
                    value = -self.family["query_cost_units"][alias] * mass
                    value += sum(self.bayes(child)[0] for child in self.branches(observed, alias))
                    if value > best_value:
                        best_value, best_action = value, ("probe", alias)
            self.bayes_cache[observed] = best_value, best_action
        return self.bayes_cache[observed]

    def decide(self, observed, arm, theta=None):
        _, _, target, answer = self.state(observed)
        count = sum(v >= 0 for v in observed)
        if arm == "bayes":
            return self.bayes(observed)[1]
        if arm == "zero" or count >= self.family["max_probes"]:
            return "answer", answer
        if arm == "full":
            return "probe", next(a for a in range(5) if observed[a] < 0)
        if arm == "voi":
            beta, mixture, cap = Fraction(1), Fraction(0), 4
        elif arm == "learned":
            if theta is None or len(theta) != 3 or any(type(v) is not int or not 0 <= v < 4 for v in theta):
                raise ValueError("closed three-coordinate policy required")
            beta = (Fraction(1, 2), Fraction(1), Fraction(2), Fraction(4))[theta[0]]
            mixture = (Fraction(0), Fraction(1, 4), Fraction(1, 2), Fraction(1))[theta[1]]
            cap = (0, 1, 2, 4)[theta[2]]
        else:
            raise ValueError("closed arm required")
        if count >= cap:
            return "answer", answer
        best, chosen = Fraction(0), None
        for alias in range(5):
            if observed[alias] >= 0:
                continue
            gain, purity = self.features(observed, alias)
            value = (1-mixture)*gain + mixture*purity - beta*Fraction(self.family["query_cost_units"][alias], DENOMINATOR)
            if value > best:
                best, chosen = value, alias
        return ("answer", answer) if chosen is None else ("probe", chosen)


def replay(world, arm, theta=None):
    """Training on paid ORIGINAL immutable receipts, with every lookup charged."""
    belief = Belief(world["family"])
    observed, cost, trace = EMPTY, 0, []
    while True:
        operation, alias = belief.decide(observed, arm, theta)
        LEDGER["replay_policy_decisions"] += 1
        phase = "support" if operation == "probe" else "query"
        view = world["phases"][phase]
        receipt = view["receipts"][alias]
        outcome = view["expected_operation_outputs"].index(receipt["output"])
        LEDGER["original_receipt_replay_lookups"] += 1
        trace.append(dict(operation=operation, alias=alias, observed_operation=outcome, receipt_sha256=receipt["sha256"]))
        if operation == "answer":
            success = int(outcome == world["family"]["goal"])
            return Fraction(success)-Fraction(cost, DENOMINATOR), trace
        cost += world["family"]["query_cost_units"][alias]
        updated = list(observed)
        updated[alias] = outcome
        observed = tuple(updated)


def score(theta, worlds, tag):
    cpu, wall = time.process_time(), time.perf_counter()
    start_lookups = LEDGER["original_receipt_replay_lookups"]
    values, traces = [], []
    for world in worlds:
        value, trace = replay(world, "learned", theta)
        values.append(value)
        traces.append(dict(world=world["id"], value=value, trace=trace))
    objective = -sum(values, Fraction(0))/len(values)
    OBJECTIVES.append(dict(id=len(OBJECTIVES), tag=tag, theta=list(theta), objective=objective,
        worlds=len(worlds), replay_lookups=LEDGER["original_receipt_replay_lookups"]-start_lookups,
        root_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        traces=traces, physical_owner_operations=0, actual_function="new research score -> original receipt replay"))
    LEDGER["policy_objective_calls"] += 1
    return objective


def original_search(meta, operator, initial, objective, tag):
    calls = []
    cpu, wall = time.process_time(), time.perf_counter()
    def paid(candidate):
        value = objective(candidate)
        calls.append(dict(candidate=list(candidate), objective=value))
        return value
    selected, quality = meta.search(operator, initial, paid)
    if len(calls) != 7:
        raise AssertionError("the unchanged source no longer makes its declared seven calls")
    SEARCHES.append(dict(tag=tag, operator=list(operator), initial=list(initial), selected=list(selected),
        quality=quality, calls=calls, root_cpu_seconds=time.process_time()-cpu,
        wall_seconds=time.perf_counter()-wall, actual_source_function="meta_fit.search"))
    LEDGER["actual_source_search_invocations"] += 1
    LEDGER["actual_source_search_callback_calls"] += 7
    return tuple(selected), quality


def enumerate_policy(family, arm, theta=None):
    """All 120 permitted worlds, no sampled or native confirmation outcomes."""
    cpu, wall = time.process_time(), time.perf_counter()
    belief = Belief(family)
    traces, expected_success, expected_cost, expected_queries = [], 0, 0, 0
    for permutation, mass in zip(PERMUTATIONS, family["prior_masses"], strict=True):
        state, trace, cost, queries = EMPTY, [], 0, 0
        while True:
            operation, alias = belief.decide(state, arm, theta)
            outcome = permutation[alias]
            trace.append([operation, alias, outcome])
            if operation == "answer":
                success = int(outcome == family["goal"])
                expected_success += mass * success
                expected_cost += mass * cost
                expected_queries += mass * queries
                break
            cost += family["query_cost_units"][alias]
            queries += 1
            row = list(state)
            row[alias] = outcome
            state = tuple(row)
        traces.append(trace)
    total = sum(family["prior_masses"])
    result = dict(arm=arm, theta=None if theta is None else list(theta), total_prior_mass=total,
        expected_success=Fraction(expected_success, total), expected_paid_queries=Fraction(expected_queries, total),
        expected_query_cost=Fraction(expected_cost, total*DENOMINATOR),
        expected_utility=Fraction(DENOMINATOR*expected_success-expected_cost, total*DENOMINATOR),
        trajectory_sha256=digest(canonical(traces)), traces=traces, posterior_states=len(belief.state_cache),
        bellman_states=len(belief.bayes_cache), root_cpu_seconds=time.process_time()-cpu,
        wall_seconds=time.perf_counter()-wall, physical_owner_operations=0,
        computation_scope="exact finite-domain qualification, not deployment serving latency")
    if arm == "bayes":
        integer_value = belief.bayes(EMPTY)[0]
        if Fraction(integer_value, total*DENOMINATOR) != result["expected_utility"]:
            raise AssertionError("Bellman value and independent full-world policy sum disagree")
        result["bellman_root_integer_value"] = integer_value
    return result


def compare_traces(left, right):
    differing = [i for i, (a, b) in enumerate(zip(left["traces"], right["traces"], strict=True)) if a != b]
    witness = None
    if differing:
        i = differing[0]
        a, b = left["traces"][i], right["traces"][i]
        j = next(j for j, (x, y) in enumerate(itertools.zip_longest(a, b)) if x != y)
        witness = dict(permutation_index=i, permutation=PERMUTATIONS[i], common_prefix=a[:j],
            left_action=None if j >= len(a) else a[j], right_action=None if j >= len(b) else b[j])
    return dict(observationally_equal_on_all_120_worlds=not differing,
        differing_worlds=len(differing), first_difference=witness,
        exact_expected_utility_difference=left["expected_utility"]-right["expected_utility"])


def run(out):
    start_wall = time.perf_counter()
    out.mkdir()
    (out / "private").mkdir()
    raw_seed = os.urandom(32)
    (out / "SEED.bin").write_bytes(raw_seed)
    registration = dict(protocol=PROTOCOL, protocol_sha256=digest(canonical(PROTOCOL)),
        job_sha256=digest(Path(__file__).read_bytes()), seed_commitment=digest(raw_seed),
        execution_mode="preflight_only", confirmation_outcomes_generated=0,
        source_files={name:{k:v for k,v in item.items() if k != "base64"} for name,item in SOURCE_BUNDLE.items()})
    write(out / "REGISTRATION.json", registration)
    owner, common, meta = install_sources(out)
    development = []
    for stage, anchors in enumerate((1, 2)):
        block = []
        for index, backend in enumerate(("git", "zip", "decimal")):
            family = make_family(raw_seed, f"meta{stage}", index, backend, anchors)
            worlds = [make_world(out, owner, common, raw_seed, family, i) for i in range(6)]
            block.append(dict(family=family, support=worlds[:3], validation=worlds[3:]))
        development.append(block)
    write(out / "DEVELOPMENT-ORIGINALS.json", development)
    generations = [(0, 0, 0)]
    outer_trace = []
    for stage, families in enumerate(development):
        parent = generations[-1]
        current_outer = []
        def outer(candidate):
            losses, chosen = [], []
            for entry in families:
                key = entry["family"]["id"]
                theta, _ = original_search(meta, candidate, (1, 1, 1),
                    lambda t:score(t, entry["support"], f"{stage}:{key}:inner"), f"{stage}:{key}:operator-{candidate}")
                losses.append(score(theta, entry["validation"], f"{stage}:{key}:meta-validation"))
                chosen.append(list(theta))
            value = sum(losses, Fraction(0))/len(losses)
            current_outer.append(dict(candidate=list(candidate), chosen_policies=chosen, objective=value))
            LEDGER["outer_operator_objective_calls"] += 1
            return value
        child, quality = original_search(meta, parent, parent, outer, f"self-application-{stage}")
        generations.append(child)
        outer_trace.append(dict(parent=list(parent), child=list(child), quality=quality, evaluations=current_outer))
    write(out / "FROZEN-GENERATIONS.json", dict(generations=generations, actual_self_use=outer_trace,
        common_task_initial_policy=[1,1,1], new_transfer_families_seen=0, independent_science_n=0))
    transfer = []
    for index, backend in enumerate(("git", "zip", "decimal")):
        family = make_family(raw_seed, "fresh-family", index, backend, 3)
        # These support samples occur only after the improvement operators were frozen.
        support = [make_world(out, owner, common, raw_seed, family, i) for i in range(3)]
        chosen = {}
        for name, operator in zip(("M0","M1","M2"), generations, strict=True):
            theta, loss = original_search(meta, operator, (1,1,1),
                lambda t:score(t, support, f"transfer:{family['id']}:{name}"), f"transfer:{family['id']}:{name}")
            chosen[name] = dict(theta=theta, support_objective=loss)
        ordinary_values = [score(t, support, f"transfer:{family['id']}:ordinary-grid") for t in meta.GRID]
        winner = min(range(7), key=ordinary_values.__getitem__)
        chosen["ordinary_grid"] = dict(theta=tuple(meta.GRID[winner]), support_objective=ordinary_values[winner])
        # No new hidden test mapping is drawn. This step is an exhaustive proof calculation.
        profiles = {name:enumerate_policy(family, "learned", row["theta"]) for name,row in chosen.items()}
        for name in ("zero", "full", "voi", "bayes"):
            profiles[name] = enumerate_policy(family, name)
        optimum = profiles["bayes"]["expected_utility"]
        if any(row["expected_utility"] > optimum for row in profiles.values()):
            raise AssertionError("claimed policy exceeds exact Bayes value")
        comparisons = {name:compare_traces(profiles["M2"], profiles[name])
            for name in ("M0", "M1", "ordinary_grid", "zero", "full", "voi", "bayes")}
        transfer.append(dict(family=family, support=support, chosen=chosen, profiles=profiles, comparisons=comparisons))
    transfer_ref = write(out / "TRANSFER-PREFLIGHT.json", transfer)
    effect_difference = any(not x["comparisons"]["M0"]["observationally_equal_on_all_120_worlds"] for x in transfer)
    improvement_difference = any(not x["comparisons"]["M1"]["observationally_equal_on_all_120_worlds"] for x in transfer)
    weak_equal = all(x["comparisons"]["ordinary_grid"]["observationally_equal_on_all_120_worlds"] for x in transfer)
    strong_equal = all(x["comparisons"]["bayes"]["observationally_equal_on_all_120_worlds"] for x in transfer)
    fixed_equal = {name:all(x["comparisons"][name]["observationally_equal_on_all_120_worlds"] for x in transfer)
        for name in ("zero", "full", "voi", "bayes")}
    eligibility = bool(effect_difference and improvement_difference and not weak_equal and not any(fixed_equal.values()))
    write(out / "OBJECTIVES.json", OBJECTIVES)
    write(out / "SOURCE-SEARCHES.json", SEARCHES)
    write(out / "NATIVE-OWNER-OPERATIONS.json", NATIVE)
    write(out / "FACTORIES.json", FACTORIES)
    expected = dict(physical_owner_operations=450, outer_operator_objective_calls=14,
        actual_source_search_invocations=53, actual_source_search_callback_calls=371, policy_objective_calls=420)
    if any(LEDGER[key] != value for key,value in expected.items()):
        raise AssertionError("bounded acquisition or original self-use count changed")
    result = dict(schema="hepta.fresh-feedback-budget-preflight.v1", status="PREFLIGHT_COMPLETED",
        generations=generations, ledger=dict(LEDGER), transfer_artifact=transfer_ref,
        gates=dict(M2_changes_M0_trajectories=effect_difference, M2_changes_M1_trajectories=improvement_difference,
            M2_equals_ordinary_grid_on_all_registered_worlds=weak_equal,
            M2_equals_Bayes_on_all_registered_worlds=strong_equal,
            M2_equals_fixed_control_on_all_registered_worlds=fixed_equal,
            behavior_difference_required_for_new_meta_campaign=eligibility),
        conclusion="BEHAVIOR_DIFFERS_REVIEW_COST_AND_NEW_PROTOCOL" if eligibility else "CLOSE_CURRENT_META_CANDIDATE_NO_CONFIRMATION_CAMPAIGN",
        interpretation="Finite source-program self-use and exact small decision-problem qualification only. Bayes is an exact expected-utility ceiling under the public prior. No RSI or production adoption.",
        source_search_calls=len(SEARCHES), exact_counterfactual_worlds_per_profile=120,
        transferred_prior_families=3, independent_science_n=0,
        confirmation_outcomes_generated=0, confirmation_owner_calls=0,
        cold_private_consumer_isolation=False, new_research_model=True,
        costs=dict(root_cpu_seconds_since_process_start=time.process_time(),
            complete_reaped_child_cpu_seconds=children_cpu(), wall_seconds_after_imports=time.perf_counter()-start_wall,
            scope="Entire preflight including fixture setup, every actual owner call, all rejected fits, source searches, exact enumeration and serialization through this accounting point. Final archive/stdio measured by launcher separately. Nested detail timings are not additive."),
        semantic_rollback_or_product_mutations=0, automatic_confirmation_campaign=False)
    write(out / "RESULT.json", result)
    manifest = []
    for path in sorted(out.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            manifest.append(dict(path=str(path.relative_to(out)), bytes=len(raw), sha256=digest(raw)))
    write(out / "ARTIFACT-MANIFEST.json", dict(files=manifest, scope="all files before this self-excluded manifest"))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("feedback_budget_output"))
    args = parser.parse_args()
    if args.output_dir.exists():
        raise ValueError("fresh output directory required; no resume or overwrite")
    if shutil.which("git") is None:
        raise RuntimeError("native Git required; no substitute backend")
    try:
        result = run(args.output_dir.resolve())
    except Exception as error:
        failure = dict(status="FAILED", error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
            ledger=dict(LEDGER), independent_science_n=0, automatic_retry=False)
        if args.output_dir.exists():
            write(args.output_dir / "FAILURE.json", failure)
            if not (args.output_dir / "NATIVE-OWNER-OPERATIONS.json").exists():
                write(args.output_dir / "NATIVE-OWNER-OPERATIONS.json", NATIVE)
        print(json.dumps(failure, sort_keys=True), flush=True)
        return 1
    print(json.dumps(dict(status=result["status"], conclusion=result["conclusion"], gates=result["gates"],
        physical_owner_operations=LEDGER["physical_owner_operations"], output=str(args.output_dir)), sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
