"""Frozen exact CPU qualification; no external samples, native calls, or owner writes."""

import time
ENTRY_STARTED = time.perf_counter()

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import traceback


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pair(value):
    return [value.numerator, value.denominator]


def q(value):
    return F(*value)


def complete_policy_trees(accuracy, depth):
    """Enumerate every deterministic observation tree, independent of Bellman code."""
    levels = [[(F(1), F(0), F(0), F(0), 0, None, None),
               (F(0), F(1), F(0), F(0), 1, None, None)]]
    for _ in range(depth):
        previous = levels[-1]
        rows = list(levels[0])
        for left_index, left in enumerate(previous):
            for right_index, right in enumerate(previous):
                rows.append(((1-accuracy)*left[0]+accuracy*right[0],
                             accuracy*left[1]+(1-accuracy)*right[1],
                             1+(1-accuracy)*left[2]+accuracy*right[2],
                             1+accuracy*left[3]+(1-accuracy)*right[3],
                             2, left_index, right_index))
        levels.append(rows)
    return levels


def run(suite, protocol, root):
    from .finite_observation import FiniteObservationField, FiniteLimits, LoadedFiniteObservationHead
    from .finite_observation import propose_finite_rebase, verify_finite_rebase
    from .qualify_arbitrary_comparison import finite_horizon

    def counted(name, call, *args, **kwargs):
        suite.counts[name+"_attempts"] += 1
        result = call(*args, **kwargs)
        suite.counts[name+"_completed"] += 1
        return result

    def make(b, p, c, h, **kwargs):
        return counted("explicit_construction", FiniteObservationField, b, p, c, h, **kwargs)

    def load(raw):
        return counted("explicit_load", LoadedFiniteObservationHead, raw)

    def propose(raw, state, **kwargs):
        return counted("proposal", propose_finite_rebase, raw, state, **kwargs)

    def verify(raw, state, new, statement):
        return counted("verification", verify_finite_rebase, raw, state, new, statement)

    def reference(b, p, c, h):
        return counted("scalar_reference", finite_horizon, b, p, c, h)

    trees = {}
    for accuracy in protocol["accuracies"]:
        p = q(accuracy)
        levels = complete_policy_trees(p, protocol["exhaustive_depth"])
        suite.counts["conditional_policies_generated"] += sum(map(len, levels))
        suite.check("full_tree_counts_"+str(p), list(map(len, levels)) == [2, 6, 38, 1446])
        serialized = [[[pair(x) for x in row[:4]]+list(row[4:]) for row in level] for level in levels]
        suite.write("reference/trees_"+str(p.numerator)+"_"+str(p.denominator)+".json",
                    encode(dict(accuracy=accuracy, levels=serialized,
                                semantics="conditional S0,S1,T0,T1,action,left,right")))
        trees[p] = levels
    retained, reference_roots, row_results = {}, [], []
    for config_id, config in enumerate(protocol["configurations"]):
        b, p, c = map(q, config[:3])
        horizon = config[3]
        model = make(b, p, c, horizon)
        raw, document = model.dumps(), model.document()
        suite.counts["primary_heads"] += 1
        suite.write(f"heads/original_{config_id:02d}.json", raw)
        loaded = load((suite.output/f"heads/original_{config_id:02d}.json").read_bytes())
        retained[(b, p, c, horizon)] = raw
        suite.check("triangular_count_"+str(config_id),
                    len(document["rows"]) == (horizon+1)*(horizon+2)//2)
        suite.check("quadratic_operations_"+str(config_id),
                    model.rational_operations <= 32*(horizon+1)+16*len(document["rows"]))
        initial = loaded.forward(loaded.initial_state)
        suite.counts["forward_calls"] += 1
        if horizon <= protocol["exhaustive_depth"]:
            policies = trees[p][horizon]
            scores = [b*row[0]+(1-b)*row[1]-c*(b*row[2]+(1-b)*row[3]) for row in policies]
            suite.counts["root_policy_valuations"] += len(scores)
            best = max(range(len(scores)), key=scores.__getitem__)
            winner = policies[best]
            t, s = b*winner[2]+(1-b)*winner[3], b*winner[0]+(1-b)*winner[1]
            observed = None if horizon == 0 else max(scores[2:])
            suite.check("full_policy_oracle_"+str(config_id),
                        (initial["value"], initial["expected_steps"], initial["success_probability"],
                         initial["action"], initial["q"][2]) == (scores[best], t, s, winner[4], observed))
            reference_roots.append(dict(config=config_id, best_policy=best,
                values=[pair(x) for x in scores], expected_steps=pair(t),
                success_probability=pair(s), observed=None if observed is None else pair(observed)))
        for state, row in enumerate(document["rows"]):
            tag = f"{config_id:02d}_{state:03d}"
            k, h, posterior = row["net_index"], row["remaining"], q(row["belief"])
            if b in (0, 1):
                expected_posterior = b
            else:
                odds = b/(1-b)*(p/(1-p))**k
                expected_posterior = odds/(1+odds)
            positive = posterior*p+(1-posterior)*(1-p)
            value, steps, success = reference(posterior, p, c, h)
            observed = None
            if h:
                left_b = posterior*(1-p)/(1-positive)
                right_b = posterior*p/positive
                observed = -c+(1-positive)*reference(left_b, p, c, h-1)[0]+positive*reference(right_b, p, c, h-1)[0]
            actual = loaded.forward(state)
            expected_action = 0 if posterior >= 1-posterior else 1
            if observed is not None and observed > max(posterior, 1-posterior):
                expected_action = 2
            suite.counts["forward_calls"] += 1
            suite.check("independent_full_row_"+tag, posterior == expected_posterior
                and q(row["positive"]) == positive
                and actual["q"] == (posterior, 1-posterior, observed)
                and (actual["value"], actual["expected_steps"], actual["success_probability"]) == (value, steps, success)
                and actual["action"] == expected_action and actual["action_mask"] == (True, True, h > 0)
                and value == success-c*steps and 0 <= steps <= h)
            if h == 0:
                suite.check("unavailable_observe_"+tag, actual["q"][2] is None
                            and actual["action_mask"][2] is False and actual["action"] in (0, 1))
            if actual["action"] == 2:
                for symbol, delta in (("negative", -1), ("positive", 1)):
                    child = loaded.observe(state, symbol)
                    suite.counts["observe_calls"] += 1
                    next_row = document["rows"][child]
                    suite.check("strict_quota_edge_"+tag+"_"+symbol,
                                (next_row["net_index"], next_row["remaining"]) == (k+delta, h-1))
            else:
                suite.reject("terminal_observe_"+tag,
                             lambda state=state: loaded.observe(state, "positive"), "terminal")
            proposal = propose(raw, state)
            suite.write("heads/rebased_"+tag+".json", proposal.new_head)
            suite.write("proposals/"+tag+".json", proposal.statement)
            saved_new = (suite.output/("heads/rebased_"+tag+".json")).read_bytes()
            saved_statement = (suite.output/("proposals/"+tag+".json")).read_bytes()
            suite.check("saved_rebase_verifier_"+tag, verify(raw, state, saved_new, saved_statement) is True)
            cold = load(saved_new)
            new = json.loads(saved_new)
            cert = json.loads(saved_statement)
            suite.check("inherited_quota_"+tag, new["task"]["maximum_observations"] == h
                        and new["rows"][cold.initial_state]["net_index"] == 0
                        and cert["inherited_remaining"] == h and cert["membership_only"] is True)
            lookup = {(r["net_index"], r["remaining"]): i for i, r in enumerate(document["rows"])}
            mapping = {new_state: lookup[(r["net_index"]+k, r["remaining"])]
                       for new_state, r in enumerate(new["rows"])}
            suite.check("complete_budget_subtree_"+tag,
                        len(mapping) == (h+1)*(h+2)//2 and mapping[cold.initial_state] == state)
            for new_state, old_state in mapping.items():
                a, z = new["rows"][new_state], document["rows"][old_state]
                names = ("remaining", "belief", "positive", "q", "action_mask", "value",
                         "expected_steps", "success_probability", "action")
                children = a["observation_children"]
                suite.check("all_counterfactual_rows_"+tag+"_"+str(new_state),
                            all(a[name] == z[name] for name in names)
                            and (None if children is None else [mapping[x] for x in children])
                            == z["observation_children"])
            suite.counts["mapped_rows"] += len(mapping)
            suite.counts["mapped_counterfactual_edges"] += sum(
                2 for r in new["rows"] if r["observation_children"] is not None)
            suite.cases.append(dict(config=config_id, current_state=state, net_index=k, remaining=h,
                mapped_rows=len(mapping), new_identity=cold.artifact_identity,
                new_task_identity_equal=cert["old_task_identity"] == cert["new_task_identity"]))
            row_results.append(dict(config=config_id, state=state, net_index=k, remaining=h,
                                    value=pair(value), expected_steps=pair(steps),
                                    success_probability=pair(success),
                                    observed=None if observed is None else pair(observed)))
    suite.write("reference/ROOT_POLICY_VALUES.json", encode(reference_roots))
    suite.write("reference/ALL_ROW_ORACLES.json", encode(row_results))

    raw = retained[(F(1, 2), F(3, 4), F(1, 64), 3)]
    loaded, document = load(raw), json.loads(raw)
    baseline = json.loads((root/protocol["three_step_head_path"]).read_bytes())
    mapping = {}
    for state, belief in enumerate(baseline["initial_domain"]["beliefs"]):
        remaining = 3-baseline["observation_count"][state]
        matches = [i for i, row in enumerate(document["rows"])
                   if row["belief"] == belief and row["remaining"] == remaining]
        suite.check("original_eight_state_match_"+str(state), len(matches) == 1)
        mapping[state] = matches[0]
        row = document["rows"][matches[0]]
        for old_name, new_name in (("value", "value"), ("expected_steps", "expected_steps"),
                                    ("success_probability", "success_probability")):
            old_value = F(baseline[old_name]["numerators"][state], baseline[old_name]["denominator"])
            suite.check("original_three_step_"+old_name+"_"+str(state), q(row[new_name]) == old_value)
        suite.check("original_three_step_action_"+str(state),
                    row["action"] == baseline["actions"][state]
                    and row["positive"] == baseline["positive_observation"][state])
    for state, children in enumerate(baseline["children"]):
        if children is not None:
            suite.check("original_three_step_edge_"+str(state),
                        document["rows"][mapping[state]]["observation_children"] == [mapping[x] for x in children])
    suite.check("original_8_new_10", len(mapping) == 8 and len(document["rows"]) == 10
                and mapping[baseline["initial_domain"]["initial_state"]] == loaded.initial_state
                and q(document["rows"][loaded.initial_state]["value"]) == F(413, 512))
    suite.write("ORIGINAL_THREE_STEP_MAPPING.json", encode(dict(
        original_states=8, new_states=10, mapping=sorted(mapping.items()),
        unmatched_new_states=sorted(set(range(10))-set(mapping.values())),
        interpretation="two off-policy final rows have no original baseline counterpart",
        same_budget_same_objective=True, claim_of_beating_three_step_oracle=False)))

    once = loaded.observe(loaded.initial_state, "positive")
    twice = loaded.observe(once, "negative")
    suite.counts["observe_calls"] += 2
    current = document["rows"][twice]
    proposal = propose(raw, twice)
    suite.check("net_zero_does_not_reset_quota", current["net_index"] == 0 and current["remaining"] == 1
                and twice != loaded.initial_state and json.loads(proposal.new_head)["task"]["maximum_observations"] == 1)
    suite.write("QUOTA_COUNTEREXAMPLE.json", encode(dict(
        symbols=["positive", "negative"], net_index=0, initial_remaining=3, final_remaining=1,
        observations_consumed_by_this_mathematical_fixture=2, already_incurred_model_cost=[1, 32],
        future_value=current["value"], future_steps=current["expected_steps"],
        actual_owner_count_verified=False, physical_deadline_verified=False,
        valid_earlier_row_reuse_cannot_be_detected_without_owner=True)))
    suite.reject("rebase_cannot_restore_initial_quota",
                 lambda: verify(raw, twice, raw, proposal.statement), "inherit")
    shortened = make(F(1,2), F(3,4), F(1,64), 0).dumps()
    suite.reject("rebase_cannot_replace_actual_quota",
                 lambda: verify(raw, twice, shortened, proposal.statement), "inherit")
    for name, value in (("inherited_remaining", 3), ("owner_currentness_verified", True),
                        ("migration_executed", True), ("objective_class_authorized", True)):
        statement = json.loads(proposal.statement)
        statement[name] = value
        suite.reject("rebase_statement_"+name,
                     lambda statement=statement: verify(raw, twice, proposal.new_head, encode(statement)),
                     "statement differs")
    for name, value in (("maximum_observations", 2), ("initial_belief", [1,3]),
                        ("emission_correct", [2,3]), ("observation_cost", [1,8])):
        old_task = document["task"]
        fields = dict(old_task)
        fields[name] = value
        altered = make(q(fields["initial_belief"]), q(fields["emission_correct"]),
                       q(fields["observation_cost"]), fields["maximum_observations"]).dumps()
        suite.reject("different_rebase_task_"+name,
                     lambda altered=altered: verify(raw, loaded.initial_state, altered,
                                                     propose(raw, loaded.initial_state).statement),
                     "inherit" if name in ("maximum_observations", "initial_belief") else "preserve")
    for name, mutate in (
            ("remaining", lambda d: d["rows"][0].__setitem__("remaining", 1)),
            ("observe_mask", lambda d: d["rows"][0].__setitem__("action_mask", [True, True, True])),
            ("none_to_zero", lambda d: d["rows"][0]["q"].__setitem__(2, [0, 1])),
            ("remaining_reset", lambda d: d["rows"][twice].__setitem__("remaining", 3)),
            ("child_reset", lambda d: d["rows"][loaded.initial_state].__setitem__(
                "observation_children", [loaded.initial_state, loaded.initial_state]))):
        altered = json.loads(raw)
        mutate(altered)
        suite.reject("saved_artifact_"+name, lambda altered=altered: load(encode(altered)), "artifact differs")
    for h in (-1, 65, True, F(3), "3"):
        suite.reject("invalid_h_"+repr(h), lambda h=h: make(F(1,2),F(3,4),F(1,64),h), "integer outside")
    for state in (-1, len(document["rows"]), True, F(0), "0"):
        suite.reject("invalid_state_"+repr(state), lambda state=state: loaded.forward(state), "integer outside")
    for symbol in ("", 1, None):
        suite.reject("invalid_symbol_"+repr(symbol),
                     lambda symbol=symbol: loaded.observe(loaded.initial_state, symbol), "symbol")
    for name, limit in (("max_horizon", 2), ("max_states", 9), ("max_operations", 1),
                        ("max_artifact_bytes", 100)):
        limits = FiniteLimits(**{name: limit})
        suite.reject("construction_budget_"+name,
                     lambda limits=limits: make(F(1,2),F(3,4),F(1,64),3,limits=limits).dumps(), name)
    wide_prior = F(2**63-1, 2**64-1)
    wide = make(wide_prior,F(3,4),F(1,64),1).dumps()
    suite.write("heads/INPUT_64_BIT_BOUNDARY.json", wide)
    wide_document = json.loads(wide)
    positive_leaf = next(i for i,r in enumerate(wide_document["rows"]) if r["net_index"] == 1)
    posterior = q(wide_document["rows"][positive_leaf]["belief"])
    suite.check("derived_posterior_exceeds_64_bits",
                max(abs(posterior.numerator).bit_length(), posterior.denominator.bit_length()) > 64)
    suite.reject("rebase_input_64_bit_guard", lambda: propose(wide,positive_leaf),
                 "input rational exceeds 64 bits")
    suite.reject("input_64_bit_guard", lambda: make(F(1,2**65),F(3,4),F(1,64),1),
                 "input rational exceeds 64 bits")
    suite.reject("intermediate_bit_budget",
                 lambda: make(wide_prior,F(3,4),F(1,64),1,limits=FiniteLimits(max_rational_bits=64)),
                 "max_rational_bits")
    suite.check("complete_primary_heads", suite.counts["primary_heads"] == len(protocol["configurations"]) == 53)
    suite.check("complete_primary_rows", len(row_results) == len(suite.cases) == 536)
    suite.check("full_small_h_policies", suite.counts["conditional_policies_generated"] == 2984
                and suite.counts["root_policy_valuations"] == 21790)
    return dict(original_three_step_mapping=sorted(mapping.items()),
                exhaustive_root_queries=len(reference_roots), scalar_rows=len(row_results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    raw_protocol = options.protocol.read_bytes()
    if hashlib.sha256(raw_protocol).hexdigest() != options.protocol_sha256:
        raise ValueError("frozen protocol identity differs")
    protocol = json.loads(raw_protocol)
    root = Path(__file__).resolve().parents[3]
    before = {}
    for entry in protocol["sources"]:
        data = (root/entry["path"]).read_bytes()
        before[entry["path"]] = hashlib.sha256(data).hexdigest()
        blob = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        if (len(data) != entry["bytes"] or blob != entry["git_blob"]
                or entry.get("sha256") not in (None, before[entry["path"]])):
            raise ValueError("frozen source identity differs: "+entry["path"])
    from .qualify_arbitrary_rebase import Qualification
    class FiniteQualification(Qualification):
        def tick(self):
            if time.perf_counter()-ENTRY_STARTED > protocol["wall_seconds"]:
                raise RuntimeError("frozen finite qualification wall budget exceeded")
    options.output.mkdir(parents=True, exist_ok=False)
    suite = FiniteQualification(options.output, protocol)
    try:
        suite.write("PROTOCOL.json", raw_protocol)
        for entry in protocol["sources"]:
            suite.write("source/"+entry["path"], (root/entry["path"]).read_bytes())
        references = run(suite, protocol, root)
        after = {path: hashlib.sha256((root/path).read_bytes()).hexdigest() for path in before}
        suite.check("source_before_after", before == after)
        result = dict(schema="hepta.finite-observation.qualification.v1", accepted=True,
            scope="exact conditional-future mathematical heads; no real owner quota or deadline",
            protocol_sha256=options.protocol_sha256, source_sha256_before=before, source_sha256_after=after,
            checks=suite.checks, check_count=len(suite.checks), cases=suite.cases,
            rejections=suite.rejections, explicit_call_counts=dict(suite.counts),
            reference_summary=references, cost_accounting="Explicit API calls; loaders and proposals reconstruct. Not bit-operation counts.",
            new_external_samples=0, provider_calls=0, native_calls=0, model_training_calls=0,
            owner_writes=0, signatures_issued=0, production_adoption=False,
            elapsed_before_result_write_seconds=time.perf_counter()-ENTRY_STARTED)
        suite.write("RESULT.json", encode(result))
        suite.write("EXECUTION_RECEIPT.json", encode(dict(
            accepted=True, elapsed_through_result_seconds=time.perf_counter()-ENTRY_STARTED,
            clock_scope="module entry through RESULT readback, before this receipt/stdout",
            result_sha256=hashlib.sha256(encode(result)).hexdigest(), original_provider="local CPU")))
        suite.write("ARTIFACT_MANIFEST.json", encode(list(suite.files)))
        print(json.dumps(dict(accepted=True, checks=len(suite.checks), cases=len(suite.cases),
                              counts=dict(suite.counts), saved_bytes=suite.written), sort_keys=True))
    except BaseException as error:
        failed = encode(dict(accepted=False, error_type=type(error).__name__, message=str(error),
                             traceback=traceback.format_exc(), checks=suite.checks, cases=suite.cases,
                             counts=dict(suite.counts), source_sha256_before=before,
                             elapsed_seconds=time.perf_counter()-ENTRY_STARTED))
        if len(failed) > 4 << 20 or suite.written+len(failed) > protocol["hard_artifact_bytes"]:
            raise RuntimeError("failure evidence exceeds reserved hard output bound") from error
        with (options.output/"FAILED.json").open("xb") as handle:
            handle.write(failed)
        raise


if __name__ == "__main__":
    main()
