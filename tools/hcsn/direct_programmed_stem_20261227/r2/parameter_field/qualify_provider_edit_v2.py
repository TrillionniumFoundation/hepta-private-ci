"""Apply exactly gated PFT v2 weights through the frozen stateful provider."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import numpy as np
from . import graph_edit_v2 as ge
from .. import provider as p, readback
from ..qualify_budget_provider import wire, normalized, mutation


def require(condition, message):
    if not condition:
        raise ValueError(message)


def qualify(out):
    out.mkdir(parents=True, exist_ok=False)
    db = out / "provider.sqlite"
    scope = dict(principal="local-provider", run="parameter-field-endpoint-v2", cell="shared")
    instance = p.Provider(db)
    report = dict(schema="hepta.hcsn.parameter-field-provider-integration.v2", passed=False)
    try:
        initial = instance.initialize(scope, budget_q24=p.Q//2)
        first_wire = wire(initial, "first-physical-event", 0, 1, p.Q//2)
        first = instance.mutate(normalized(first_wire), scope)
        old_state = instance.store.read(scope)["state"]
        prices = p.knowledge.KnowledgeBank.restore(old_state["bank"]).coefficients("execution_cost")
        contract = ge.identity(dict(names=["bias", "time_price", "energy_price", "resource_price"],
            scales=[1, 1, 1, 1], units=["utility", "utility/second", "utility/joule", "utility/resource"]))
        boundary = np.array([[1, 0, 0, 0], [1, 2, 10, 1]], dtype=float)
        shards = [ge.Shard("time", (0, 1), prices[:2, None], boundary[:, :2],
                          ge.graph_metric([8, 2], [(0, 1, .25)]), contract),
                  ge.Shard("resource", (2, 3), prices[2:, None], boundary[:, 2:],
                          ge.graph_metric([3, 1], [(0, 1, .5)]), contract)]
        coefficients, field = ge.solve(shards, [[0.0], [.8]], trust_radius=1.0)
        require(field["accepted"], field)
        require(coefficients[0, 0] == 0.0, "declared bias anchor not materialized exactly")
        prices = coefficients[:, 0].tolist()
        require(np.max(np.abs(boundary@prices-[0.0, .8])) < 3e-12, "gated materialized field endpoint differs")
        proposal = instance.mutate(mutation(first, "field-proposal", "propose_cost", {"coefficients":prices}), scope)
        adopted = instance.mutate(mutation(proposal, "field-adoption", "adopt", {"candidate_id":proposal["candidate_id"]}), scope)
        new_state = instance.store.read(scope)["state"]
        stored_prices = p.knowledge.KnowledgeBank.restore(new_state["bank"]).coefficients("execution_cost")
        require(np.array_equal(stored_prices, coefficients[:, 0]), "provider changed the exactly gated weights")
        require(hashlib.sha256(stored_prices.astype("<f8").tobytes()).hexdigest() == field["weight_sha256"], "provider materialization digest differs")
        require(adopted["generation"] == 2 and adopted["model_identity"] != initial["model_identity"], "adoption identity failed")
        require(new_state["skill"]["protected_digest"] == old_state["skill"]["protected_digest"], "physical field changed")
        require(adopted["posterior"] == first["posterior"] and adopted["spent_utility_exact"] == first["spent_utility_exact"], "adoption rewrote history")
        require(instance.read(scope)["feature_vector_q24"] == adopted["feature_vector_q24"], "adoption next-use failed")
        instance.close(); instance = p.Provider(db)
        require(instance.read(scope)["model_identity"] == adopted["model_identity"], "cold restore changed weights")
        used = instance.mutate(normalized(wire(adopted, "edited-physical-event", 0, 0, p.Q//2)), scope)
        expected_spent = p.bp.exact(first["spent_utility_exact"]) + Fraction.from_float(used["observed_cost"])
        require(p.bp.exact(used["spent_utility_exact"]) == expected_spent, "exact cost history changed")
        rolled = instance.mutate(mutation(used, "field-rollback", "rollback", {"target_revision":1}), scope)
        require(rolled["generation"] == 3 and rolled["model_identity"] == initial["model_identity"], "rollback numeric identity failed")
        require(rolled["posterior"] == used["posterior"] and rolled["spent_utility_exact"] == used["spent_utility_exact"], "rollback rewound history")
        before_read = instance.store.read(scope)
        recovered = readback.read_original(db, scope, first_wire)
        require(recovered["found"] and not recovered["executed"], "original readback failed")
        require(recovered["original_response"]["feature_vector_q24"] == first["feature_vector_q24"], "original output changed")
        require(instance.store.read(scope) == before_read, "readback mutated journal")
        audit = instance.store.audit(scope)
        require(audit["committed_events"] == 6, "unexpected extra mutation")
        report.update(passed=True, field=field, applied_coefficients=prices, endpoint=[0.0, .8],
            generations=[initial["generation"], adopted["generation"], rolled["generation"]],
            model_identities=[initial["model_identity"], adopted["model_identity"], rolled["model_identity"]],
            actions=[first["selected_action_q24"], adopted["selected_action_q24"], used["selected_action_q24"], rolled["selected_action_q24"]],
            roots_before=first["root_values"], roots_after=adopted["root_values"],
            posterior_preserved_at_adoption=True, posterior_preserved_at_rollback=True,
            protected_dynamics_preserved=True, past_cost_preserved=True,
            exact_gated_weights_materialized=True, post_gate_coefficient_changes=0,
            first_spent=first["spent_utility_exact"], final_spent=rolled["spent_utility_exact"],
            physical_events=rolled["event_count"], journal_audit=audit,
            read_only_recovery=recovered, original_physical_event_reexecuted=False,
            provider_source_sha256=hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest(),
            field_source_sha256=hashlib.sha256(Path(ge.__file__).read_bytes()).hexdigest(),
            qualifier_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    finally:
        instance.close()
        (out/"QUALIFICATION.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({k:report[k] for k in ("passed", "generations", "actions", "physical_events")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    qualify(Path(parser.parse_args().output))
