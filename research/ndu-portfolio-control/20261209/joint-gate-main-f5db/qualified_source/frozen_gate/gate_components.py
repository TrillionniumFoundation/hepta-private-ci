"""Pure components for exact issued streams and durable one-use gate history.

No Torch, neural callback, training data or optimizer is imported. Synthetic
controller fixtures use the real OS issuer in isolated temporary families;
these are explicitly counted as pure software components, not scientific gates.
"""

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import tempfile

from joint_gate import (PROFILE, Bindings, Proposal, RootRecord, Block, Capital,
                        digest, require, root_id)
from proper_kernel import Interval
from gate_streams import (issue_case, validate_case, shape_addresses, specification,
                          CONTROL_MODE, SEED_LIMIT)
from gate_controller import default_plan, run_joint_gate, write_durable


def reject(call, expected=(ValueError,)):
    try:
        call()
    except expected as error:
        return type(error).__name__
    raise ValueError("A declared negative component was accepted")


class FixedSource:
    def __init__(self, maximum_shape, value):
        self.maximum_shape, self.value = maximum_shape, value
        self.integer_bounds, self.bit_widths = [], []

    def below(self, bound):
        self.integer_bounds.append(bound)
        return 0 if self.maximum_shape else bound - 1

    def bits(self, width):
        self.bit_widths.append(width)
        return self.value


def stream_components():
    results, cases = [], []
    for maximum, collision_value in ((False, 0), (True, SEED_LIMIT - 1)):
        source = FixedSource(maximum, collision_value)
        case = issue_case(digest("component freeze"), 1,
                          randbelow=source.below, randbits=source.bits)
        counts = validate_case(case)
        require(case["draw_mode"] == CONTROL_MODE and case["mask"] == (1 if maximum else 15),
                "Deterministic controls were mislabeled as an actual OS scientific issue")
        expected_core, expected_emission, expected_aux = (620, 500, 496) if maximum else (12, 4, 12)
        require(counts["core_seed_draws"] == expected_core
                and counts["emission_seed_draws"] == expected_emission
                and counts["auxiliary_integer_draws"] == expected_aux,
                "Actual capped address and auxiliary callback bounds changed")
        require(source.bit_widths == [63] * (3 + expected_core + expected_emission)
                and len(source.integer_bounds) == 1 + expected_aux,
                "A seed collision was rejected/retried or a required address omitted")
        seed_values = [case["public_seed"], *case["target_seeds"]]
        for root in case["root_streams"]:
            seed_values.extend(root["core_seeds"].values())
            seed_values.extend(root["emission_seeds"].values())
        require(set(seed_values) == {collision_value}, "The collision control changed some input")
        # The all-equal two target seeds deliberately remain equal. A later
        # original target guard may fail, but the draw law cannot be repaired.
        require(case["target_seeds"][0] == case["target_seeds"][1], "Target seeds were silently deduplicated")
        require(json.loads(json.dumps(case)) == case, "Python JSON lost a 63-bit endpoint")
        reject(lambda: validate_case(case, require_fresh=True))
        results.append({"maximum_shape": maximum, "all_equal_seed": collision_value,
                        "exact_integer_calls": len(source.integer_bounds),
                        "exact_63bit_calls": len(source.bit_widths), "counts": counts,
                        "component_control_rejected_by_fresh_gate": True})
        cases.append(case)
    base = cases[0]
    negatives = {}
    def broken(name, change):
        case = deepcopy(base)
        change(case)
        negatives[name] = reject(lambda: validate_case(case))
    broken("missing_core", lambda c: c["root_streams"][0]["core_seeds"].pop("0"))
    broken("extra_emission", lambda c: c["root_streams"][0]["emission_seeds"].update({"1.0.0": 0}))
    broken("duplicate_root_index", lambda c: c["root_streams"][1].update(index=0))
    broken("wrong_root_hash", lambda c: c["root_streams"][0].update(shape_sha256="0"*64))
    broken("seed_negative", lambda c: c.update(public_seed=-1))
    broken("seed_upper_outside", lambda c: c.update(public_seed=SEED_LIMIT))
    broken("seed_boolean", lambda c: c.update(public_seed=True))
    broken("mask_zero", lambda c: c.update(mask=0))
    broken("mask_sixteen", lambda c: c.update(mask=16))
    broken("target_missing", lambda c: c.update(target_seeds=[0]))
    broken("unknown_issue_field", lambda c: c.update(another_seed=0))
    def invalid_coin(case):
        root = case["root_streams"][0]
        root["shape"]["auxiliary_coins"][0]["receipt"]["sampled_integer"] = 0
        root["shape_sha256"] = digest(root["shape"])
    broken("coin_receipt_disagrees_with_shape", invalid_coin)
    require(all(sum(mass for _, mass in PROFILE.child_count_law(d)) == 1
                and PROFILE.child_count_law(d)[-1][1] == PROFILE.constants()[1][d]**4
                for d in range(3)), "The last capped child mass lost the geometric tail")
    return {"minimum_and_maximum_population": results, "negative_controls": negatives,
            "all_three_exact_capped_count_laws_mass_one": True,
            "with_replacement_collisions_preserved_in_every_family": True,
            "no_OS_draws_in_stream_components": True}


def proposal(index=1):
    names = ["incumbent", "candidate", "population", "kernel", "target", "ndu", "risk", "generation"]
    return Proposal(index, Bindings(*(digest("pure fixture " + x) for x in names),
                                   digest(PROFILE.specification())), digest("synthetic proposer history"))


def synthetic_block(plan, frozen, case, directory, seen):
    # This callback never executes a neural model. It checks that a callback
    # receives the exact complete issue only after both durable files exist.
    freeze = json.loads((directory.parent / "FREEZE.json").read_text())
    require(digest(freeze) == case["freeze_sha256"]
            and json.loads((directory / "ISSUED.json").read_text()) == case,
            "A callback ran before its freeze and complete issue were persisted")
    validate_case(case, require_fresh=True)
    seen.append(case["block_index"])
    public = digest({"component_public_seed": case["public_seed"], "mask": case["mask"]})
    def roots(arm):
        model = frozen.bindings.incumbent_model_sha256 if arm == "incumbent" else frozen.bindings.candidate_model_sha256
        return tuple(RootRecord(root_id(case, arm, i), model, public,
                                frozen.bindings.target_law_sha256,
                                frozen.bindings.ndu_objective_sha256,
                                frozen.bindings.generation_contract_sha256,
                                frozen.bindings.rr_profile_sha256,
                                stream["shape"], Interval.point(F(3,4) if arm == "incumbent" else F(1,2)),
                                0, (0,0,0), digest(["synthetic delivery",arm,i]),
                                digest(["synthetic root",arm,i]))
                     for i, stream in enumerate(case["root_streams"]))
    return Block(frozen.bindings, digest(case), public, roots("incumbent"), roots("candidate"),
                 (0,), (F(1),), plan.role)


def controller_components():
    kernel = lambda left, right: Interval.point(int(left == right))
    all_cases = 0
    with tempfile.TemporaryDirectory(prefix="hepta_joint_gate_pure_components_") as temporary:
        root = Path(temporary)
        plan, frozen, seen = default_plan(80), proposal(), []
        require(plan.alpha(1) == (F(1,40),F(1,80),F(1,80))
                and plan.alpha(2) == (F(1,120),F(1,240),F(1,240)),
                "The first and later one-use family spending changed")
        output, family = root/"complete", root/"family"
        decision = run_joint_gate(plan, frozen,
            lambda case,directory:synthetic_block(plan,frozen,case,directory,seen),
            kernel, output, family)
        require(decision["accepted"] and decision["status"] == "admitted_both_conditions"
                and seen == list(range(1,len(seen)+1))
                and decision["completed_input_blocks"] == len(seen),
                "The unchanged pair of capital processes did not complete the synthetic fixture")
        observations = [json.loads((output/f"block-{i:07d}"/"OBSERVATION.json").read_text())
                        for i in seen]
        # Once one null crosses, it must remain exactly at its crossing capital.
        for name in ("ndu","risk"):
            crossed = [row for row in observations if row[name+"_crossed"]]
            require(crossed and all(row[name+"_capital"] == crossed[0][name+"_capital"] for row in crossed),
                    "A crossed process was restarted or continued")
        claim_before = (family/"candidate-000000001.json").read_bytes()
        repeat = reject(lambda: run_joint_gate(plan, frozen, lambda *args:None,
                                               kernel, root/"replayed", family), (FileExistsError,))
        require(not (root/"replayed").exists()
                and (family/"candidate-000000001.json").read_bytes() == claim_before,
                "A repeated candidate mutated its prior claim or reached an issue")
        changed = replace(frozen, candidate_index=2,
                          bindings=replace(frozen.bindings,generation_contract_sha256=digest("changed generation")))
        reject(lambda: run_joint_gate(plan, changed, lambda *args:None,
                                      kernel, root/"changed", family))
        require(not (root/"changed").exists() and not (family/"candidate-000000002.json").exists(),
                "A changed generation contract consumed a new scientific block")
        all_cases += len(seen)
        failed_seen, failure_plan = [], default_plan(3)
        fail_out, fail_family = root/"failed", root/"failure-family"
        def failing(case, directory):
            if case["block_index"] == 2:
                require((directory/"ISSUED.json").is_file(), "Failed issue missing")
                raise RuntimeError("declared component guard failure; never resample")
            return synthetic_block(failure_plan, frozen, case, directory, failed_seen)
        reject(lambda: run_joint_gate(failure_plan,frozen,failing,kernel,fail_out,fail_family),(RuntimeError,))
        failure = json.loads((fail_out/"FAILURE.json").read_text())
        require(failure["completed_input_blocks"] == 1 and failure["issued_input_blocks"] == 2
                and failure["accepted"] is False and failure["alpha_slot_not_refunded"] is True
                and (fail_out/"block-0000001"/"OBSERVATION.json").is_file()
                and (fail_out/"block-0000002"/"ISSUED.json").is_file()
                and not (fail_out/"block-0000002"/"OBSERVATION.json").exists()
                and not (fail_out/"block-0000003").exists(),
                "A failed block was counted, replaced or its complete prefix lost")
        reject(lambda: run_joint_gate(failure_plan,frozen,lambda *args:None,kernel,
                                      root/"failure-retry",fail_family),(FileExistsError,))
        all_cases += 2
        mutated_out = root/"mutated"
        def mutate(case,directory):
            block = synthetic_block(failure_plan,frozen,case,directory,[])
            case["public_seed"] ^= 1
            return block
        reject(lambda:run_joint_gate(failure_plan,frozen,mutate,kernel,mutated_out,root/"mutation-family"))
        mutated = json.loads((mutated_out/"FAILURE.json").read_text())
        require(mutated["completed_input_blocks"] == 0 and mutated["issued_input_blocks"] == 1,
                "A callback silently changed a complete pre-drawn case")
        all_cases += 1
        # Exclusive durable writes never replace an older decision/history.
        prior = (output/"DECISION.json").read_bytes()
        reject(lambda:write_durable(output/"DECISION.json",{}),(FileExistsError,))
        require((output/"DECISION.json").read_bytes() == prior, "A durable history file was overwritten")
    return {"synthetic_complete_case_count": len(seen),
            "synthetic_controller_OS_input_issues": all_cases,
            "complete_fixture_accepted_both_synthetic_nulls": True,
            "no_neural_or_real_candidate_claim": True,
            "callback_observed_persisted_FREEZE_and_ISSUED": True,
            "reused_candidate_error": repeat, "failed_prefix_completed_blocks": 1,
            "failed_prefix_issued_blocks": 2, "failed_slot_refund_or_retry": False,
            "changed_generation_family_rejected": True,
            "changed_issued_case_rejected_before_capital": True,
            "crossed_process_capital_frozen_exactly": True}


def capital_components():
    values = (F(-1,7),F(2,9),F(-1,3),F(1,5))*8
    capital = Capital(F(1), (F(1),F(1,2)), (F(1,2),F(1,2)), 64)
    exact = [F(1),F(1)]
    for value in values:
        capital.advance(value)
        exact = [old*(1-bet*value) for old,bet in zip(exact,capital.lambdas,strict=True)]
        require(all(F(v,1<<64) <= ideal for v,ideal in zip(capital.values,exact,strict=True)),
                "A downward dyadic capital exceeded its exact unrounded product")
    zero = Capital(F(1),(F(1),),(F(1),),64)
    zero.advance(F(1)); zero.advance(F(-1))
    require(zero.value() == 0, "A zero-capital path restarted")
    return {"exact_sequence_length":len(values), "all_dyadic_capitals_below_exact_products":True,
            "zero_capital_remains_zero":True}


def main():
    import sys
    destination = Path(sys.argv[1])
    stream = stream_components()
    capital = capital_components()
    controller = controller_components()
    here = Path(__file__).resolve().parent
    result = {"schema":"hepta.neural-joint-gate.pure-components.v1", "status":"passed",
              "stream_components":stream, "capital_components":capital,
              "controller_components":controller, "stream_specification":specification(),
              "new_neural_forward":0, "new_autograd":0, "optimizer_updates":0,
              "actual_scientific_candidate_gates":0,
              "source_sha256":{name:hashlib.sha256((here/name).read_bytes()).hexdigest()
                               for name in ("gate_streams.py","gate_controller.py","gate_components.py")}}
    write_durable(destination,result)
    print(json.dumps({"status":result["status"], "new_neural_forward":0,
                      "source_sha256":result["source_sha256"],
                      "synthetic_controller_OS_input_issues":controller["synthetic_controller_OS_input_issues"]},sort_keys=True))


if __name__ == "__main__":
    main()
