"""Exact original dyadic capitals, advanced only in registered block order."""

from fractions import Fraction as F
from pathlib import Path
import sys

from common import identity, read, require, sha
from plan import hypotheses, objective_definition, original_models, population_definition, protocol

sys.path.insert(0, str(Path(__file__).resolve().parent / "betting_lib"))
from betting import BettingCapital, BettingPlan
from proper_kernel import Interval


def make_plan():
    p = protocol()
    return BettingPlan(F(p["family_alpha"]), F(p["minimum_improvement"]), (F(p["bet_fraction"]),),
        (F(p["mixture_weight"]),), p["maximum_blocks"], maximum_candidates=4, capital_bits=p["capital_bits"])


def initial(freeze_sha256):
    plan = make_plan()
    return {"freeze_sha256": freeze_sha256, "completed_blocks": 0,
        "previous_observation_chain_sha256": identity({"freeze_sha256": freeze_sha256, "empty_chain": True}),
        "hypotheses": {h["hypothesis_id"]: {"capital": BettingCapital(plan).snapshot(),
            "first_crossing_block": None, "maximum_capital_lower": "1",
            "difference_sum_lower": "0", "difference_sum_upper": "0"} for h in hypotheses()},
        "all_four_hypotheses_crossed": False}


def restore_capital(snapshot):
    plan = make_plan()
    capital = BettingCapital(plan)
    require(set(snapshot) == {"blocks", "component_capital_lower", "mixture_capital_lower", "all_components_zero", "rounding"},
            "Unknown capital snapshot field")
    values = [F(value) * capital.scale for value in snapshot["component_capital_lower"]]
    require(len(values) == 1 and all(value >= 0 and value.denominator == 1 for value in values)
            and type(snapshot["blocks"]) is int and 0 <= snapshot["blocks"] <= protocol()["maximum_blocks"],
            "The exact Q64 capital or block count differs")
    capital.capitals, capital.count = [int(value) for value in values], snapshot["blocks"]
    require(capital.snapshot() == snapshot, "The original exact capital did not restore")
    return capital


def advance(state, observation):
    count = state["completed_blocks"] + 1
    require(observation["block_index"] == count and observation["freeze_sha256"] == state["freeze_sha256"],
            "Capital must follow every complete block in original issuance order")
    require(set(state["hypotheses"]) == set(observation["hypotheses"]) == {h["hypothesis_id"] for h in hypotheses()},
            "All four fixed hypotheses are required on every complete block")
    following = {}
    for h in hypotheses():
        name = h["hypothesis_id"]
        prior, row = state["hypotheses"][name], observation["hypotheses"][name]
        require(row["candidate"] == h["candidate"] and row["reference"] == h["reference"],
                "The original paired hypothesis changed")
        capital = restore_capital(prior["capital"])
        require(capital.count == count - 1, "A hypothesis skipped or repeated an issued block")
        difference = Interval(row["difference"]["lower"], row["difference"]["upper"])
        capital.advance(difference)
        first = prior["first_crossing_block"]
        require(first is None or (type(first) is int and 1 <= first < count), "Invalid earlier crossing")
        if first is None and capital.crossed(F(1, 80)):
            first = count
        following[name] = {"capital": capital.snapshot(), "first_crossing_block": first,
            "maximum_capital_lower": str(max(F(prior["maximum_capital_lower"]), capital.value())),
            "difference_sum_lower": str(F(prior["difference_sum_lower"]) + difference.lower),
            "difference_sum_upper": str(F(prior["difference_sum_upper"]) + difference.upper)}
    return {"freeze_sha256": state["freeze_sha256"], "completed_blocks": count,
        "previous_observation_chain_sha256": identity({"previous": state["previous_observation_chain_sha256"],
            "case_id": observation["case_id"], "observation_sha256": identity(observation)}),
        "hypotheses": following,
        "all_four_hypotheses_crossed": all(value["first_crossing_block"] is not None for value in following.values())}


def verify_frozen(directory):
    directory = Path(directory)
    value = read(directory / "FROZEN.json")
    require(value["status"] == "all_five_original_checkpoints_and_four_hypotheses_frozen_before_new_draws"
            and value["actual_complete_models_restored"] == 5
            and value["fresh_OS_primitive_draws_before_freeze"] == value["new_generated_paths"] == 0
            and value["optimizer_updates"] == value["autograd_calls"] == 0
            and value["betting_plan"] == make_plan().json()
            and len(value["models"]) == 5 and len(value["hypotheses"]) == 4,
            "A complete real five-model freeze is required before new OS draws")
    originals = {row["endpoint"]: row for row in original_models()["models"]}
    require(set(value["models"]) == set(value["checkpoint_files"]) == set(originals)
            and value["protocol_sha256"] == value["source_pins"]["protocol_sha256"]
            == sha(Path(__file__).with_name("PROTOCOL.json"))
            and value["population"] == {**population_definition(), "execution_environment": value["detailed_environment"]}
            and value["objective"] == objective_definition(),
            "The original five-model family, registered population or objective changed")
    for name, row in originals.items():
        model = value["models"][name]
        require(all(model[key] == row[key] for key in
                    ("checkpoint_sha256", "checkpoint_tensor_tree_sha256", "model_sha256", "completed_updates"))
                and model["all_original_model_buffers_Adam_restored"]
                and len(model["optimizer_step_counts"]) == 55
                and set(model["optimizer_step_counts"].values()) == {row["completed_updates"]},
                "The original complete model or all55 Adam counters changed")
    for h, claim in zip(hypotheses(), value["hypotheses"], strict=True):
        require(all(claim[key] == item for key, item in h.items()) and claim["alpha"] == "1/80"
                and claim["threshold"] == "80"
                and claim["claim_relative_path"] == f"alpha-ledger/candidate-{h['index']:09d}.json"
                and sha(directory / claim["claim_relative_path"]) == claim["claim_sha256"],
                "The fixed four one-use alpha slots changed")
        proposal = claim["proposal"]
        require(proposal["candidate_index"] == h["index"]
                and proposal["incumbent_model_sha256"] == originals[h["reference"]]["model_sha256"]
                and proposal["candidate_model_sha256"] == originals[h["candidate"]]["model_sha256"]
                and proposal["population_sha256"] == value["population_sha256"]
                and proposal["objective_sha256"] == value["objective_sha256"]
                and proposal["proposer_history_sha256"] == original_models()["historical_complete_training_result_sha256"],
                "An alpha claim is bound to another model, history, population or objective")
        require(read(directory / claim["claim_relative_path"]) == {
                    "proposal": proposal, "plan_sha256": identity(make_plan().json()),
                    "candidate_alpha": "1/80", "not_refunded_after_failure_or_inconclusive": True},
                "The original once-only alpha-ledger receipt changed")
    require(read(directory / "alpha-ledger/FAMILY.json") == make_plan().json(),
            "The retained family spending rule differs")
    require(identity(value["population"]) == value["population_sha256"]
            and identity(value["objective"]) == value["objective_sha256"], "Objective/population identity changed")
    return value
