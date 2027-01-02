"""Frozen CPU-only qualification of exact rebase proposals and saved evidence."""

import time
ENTRY_STARTED = time.perf_counter()

import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import traceback


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def q(pair):
    return F(*pair)


class Qualification:
    def __init__(self, output, protocol):
        self.output, self.protocol = output, protocol
        self.checks, self.cases, self.rejections = [], [], []
        self.counts, self.files, self.written = Counter(), [], 0

    def tick(self):
        if time.perf_counter() - ENTRY_STARTED > self.protocol["wall_seconds"]:
            raise RuntimeError("frozen qualification wall budget exceeded")

    def check(self, name, ok):
        self.tick()
        self.checks.append(dict(name=name, accepted=bool(ok)))
        if not ok:
            raise AssertionError(name)

    def write(self, name, data):
        self.tick()
        if len(data) > 4 << 20 or self.written + len(data) > self.protocol["artifact_bytes"]:
            raise RuntimeError("frozen qualification artifact budget exceeded")
        path = self.output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if path.read_bytes() != data:
            raise AssertionError("saved byte readback differs: " + name)
        self.written += len(data)
        self.files.append(dict(name=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))

    def reject(self, name, call, message):
        self.tick()
        try:
            call()
        except ValueError as error:
            self.rejections.append(dict(name=name, error_type=type(error).__name__, message=str(error)))
            self.check(name, message in str(error))
        else:
            self.check(name, False)


def independent_reachable(document, start):
    seen, frontier = {start}, {start}
    while frontier:
        following = set()
        for state in frontier:
            children = document["children"][state]
            if children is not None:
                following.update(children)
        frontier = following - seen
        seen.update(frontier)
    return seen


def run(suite, protocol):
    from .arbitrary_prior import ArbitraryPriorStoppingField, LoadedArbitraryPriorHead
    from .arbitrary_solver import ConstructionLimits
    from .arbitrary_rebase import propose_exact_rebase as implementation_propose
    from .arbitrary_rebase import verify_exact_rebase as implementation_verify
    from .arbitrary_reference import exhaustive_optimum

    def propose(*args):
        suite.counts["proposal_attempts"] += 1
        result = implementation_propose(*args)
        suite.counts["proposal_completed"] += 1
        return result

    def verify(*args):
        suite.counts["verification_attempts"] += 1
        result = implementation_verify(*args)
        suite.counts["verification_completed"] += 1
        return result

    reference_results, retained = {}, {}
    for config_id, config in enumerate(protocol["configurations"]):
        b, p, c = map(q, config)
        suite.tick()
        model = ArbitraryPriorStoppingField(b, p, c)
        suite.counts["explicit_old_head_constructions"] += 1
        raw = model.dumps()
        old = json.loads(raw)
        loaded = LoadedArbitraryPriorHead(raw)
        suite.counts["explicit_old_head_loads"] += 1
        retained[(b, p, c)] = raw
        suite.write(f"heads/old_{config_id:02d}.json", raw)
        for current in range(len(old["state_indices"])):
            suite.tick()
            case_id = f"{config_id:02d}_{current:02d}"
            proposal = propose(raw, current)
            new_raw, statement = proposal.new_head, proposal.statement
            new, cert = json.loads(new_raw), json.loads(statement)
            suite.write(f"heads/new_{case_id}.json", new_raw)
            suite.write(f"proposals/{case_id}.json", statement)
            suite.check("saved_verifier_" + case_id,
                        verify(raw, current, new_raw, statement) is True)
            cold = LoadedArbitraryPriorHead((suite.output / f"heads/new_{case_id}.json").read_bytes())
            suite.counts["cold_new_head_loads"] += 1
            b_new, k_current = q(old["beliefs"][current]), old["state_indices"][current]
            suite.check("prior_and_zero_" + case_id, q(new["task"]["initial_belief"]) == b_new
                        and new["state_indices"][cold.initial_state] == 0)
            old_reachable = independent_reachable(old, current)
            new_reachable = independent_reachable(new, cold.initial_state)
            index_to_new = {k: state for state, k in enumerate(new["state_indices"])}
            mapping = {state: index_to_new[old["state_indices"][state] - k_current]
                       for state in old_reachable}
            suite.check("bijection_" + case_id, set(mapping.values()) == new_reachable
                        and len(mapping) == len(new_reachable)
                        and mapping[current] == cold.initial_state)
            for old_state, new_state in sorted(mapping.items()):
                label = case_id + "_" + str(old_state)
                j = new["state_indices"][new_state]
                if b in (0, 1):
                    posterior = b
                else:
                    odds = b / (1-b) * (p / (1-p)) ** (j + k_current)
                    rebased_odds = b_new / (1-b_new) * (p / (1-p)) ** j
                    suite.check("independent_odds_" + label, odds == rebased_odds)
                    posterior = odds / (1 + odds)
                suite.check("posterior_" + label, q(new["beliefs"][new_state]) == posterior)
                suite.check("whole_future_row_" + label,
                    tuple(old[name][old_state] for name in
                          ("beliefs", "positive_observation", "values", "expected_steps",
                           "success_probability", "actions")) ==
                    tuple(new[name][new_state] for name in
                          ("beliefs", "positive_observation", "values", "expected_steps",
                           "success_probability", "actions")))
                old_answer, new_answer = loaded.forward(old_state), cold.forward(new_state)
                suite.counts["forward_calls"] += 2
                old_answer.pop("artifact_identity")
                new_answer.pop("artifact_identity")
                suite.check("actual_forward_" + label, old_answer == new_answer)
                if old["children"][old_state] is not None:
                    for symbol in ("negative", "positive"):
                        old_next, new_next = loaded.observe(old_state, symbol), cold.observe(new_state, symbol)
                        suite.counts["observe_calls"] += 2
                        suite.check("actual_edge_" + label + "_" + symbol, mapping[old_next] == new_next)
                else:
                    suite.reject("terminal_observe_" + label,
                                 lambda state=new_state: cold.observe(state, "positive"), "terminal")

            if p == F(3, 4) and c == F(1, 16):
                reference = exhaustive_optimum(b_new, p, c, max_states=8)
                suite.counts["exhaustive_reference_calls"] += 1
                suite.counts["reference_policies"] += reference["enumerated_policies"]
                values = dict(zip(reference["indices"], reference["values"]))
                times = dict(zip(reference["indices"], reference["expected_steps"]))
                def belief(k):
                    odds = b_new / (1-b_new) * (p / (1-p)) ** k
                    return odds / (1+odds)
                def value(k):
                    return values.get(k, max(belief(k), 1-belief(k)))
                for state, index in enumerate(new["state_indices"]):
                    bn = belief(index)
                    a = (1-p) + (2*p-1)*bn
                    row = (bn, 1-bn, -c + (1-a)*value(index-1) + a*value(index+1))
                    suite.check("dense_oracle_" + case_id + "_" + str(state),
                                tuple(map(q, new["linear_head"]["weights"][state])) == row
                                and q(new["values"][state]) == value(index)
                                and q(new["expected_steps"][state]) == times.get(index, F(0))
                                and q(new["success_probability"][state]) ==
                                value(index) + c*times.get(index, F(0)))
                reference_results[case_id] = reference["enumerated_policies"]
            suite.cases.append(dict(case_id=case_id, old_state=current, old_orbit_index=k_current,
                old_identity=hashlib.sha256(raw).hexdigest(), new_identity=cold.artifact_identity,
                task_identity_equal=cert["task_identity_equal"],
                reachable_states=len(mapping),
                observation_edges=sum(2 for state in old_reachable if old["children"][state] is not None)))

    raw = retained[(F(1, 2), F(3, 4), F(1, 64))]
    old_loaded, old = LoadedArbitraryPriorHead(raw), json.loads(raw)
    suite.counts["explicit_old_head_loads"] += 1
    current = old_loaded.initial_state
    proposal = propose(raw, current)
    for bad in (-1, len(old["state_indices"]), True, "0", F(0)):
        suite.reject("invalid_current_" + repr(bad), lambda bad=bad: propose(raw, bad),
                     "integer outside")
    tampered_old = json.loads(raw)
    tampered_old["linear_head"]["weights"][current][0] = [0, 1]
    suite.reject("old_head_tamper", lambda: propose(encode(tampered_old), current),
                 "artifact differs")
    for key, value in (("old_current_state", current + 1), ("old_current_orbit_index", 900),
                       ("owner_migration_executed", True), ("objective_class_authorized", True)):
        cert = json.loads(proposal.statement)
        cert[key] = value
        suite.reject("statement_tamper_" + key,
                     lambda cert=cert: verify(raw, current, proposal.new_head, encode(cert)),
                     "statement differs")
    for name, altered in (
        ("prior", ArbitraryPriorStoppingField(F(1, 3), F(3, 4), F(1, 64))),
        ("law", ArbitraryPriorStoppingField(F(1, 2), F(4, 5), F(1, 64))),
        ("cost", ArbitraryPriorStoppingField(F(1, 2), F(3, 4), F(1, 16)))):
        suite.counts["explicit_negative_head_constructions"] += 1
        suite.reject("new_head_" + name,
                     lambda altered=altered: verify(raw, current, altered.dumps(),
                                                                proposal.statement),
                     "new prior" if name == "prior" else "preserve")
    for field, value in (("max_interior_states", 0), ("max_abs_index", 0),
                         ("max_discovery_steps", 1), ("max_policy_evaluations", 1),
                         ("max_operations", 1)):
        limits = ConstructionLimits(**{field: value})
        suite.reject("budget_" + field, lambda limits=limits: propose(raw, current, limits),
                     field)
    tiny = ArbitraryPriorStoppingField(F(1, 2), F(31, 32), F(1, 2**63)).dumps()
    suite.counts["explicit_negative_head_constructions"] += 1
    tiny_current = json.loads(tiny)["initial_state"]
    suite.write("heads/bit_budget_input.json", tiny)
    suite.reject("budget_max_rational_bits",
                 lambda: propose(tiny, tiny_current, ConstructionLimits(max_rational_bits=64)),
                 "max_rational_bits")
    distant = ArbitraryPriorStoppingField(F(1, 2**63), F(3, 4), F(1, 64)).dumps()
    suite.counts["explicit_negative_head_constructions"] += 1
    distant_document = json.loads(distant)
    last = max(range(len(distant_document["state_indices"])),
               key=lambda state: distant_document["state_indices"][state])
    new_b = q(distant_document["beliefs"][last])
    suite.check("overflow_posterior_is_over_64_bits",
                max(abs(new_b.numerator).bit_length(), new_b.denominator.bit_length()) > 64)
    suite.write("heads/prior_overflow_input.json", distant)
    suite.reject("rebased_prior_input_overflow", lambda: propose(distant, last),
                 "input rational exceeds 64 bits")

    once = old_loaded.observe(current, "positive")
    twice = old_loaded.observe(once, "negative")
    suite.counts["observe_calls"] += 2
    suite.check("net_index_is_not_count", twice == current and old["state_indices"][twice] == 0)
    suite.write("NET_INDEX_COUNTEREXAMPLE.json", encode(dict(
        symbols=["positive", "negative"], old_state_after=twice, net_index=0,
        actually_consumed_symbols_in_this_fixture=2, incurred_model_cost=[1, 32],
        remaining_value=old["values"][twice],
        value_after_subtracting_already_incurred_cost=[
            (q(old["values"][twice])-F(1,32)).numerator,
            (q(old["values"][twice])-F(1,32)).denominator],
        actual_owner_or_external_observations=False, absolute_deadline_reset_permitted=False)))
    return reference_results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw_protocol = args.protocol.read_bytes()
    if hashlib.sha256(raw_protocol).hexdigest() != args.protocol_sha256:
        raise ValueError("frozen protocol identity differs")
    protocol = json.loads(raw_protocol)
    root = Path(__file__).resolve().parents[3]
    before = {}
    for row in protocol["sources"]:
        data = (root / row["path"]).read_bytes()
        before[row["path"]] = hashlib.sha256(data).hexdigest()
        if len(data) != row["bytes"] or before[row["path"]] != row["sha256"]:
            raise ValueError("frozen source differs: " + row["path"])
    args.output.mkdir(parents=True, exist_ok=False)
    suite = Qualification(args.output, protocol)
    suite.write("PROTOCOL.json", raw_protocol)
    for row in protocol["sources"]:
        suite.write("source/" + row["path"], (root / row["path"]).read_bytes())
    try:
        references = run(suite, protocol)
        after = {path: hashlib.sha256((root/path).read_bytes()).hexdigest() for path in before}
        suite.check("source_before_after", before == after)
        suite.check("complete_configuration_count",
                    suite.counts["explicit_old_head_constructions"] == len(protocol["configurations"]))
        result = dict(schema="hepta.exact-rebase.qualification.v1", accepted=True,
            scope="CPU exact mathematical proposal; no owner migration or native qualification",
            protocol_sha256=args.protocol_sha256, source_sha256_before=before, source_sha256_after=after,
            checks=suite.checks, check_count=len(suite.checks), cases=suite.cases,
            rejections=suite.rejections, explicit_call_counts=dict(suite.counts),
            exhaustive_reference_policies=references,
            cost_accounting="Explicit API counters; loader/proposal/verifier internally reconstruct heads. Not bit operations.",
            new_external_samples=0, provider_calls=0, native_calls=0, model_training_calls=0,
            owner_writes=0, signatures_issued=0, production_adoption=False,
            elapsed_before_result_write_seconds=time.perf_counter()-ENTRY_STARTED)
        suite.write("RESULT.json", encode(result))
        suite.write("EXECUTION_RECEIPT.json", encode(dict(
            accepted=True, elapsed_through_result_seconds=time.perf_counter()-ENTRY_STARTED,
            clock_scope="module entry through RESULT readback, before this receipt/stdout",
            result_sha256=hashlib.sha256(encode(result)).hexdigest(), original_provider="local CPU")))
        manifest = list(suite.files)
        suite.write("ARTIFACT_MANIFEST.json", encode(manifest))
        print(json.dumps(dict(accepted=True, checks=len(suite.checks), cases=len(suite.cases),
                              counts=dict(suite.counts), saved_bytes=suite.written), sort_keys=True))
    except BaseException as error:
        failure = dict(accepted=False, error_type=type(error).__name__, message=str(error),
                       traceback=traceback.format_exc(), checks=suite.checks, cases=suite.cases,
                       counts=dict(suite.counts), source_sha256_before=before,
                       elapsed_seconds=time.perf_counter()-ENTRY_STARTED)
        path = args.output / "FAILED.json"
        with path.open("xb") as handle:
            handle.write(encode(failure))
        raise


if __name__ == "__main__":
    main()
