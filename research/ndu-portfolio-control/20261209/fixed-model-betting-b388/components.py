"""Exact non-neural checks of the actual family, interval and issuance wiring."""

from copy import deepcopy
from fractions import Fraction as F
import itertools
from pathlib import Path
import tempfile

from common import identity, read, require, sha, write
from plan import case_from_primitives, hypotheses, jobs, objective_definition, original_models, population_definition, protocol, registration
from capital import advance, initial, make_plan, restore_capital, verify_frozen
from base_admission import Proposal
from betting import reserve_candidate
from proper_kernel import Interval, PairedBlock, evaluate_paired_block, proper_student_term
from verify_betting import verify as legacy_verify


def rejected(function):
    try:
        function()
    except (ValueError, TypeError, KeyError, FileExistsError):
        return True
    raise AssertionError("A registered negative control was accepted")


def family_population():
    p, rows = protocol(), jobs()
    flat = [index for row in rows for index in row["block_indices"]]
    require(len(rows) == 82 and flat == list(range(1, 2049))
            and max(len(row["block_indices"]) for row in rows) == 25
            and len(rows[-1]["block_indices"]) == 23,
            "The complete maximum physical population differs")
    for index, row in enumerate(rows):
        require(row["shard"] == index and row["previous"] == (None if index == 0 else rows[index - 1]["job_id"]),
                "The original scientific predecessor chain differs")
    require((20 * len(flat), 60 * len(flat), 80 * len(flat), 3700 * len(flat))
            == (p["maximum_paths"], p["maximum_core"], p["maximum_media"], p["maximum_service_credits"]),
            "Maximum output/core/media/service denominators differ")
    model_ids = {row["endpoint"] for row in original_models()["models"]}
    require(len(model_ids) == 5 and sum(row["checkpoint_bytes"] for row in original_models()["models"])
            == p["full_checkpoint_input_bytes_before_compression"] == 109306880,
            "The five original full payload population differs")
    pairs = [(h["candidate"], h["reference"]) for h in hypotheses()]
    require(len(set(pairs)) == 4 and all(a in model_ids and b in model_ids and a != b for a, b in pairs)
            and all(a.startswith("cv-") for a, _ in pairs)
            and sum(make_plan().candidate_alpha(i) for i in range(1, 5)) == F(1, 20)
            and make_plan().lambdas == (F(1, 3),), "The original four-hypothesis family differs")
    require(read(Path(__file__).with_name("REGISTRATION.json")) == registration(), "Registration is stale")
    return {"maximum_shards": len(rows), "maximum_blocks": len(flat), "maximum_paths_per_shard": 500,
            "last_shard_blocks": 23, "full_private_payload_bytes": 109306880,
            "family_alpha_exact": "1/20", "hypothesis_alpha_exact": "1/80", "fixed_lambda": "1/3"}


def primitive_contract():
    particles = [{"index": i, "core_seeds": [3 + 4 * i + j for j in range(3)],
                  "emission_seed": 6 + 4 * i} for i in range(4)]
    normal = case_from_primitives("a" * 64, 1, 15, 0, [1, 2], particles)
    require(normal["primitive_seed_collision_count"] == 0 and len(normal["case_id"]) == 64,
            "The exact original primitive addresses changed")
    collision = case_from_primitives("a" * 64, 1, 15, 0, [1, 1], particles)
    require(collision["primitive_seed_collision_count"] == 1 and collision["target_seeds"] == [1, 1],
            "A rare independent collision was silently replaced")
    changed = deepcopy(particles)
    changed[1]["index"] = 0
    checks = [
        rejected(lambda: case_from_primitives("a" * 64, 0, 1, 0, [1, 2], particles)),
        rejected(lambda: case_from_primitives("a" * 64, 1, 0, 0, [1, 2], particles)),
        rejected(lambda: case_from_primitives("a" * 64, 1, True, 0, [1, 2], particles)),
        rejected(lambda: case_from_primitives("a" * 64, 1, 1, 2**63, [1, 2], particles)),
        rejected(lambda: case_from_primitives("a" * 64, 1, 1, 0, [1, 2], changed)),
    ]
    return {"scientific_OS_random_calls": 0, "primitive_draws_per_block": 19,
            "synthetic_collision_retained": True, "negative_controls_rejected": sum(checks)}


def proper_risk_contract():
    kernel = lambda a, b: Interval.point(int(a == b))
    targets, weights = (0, 1), (F(1, 3), F(2, 3))
    worlds = 0
    for p in (F(1, 4), F(1, 2), F(3, 4)):
        expectation = F()
        for students in itertools.product((0, 1), repeat=4):
            probability = p**sum(students) * (1 - p)**(4 - sum(students))
            interval, calls = proper_student_term(students, targets, weights, kernel)
            require(interval.lower == interval.upper and calls == 14, "Exact original four-particle formula changed")
            expectation += probability * interval.lower
            worlds += 1
        analytic = p*p + (1-p)*(1-p) - 2 * (p*weights[1] + (1-p)*weights[0])
        require(expectation == analytic, "The complete proper-risk U statistic is not unbiased on the finite check")
    students_by_model = dict(zip([row["endpoint"] for row in original_models()["models"]],
        ((0, 0, 0, 0), (0, 0, 1, 1), (0, 1, 0, 1), (1, 1, 0, 1), (1, 1, 1, 1)), strict=True))
    terms = {name: proper_student_term(value, targets, weights, kernel)[0] for name, value in students_by_model.items()}
    for h in hypotheses():
        block = PairedBlock(students_by_model[h["reference"]], students_by_model[h["candidate"]], targets, weights,
            "a"*64, "a"*64, "b"*64, "c"*64, "d"*64, "e"*64, "fit_qualification", {"synthetic_component": True})
        paired, receipt = evaluate_paired_block(block, kernel)
        require(paired == (terms[h["candidate"]] - terms[h["reference"]]).intersect(-3, 3)
                and receipt["kernel_interval_calls"] == 28, "Five-model sharing differs from the original paired formula")
    return {"exact_independent_four_particle_worlds": worlds, "shared_five_model_four_hypotheses": 4,
            "proper_risk_unbiasedness_exact_on_binary_component": True,
            "actual_native_neural_or_media_calls": 0}


def synthetic_observation(index, differences, freeze_sha="a"*64):
    return {"freeze_sha256": freeze_sha, "block_index": index, "case_id": identity(["component", index]),
            "hypotheses": {h["hypothesis_id"]: {"candidate": h["candidate"], "reference": h["reference"],
                "difference": differences[h["hypothesis_id"]].json(), "common_QQ_cancels": True} for h in hypotheses()}}


def exact_capital_wiring():
    state, ideal = initial("a"*64), {h["hypothesis_id"]: F(1) for h in hypotheses()}
    for index in range(1, 41):
        rows = {h["hypothesis_id"]: Interval(F(-2, 3), F(-2, 3) + F(1, 10**6)) for h in hypotheses()}
        state = advance(state, synthetic_observation(index, rows))
        for h in hypotheses():
            name = h["hypothesis_id"]
            ideal[name] *= 1 - F(1, 3) * F(-2, 3)
            capital = restore_capital(state["hypotheses"][name]["capital"])
            require(capital.value() <= ideal[name] and capital.count == index,
                    "Native interval upper and Q64 floor failed pathwise domination")
    require(state["all_four_hypotheses_crossed"] and all(
        row["first_crossing_block"] is not None for row in state["hypotheses"].values()), "Registered threshold crossing failed")
    # Continue through a pre-issued shard even after crossing: later ruin does
    # not erase the legitimate first-crossing event, and cannot restart capital.
    ruin = {h["hypothesis_id"]: Interval.point(3) for h in hypotheses()}
    state = advance(state, synthetic_observation(41, ruin))
    following = {h["hypothesis_id"]: Interval.point(-3) for h in hypotheses()}
    state = advance(state, synthetic_observation(42, following))
    require(state["all_four_hypotheses_crossed"] and all(
        restore_capital(row["capital"]).value() == 0 for row in state["hypotheses"].values()), "A ruined capital restarted")
    wrong = synthetic_observation(43, following)
    wrong["hypotheses"][hypotheses()[0]["hypothesis_id"]]["reference"] = "raw-lr0.0001-seed202612090701"
    checks = [rejected(lambda: advance(state, synthetic_observation(42, following))),
              rejected(lambda: advance(state, synthetic_observation(44, following))),
              rejected(lambda: advance(state, synthetic_observation(43, following, "b"*64))),
              rejected(lambda: advance(state, wrong)),
              rejected(lambda: restore_capital({**state["hypotheses"][hypotheses()[0]["hypothesis_id"]]["capital"],
                                               "component_capital_lower": ["1/3"]}))]
    return {"full_four_process_steps": 42, "interval_upper_Q64_floor_dominated_exact_capital": True,
            "ever_crossed_not_erased_by_later_preissued_ruin": True, "zero_capital_not_restarted": True,
            "invalid_order_binding_and_Q64_negative_controls": sum(checks)}


def synthetic_freeze_binding():
    # Temporary validation fixtures only. This does not call freeze.main,
    # instantiate any model, restore any real checkpoint, or certify execution.
    models = {}
    for row in original_models()["models"]:
        models[row["endpoint"]] = {**{key: row[key] for key in (
            "checkpoint_sha256", "checkpoint_tensor_tree_sha256", "model_sha256", "completed_updates")},
            "all_original_model_buffers_Adam_restored": True,
            "optimizer_step_counts": {f"synthetic-{i}": row["completed_updates"] for i in range(55)}}
    environment = {"synthetic_component_fixture": True}
    population = {**population_definition(), "execution_environment": environment}
    objective, checks = objective_definition(), []
    with tempfile.TemporaryDirectory(prefix="hepta-fixed-family-pure-component-") as name:
        directory = Path(name)
        claims = []
        for h in hypotheses():
            proposal = Proposal(h["index"], models[h["reference"]]["model_sha256"], models[h["candidate"]]["model_sha256"],
                identity(population), identity(objective), original_models()["historical_complete_training_result_sha256"])
            alpha, claim = reserve_candidate(directory / "alpha-ledger", make_plan(), proposal)
            claims.append({**h, "alpha": str(alpha), "threshold": "80", "proposal": dict(proposal.__dict__),
                           "claim_relative_path": str(Path(claim).relative_to(directory)), "claim_sha256": sha(claim)})
        value = {"status": "all_five_original_checkpoints_and_four_hypotheses_frozen_before_new_draws",
            "actual_complete_models_restored": 5, "fresh_OS_primitive_draws_before_freeze": 0, "new_generated_paths": 0,
            "optimizer_updates": 0, "autograd_calls": 0, "betting_plan": make_plan().json(), "models": models,
            "hypotheses": claims, "checkpoint_files": {key: "fixture-not-real" for key in models},
            "protocol_sha256": sha(Path(__file__).with_name("PROTOCOL.json")),
            "source_pins": {"protocol_sha256": sha(Path(__file__).with_name("PROTOCOL.json"))},
            "population": population, "population_sha256": identity(population),
            "objective": objective, "objective_sha256": identity(objective), "detailed_environment": environment}
        write(directory / "FROZEN.json", value)
        require(verify_frozen(directory) == value, "Complete synthetic binding fixture rejected")
        for field in ("models", "objective", "hypotheses"):
            altered = deepcopy(value)
            if field == "models":
                altered[field]["ancestor"]["model_sha256"] = "f"*64
            elif field == "objective":
                altered[field]["text"] = "changed probability-head proxy"
                altered["objective_sha256"] = identity(altered[field])
            else:
                altered[field][0]["proposal"]["candidate_model_sha256"] = "f"*64
            (directory / "FROZEN.json").unlink()
            write(directory / "FROZEN.json", altered)
            checks.append(rejected(lambda: verify_frozen(directory)))
    return {"synthetic_temporary_fixture_only": True, "actual_model_restorations": 0,
            "negative_model_objective_claim_bindings": sum(checks)}


def verify():
    return {"status": "passed_exact_non_neural_components", "new_neural_paths": 0,
            "actual_model_instantiations": 0, "optimizer_updates": 0, "scientific_OS_draws": 0,
            "original_unchanged_betting_components": legacy_verify(),
            "population": family_population(), "primitive_contract": primitive_contract(),
            "proper_risk": proper_risk_contract(), "capital": exact_capital_wiring(),
            "freeze_bindings": synthetic_freeze_binding(),
            "not_an_actual_checkpoint_restore_or_neural_qualification": True}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    write(args.output, verify())
