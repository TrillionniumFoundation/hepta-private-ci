"""CPU-only direct construction of fixed event and finite budget policy weights."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from artifact import Q, MAX_EVENTS, SCHEMA, FIELDS, SHAPES, canonical, sha, array_identity


def compile_weights(provider_repo, output):
    if "torch" in sys.modules:
        raise ValueError("weight construction must run in a fresh CPU-only process")
    sys.path.insert(0, str(Path(provider_repo).resolve()))
    from tools.hcsn.direct_programmed_stem_20261227.r2 import provider as p
    contract = p.source_contract()
    bank = p.knowledge.build_default_bank()
    original_bank = bank.snapshot()
    skills, policies, banks = [], [], []
    for k in range(2):
        if k:
            candidate = bank.propose_edit({"execution_cost": [0., .2, .1, .4]})
            if not candidate.accepted:
                raise ValueError("declared exact price edit was rejected")
            bank.adopt(candidate, bank.generation)
        skill = p.skill_for_bank(bank, k + 1)
        policy = p.bp.compile_budget_policies(skill.generation)
        skills.append(skill)
        policies.append(policy)
        banks.append(bank.snapshot())
    bank.rollback(original_bank, bank.generation)
    rolled = p.skill_for_bank(bank, 3)
    if any(s.protected_digest != skills[0].protected_digest for s in (*skills, rolled)):
        raise ValueError("price update modified protected physics")
    if not np.array_equal(rolled.generation.tensors["cost"], skills[0].generation.tensors["cost"]):
        raise ValueError("rollback did not restore the exact cost weights")
    action_cost = np.stack([s.generation.tensors["cost"] for s in skills])
    exact_costs = [Fraction.from_float(float(x)) for x in action_cost.flat]
    denominator = max(c.denominator for c in exact_costs)
    if denominator != 1 << 56 or any(denominator % c.denominator for c in exact_costs):
        raise ValueError("this profile requires the declared common 2^56 cost denominator")
    units = np.array([int(c * denominator) for c in exact_costs], dtype="<i8").reshape(2, 2)
    maximum_ledger = int(units.max()) * (MAX_EVENTS + 3)
    if maximum_ledger >= 1 << 63:
        raise ValueError("64 observed events plus a three-step policy can overflow int64")
    alpha = np.zeros(SHAPES["alpha"], dtype="<f8")
    policy_units = np.zeros(SHAPES["policy_cost_units"], dtype="<i8")
    policy_action = np.full(SHAPES["policy_action"], -1, dtype="<i8")
    policy_valid = np.zeros(SHAPES["policy_valid"], dtype="<i8")
    for k, policy in enumerate(policies):
        if [len(level.costs) for level in policy.levels] != [1, 3, 19, 723]:
            raise ValueError("unexpected complete finite-policy inventory")
        for depth, level in enumerate(policy.levels):
            n = len(level.costs)
            alpha[k, depth, :n] = level.alpha
            policy_action[k, depth, :n] = level.actions
            policy_valid[k, depth, :n] = 1
            for i, cost in enumerate(level.costs):
                exact = cost * denominator
                if exact.denominator != 1 or not 0 <= exact <= 3 * int(units.max()):
                    raise ValueError("policy cost exceeds the exact dyadic bound")
                policy_units[k, depth, i] = exact.numerator
    source = skills[0].generation.tensors
    arrays = dict(event_weights=np.array(skills[0].event_weights, dtype="<f8"),
        endpoint_weights=np.array(source["transition"][:, :, 1], dtype="<f8"),
        action_profiles_q24=np.array([[round(x * Q) for x in p.bf.action_profile(v)] for v in p.CONTRACT["action_profiles"]], dtype="<i8"),
        action_cost=np.array(action_cost, dtype="<f8"), action_cost_units=units,
        alpha=alpha, policy_cost_units=policy_units, policy_action=policy_action, policy_valid=policy_valid,
        price_coefficients=np.array([[float(x) for x in b["weights"][row][bank.names.index("execution_cost"):
                       bank.names.index("execution_cost") + 1]] for b in banks for row in range(4)], dtype="<f8").reshape(2, 4))
    arrays.update({name: np.array(source[name], dtype="<f8") for name in ("rates", "duration", "emission", "gross_utility", "discount")})
    if set(arrays) != set(SHAPES) or any(a.shape != SHAPES[n] for n, a in arrays.items()):
        raise AssertionError("compiled array inventory is inconsistent")
    if p.source_contract() != contract or "torch" in sys.modules:
        raise ValueError("construction sources changed or Torch was imported")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    with (output / "weights.npz").open("xb") as f:
        np.savez(f, **arrays)
    body = dict(schema=SCHEMA, construction_device="cpu", training_examples=0, optimizer_steps=0,
        gpu_weight_updates=0, scale=Q, max_events=MAX_EVENTS, max_batch=64,
        profile_count=2, profile_names=["base", "execution-price-edit"], horizon=3,
        policy_counts=[1, 3, 19, 723], feature_fields=list(FIELDS), action_order=["stop", "hold", "emit"],
        cost_denominator=denominator, maximum_ledger_plus_policy_units=maximum_ledger,
        signed_integer_limit=(1 << 63) - 1,
        raw_input_fields=p.CONTRACT["input_fields"],
        exact_compatibility_scope="Only the two authored prices, declared Q24 duration/power/resource profiles, budgets in [0,8], and at most 64 observed events plus horizon <=3.",
        observed_profile_mismatch="rejected; this restricted model is not a drop-in encoder for all v2 provider inputs",
        posterior_input_coordinate=False, state_update="z_next=z@F[action,observation]; p=z_next/sum(z_next)",
        scan="positive 2x2 matrix prefix products; normalization chooses a projective chart",
        cost_edit="select immutable price profile; protected event/prediction matrices and past cost remain fixed",
        scope_authentication=False, external_action_authority=False, dense_quality_contribution_claim=False,
        profiles=[dict(index=k, bank_identity=banks[k]["model_identity"], skill_identity=skills[k].model_digest,
                       policy_identity=policies[k].model_identity, cost_exact=[p.bp.rational_payload(float(x)) for x in action_cost[k]]) for k in range(2)],
        protected_physical_identity=skills[0].protected_digest,
        source_contract=contract, implementation_sources={n: sha(Path(__file__).with_name(n)) for n in
             ("artifact.py", "compile_projective.py", "projective_model.py")},
        arrays={n: array_identity(a) for n, a in arrays.items()}, weights_sha256=sha(output / "weights.npz"),
        float64_scalars=sum(a.size for a in arrays.values() if a.dtype.kind == "f"),
        int64_scalars=sum(a.size for a in arrays.values() if a.dtype.kind == "i"),
        valid_policy_float64_scalars=sum(level.alpha.size for policy in policies for level in policy.levels),
        rollback_exact=True)
    body["identity"] = hashlib.sha256(canonical(body)).hexdigest()
    (output / "manifest.json").write_bytes(canonical(body) + b"\n")
    print(json.dumps({k: body[k] for k in ("identity", "float64_scalars", "int64_scalars", "maximum_ledger_plus_policy_units")}))
    return body


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-repo", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    compile_weights(args.provider_repo, args.output)
