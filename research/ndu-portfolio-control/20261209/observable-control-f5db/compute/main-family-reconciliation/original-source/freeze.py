"""Restore and freeze all five original payloads before any fresh OS draw."""

import argparse
from fractions import Fraction as F
from pathlib import Path
import sys
import traceback

sys.dont_write_bytecode = True

from common import disjoint_output, identity, inventory, read, require, sha, write
from plan import hypotheses, objective_definition, original_models, population_definition, protocol
from source_admission import FrozenModels, checkpoint_map, dependencies, detailed_environment, environment


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "training-source", "ancestors", "data", "qualification", "checkpoints", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    config = {name: str(value.resolve()) for name, value in vars(args).items() if name != "output"}
    root, out, p = Path(__file__).resolve().parent, args.output.resolve(), protocol()
    disjoint_output(out, [root, *map(Path, config.values())])
    out.mkdir(parents=True, exist_ok=False)
    stage = "unchanged_sources_and_completed_same_environment_numerical_qualification"
    try:
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        sys.path.insert(0, str(root / "betting_lib"))
        from base_admission import Proposal
        from betting import BettingPlan, reserve_candidate
        pins = dependencies(config)
        mapping = checkpoint_map(Path(config["checkpoints"]))
        stage = "all_five_complete_original_model_and_Adam_restorations"
        models = FrozenModels(config, mapping)
        plan = BettingPlan(F(1, 20), F(), (F(1),), (F(1),), 2048, maximum_candidates=4, capital_bits=64)
        population = {**population_definition(), "execution_environment": detailed_environment()}
        objective = objective_definition()
        model_sha = {name: row["model_sha256"] for name, row in models.receipts.items()}
        claims = []
        for hypothesis in hypotheses():
            proposal = Proposal(hypothesis["index"], model_sha[hypothesis["reference"]],
                model_sha[hypothesis["candidate"]], identity(population), identity(objective),
                original_models()["historical_complete_training_result_sha256"])
            alpha, claim = reserve_candidate(out / "alpha-ledger", plan, proposal)
            require(alpha == F(1, 80), "Each of the four frozen hypotheses needs its own alpha slot")
            claims.append({**hypothesis, "alpha": str(alpha), "threshold": "80", "proposal": dict(proposal.__dict__),
                           "claim_relative_path": str(Path(claim).relative_to(out)), "claim_sha256": sha(claim)})
        models.check_unchanged()
        write(out / "FROZEN.json", {"schema": p["schema"] + ".all-five-models-frozen",
            "status": "all_five_original_checkpoints_and_four_hypotheses_frozen_before_new_draws",
            "source_pins": pins, "protocol_sha256": sha(root / "PROTOCOL.json"),
            "configuration": config, "checkpoint_files": mapping, "models": models.receipts,
            "population": population, "population_sha256": identity(population),
            "objective": objective, "objective_sha256": identity(objective),
            "betting_plan": plan.json(), "hypotheses": claims,
            "environment": environment(), "detailed_environment": detailed_environment(),
            "fresh_OS_primitive_draws_before_freeze": 0, "new_generated_paths": 0,
            "actual_complete_models_restored": 5, "optimizer_updates": 0, "autograd_calls": 0,
            "old_exploratory_results_have_already_informed_candidate_choice": True,
            "old_observations_used_as_new_capital_evidence": False,
            "new_family_is_confirmatory_only_with_fresh_independent_innovations_and_total_IID_law_assumptions": True})
        inventory(out)
    except BaseException as error:
        write(out / "FAILED.json", {"stage": stage, "exception": type(error).__name__, "message": str(error),
              "traceback": traceback.format_exc(), "new_generated_paths": 0,
              "fresh_OS_primitive_draws_before_freeze": 0, "automatic_retry": False})
        inventory(out)
        raise


if __name__ == "__main__":
    main()
