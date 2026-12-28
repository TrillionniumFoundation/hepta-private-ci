"""Process-backed typed knowledge and HCSN state; local advisory authority only."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from types import MappingProxyType
import numpy as np
from . import journal
from . import budget_features as bf
from .knowledge.budget import budget_policies as bp
from .dynamics import core as dynamics
from .knowledge import typed_knowledge as knowledge
from .. import finite_control as fc

SCHEMA = "hepta.hcsn.composed-provider.v2"
BRIDGE = "hcsn.shared-encoder.bridge.v2"
Q = 1 << 24
CONTRACT = dict(schema=SCHEMA, internal_time_to_seconds=1,
    time_mapping="declared synthetic law, not a physical calibration",
    max_events=64, horizon_decisions=3, publication_generation_minimum=1,
    input_fields=["action_index", "observation_index", "duration_seconds",
                  "power_watts", "resource_amount", "episode_budget_utility"],
    feature_fields=["posterior_ready", "hold_endpoint_ready", "emit_endpoint_ready",
                    "hold_value_div4", "emit_value_div4", "value_div4",
                    "observed_cost_div4", "budget_margin_div256", "stop_value_div4"],
    decision_head_fields=["stop_value_div4", "hold_value_div4", "emit_value_div4"],
    decision_action_order=["stop", "hold", "emit"],
    exact_budget_constraint="maximum undiscounted cost over all conditional branches",
    future_cost_coordinates="Q24 action profiles",
    action_profiles=[dict(duration=.4, power=0., resource=0.),
                     dict(duration=.8, power=5., resource=3.02)],
    execution_price_bounds=[0., 1.], scope_authentication=False,
    external_action_authority=False, dense_stem_integrated=False)


def strict_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("duplicate JSON key")
            result[k] = v
        return result
    def bad_constant(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)


def input_digest(values):
    payload = b"hepta.neuron.shared-encoder.input.q24.v1" + len(values).to_bytes(8, "big")
    payload += b"".join(v.to_bytes(8, "big", signed=True) for v in values)
    return hashlib.sha256(payload).hexdigest()


def source_contract():
    files = [Path(p) for p in (__file__, journal.__file__, dynamics.__file__,
             fc.__file__, dynamics.phase.__file__, knowledge.__file__, bf.__file__, bp.__file__)]
    files += [Path(__file__).with_name("readback.py")]
    files += [Path(knowledge.__file__).with_name(n) for n in ("catalog.py", "pft_constraints.py")]
    return dict(contract=CONTRACT, sources={str(p.relative_to(Path(__file__).parents[1])):
                hashlib.sha256(p.read_bytes()).hexdigest() for p in files})


def _array_payload(array):
    return dict(dtype=array.dtype.str, shape=list(array.shape), values=array.reshape(-1).tolist())


def skill_payload(skill):
    g = skill.generation
    if g.parent_id is not None or g.parent_digest is not None:
        raise ValueError("publication lineage belongs to the provider journal")
    return dict(spec={k: g.tensors[k].tolist() for k in dynamics.SPEC_SHAPES},
                generation_id=g.generation_id, model_digest=skill.model_digest,
                protected_digest=skill.protected_digest,
                tables={k: _array_payload(v) for k, v in fc.numeric_tables(g).items()},
                event_weights=_array_payload(skill.event_weights),
                prediction_weights=_array_payload(skill.prediction_weights))


def restore_skill(payload):
    if type(payload) is not dict or set(payload) != {"spec", "generation_id", "model_digest",
            "protected_digest", "tables", "event_weights", "prediction_weights"}:
        raise ValueError("invalid persisted skill fields")
    baseline = dynamics.compile_skill(payload["spec"], 3, payload["generation_id"])
    if (baseline.model_digest != payload["model_digest"]
            or baseline.protected_digest != payload["protected_digest"]):
        raise ValueError("persisted skill identity differs from its declared law")
    def read_array(value, reference):
        if type(value) is not dict or set(value) != {"dtype", "shape", "values"}:
            raise ValueError("invalid persisted tensor")
        if (value["dtype"] != reference.dtype.str or value["shape"] != list(reference.shape)
                or type(value["values"]) is not list or len(value["values"]) != reference.size):
            raise ValueError("persisted tensor layout mismatch")
        allowed = (int, float) if reference.dtype.kind == "f" else (int,)
        if any(type(v) not in allowed for v in value["values"]):
            raise ValueError("persisted tensor contains nonnumeric values")
        a = np.array(value["values"], dtype=reference.dtype).reshape(reference.shape)
        if fc.tensor_digest(a) != fc.tensor_digest(reference):
            raise ValueError("persisted tensor differs from declared compiled weights")
        return np.frombuffer(a.tobytes(), dtype=a.dtype).reshape(a.shape)
    reference = fc.numeric_tables(baseline.generation)
    if type(payload["tables"]) is not dict or set(payload["tables"]) != set(reference):
        raise ValueError("persisted table inventory mismatch")
    arrays = {k: read_array(payload["tables"][k], v) for k, v in reference.items()}
    g = fc.Generation(baseline.generation.generation_id, None, None, 3,
        MappingProxyType({k: arrays[k] for k in baseline.generation.tensors}),
        tuple((arrays[f"alpha_{h}"], arrays[f"action_{h}"], arrays[f"children_{h}"]) for h in range(4)))
    return dynamics.Skill(g, read_array(payload["event_weights"], baseline.event_weights),
        read_array(payload["prediction_weights"], baseline.prediction_weights),
        baseline.model_digest, baseline.protected_digest)


def observed_cost(bank, duration, power, resources):
    t, w, r = (bank.quantity(v, unit) for v, unit in
               ((duration, "second"), (power, "watt"), (resources, "resource")))
    return bank.apply("execution_cost", t, bank.apply("energy", w, t), r).si_value


def skill_for_bank(bank, generation):
    prices = bank.coefficients("execution_cost")
    if np.any(prices < 0) or np.any(prices > 1):
        raise ValueError("adapter execution-price coefficients must lie in [0,1]")
    spec = dynamics.default_spec()
    spec["cost"] = [observed_cost(bank, *bf.action_profile(p))
                    for p in CONTRACT["action_profiles"]]
    return dynamics.compile_skill(spec, 3, "publication-" + str(generation))


def bundle_identity(bank, skill, policies):
    return journal.digest(dict(contract=source_contract(), bank=bank.model_identity,
                               numeric_dynamics=fc.generation_digest(skill.generation),
                               budget_policies=policies.model_identity))


def _restore(state, scope):
    keys = {"schema", "generation", "model_identity", "contract", "bank", "skill",
            "session", "spent_utility_exact", "last_cost", "episode_budget", "proposal",
            "budget_policies", "profile_mismatches"}
    if type(state) is not dict or set(state) != keys or state["schema"] != SCHEMA:
        raise ValueError("invalid provider snapshot")
    if state["contract"] != source_contract():
        raise ValueError("provider source or typed contract changed")
    journal.counter(state["generation"], "publication generation", 1)
    bank, skill = knowledge.KnowledgeBank.restore(state["bank"]), restore_skill(state["skill"])
    policies = bp.restore_budget_policies(state["budget_policies"], skill.generation)
    if state["model_identity"] != bundle_identity(bank, skill, policies):
        raise ValueError("provider model identity mismatch")
    expected = skill_for_bank(bank, state["generation"])
    if skill.model_digest != expected.model_digest:
        raise ValueError("objective tables differ from current authored price weights")
    session = dynamics.restore_session(skill, state["session"], journal.digest(scope))
    bf.valid_spent(state["spent_utility_exact"])
    if type(state["profile_mismatches"]) is not int or not 0 <= state["profile_mismatches"] <= session.revision:
        raise ValueError("invalid profile mismatch count")
    for k in ("last_cost",):
        v = state[k]
        if type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 2048:
            raise ValueError("invalid observed cost ledger")
    b = state["episode_budget"]
    if b is not None and (type(b) not in (int, float) or not math.isfinite(b) or not 0 <= b <= 8):
        raise ValueError("invalid episode budget")
    return bank, skill, session, policies


def features(state, session, policies):
    return bf.features(session, policies, state["spent_utility_exact"], state["last_cost"],
                       state["episode_budget"], state["profile_mismatches"], CONTRACT["max_events"])


class Provider:
    def __init__(self, path):
        self.store = journal.Journal(path)

    def close(self):
        self.store.close()

    def initialize(self, scope, prior_ready=.4, budget_q24=None):
        scope = json.loads(journal.scope_key(scope))
        if budget_q24 is not None and (type(budget_q24) is not int or not 0 <= budget_q24 <= 8*Q):
            raise ValueError("initial budget must be bounded Q24")
        def create(current):
            if current is not None:
                raise ValueError("session already exists")
            bank = knowledge.build_default_bank()
            skill = skill_for_bank(bank, 1)
            session = dynamics.start_session(skill, prior_ready, journal.digest(scope))
            policies = bp.compile_budget_policies(skill.generation)
            state = dict(schema=SCHEMA, generation=1, model_identity=bundle_identity(bank, skill, policies),
                contract=source_contract(), bank=bank.snapshot(), skill=skill_payload(skill),
                session=session.snapshot(), spent_utility_exact=bp.rational_payload(0), last_cost=0.,
                episode_budget=None if budget_q24 is None else budget_q24/Q, proposal=None,
                profile_mismatches=0, budget_policies=policies.snapshot())
            return state, features(state, session, policies)
        return self.store.transact(scope, "initialize", -1, 1,
                                   {"op": "initialize", "prior_ready": prior_ready, "budget_q24": budget_q24}, create)

    def read(self, scope):
        current = self.store.read(scope)
        bank, _, session, policies = _restore(current["state"], scope)
        s = current["state"]
        return dict(ok=True, revision=current["revision"], generation=current["generation"],
            model_identity=s["model_identity"], **features(s, session, policies))

    def mutate(self, request, scope):
        request = strict_json(journal.canonical(request))
        scope = json.loads(journal.scope_key(scope))
        required = {"op", "request_id", "expected_revision", "expected_generation", "payload"}
        if type(request) is not dict or set(request) != required or type(request["payload"]) is not dict:
            raise ValueError("invalid mutation envelope")
        op, payload = request["op"], request["payload"]
        if op not in ("encode", "propose_cost", "adopt", "rollback"):
            raise ValueError("unknown provider operation")

        def transition(state):
            if state is None:
                raise ValueError("initialize this scope first")
            bank, skill, session, policies = _restore(state, scope)
            if op == "encode":
                if set(payload) != {"input_features_q24", "encoder_digest", "input_digest", "bridge_request_id"}:
                    raise ValueError("invalid encode payload")
                if payload["bridge_request_id"] != request["request_id"]:
                    raise ValueError("inner and outer request identities differ")
                if payload["encoder_digest"] != state["model_identity"]:
                    raise ValueError("request is bound to another encoder")
                journal.identity(payload["input_digest"])
                x = payload["input_features_q24"]
                if (type(x) is not list or len(x) != 6
                        or any(type(v) is not int or not 0 <= v <= 8*Q for v in x)
                        or x[0] not in (0, Q) or x[1] not in (0, Q)):
                    raise ValueError("encode requires six bounded typed Q24 coordinates")
                if input_digest(x) != payload["input_digest"]:
                    raise ValueError("input digest does not bind the actual canonical Q24 bytes")
                v = [z/Q for z in x]
                action, observation = int(v[0]), int(v[1])
                if abs(v[2]-float(skill.generation.tensors["duration"][action])) > .5/Q:
                    raise ValueError("duration differs from declared action law")
                if session.revision >= CONTRACT["max_events"]:
                    raise ValueError("bounded episode exhausted")
                if state["episode_budget"] is not None and state["episode_budget"] != v[5]:
                    raise ValueError("episode budget binding changed")
                cost = observed_cost(bank, *v[2:5])
                session.observe(fc.ACTIONS[action], fc.OBSERVATIONS[observation])
                conforming = tuple(v[2:5]) == bf.action_profile(CONTRACT["action_profiles"][action])
                state.update(session=session.snapshot(),
                    spent_utility_exact=bf.add_cost(state["spent_utility_exact"], cost),
                    profile_mismatches=state["profile_mismatches"] + int(not conforming),
                    last_cost=cost, episode_budget=v[5])
            elif op == "propose_cost":
                if set(payload) != {"coefficients"}:
                    raise ValueError("invalid cost proposal")
                candidate = bank.propose_edit({"execution_cost": payload["coefficients"]})
                if not candidate.accepted:
                    raise ValueError("cost proposal rejected: " + str(candidate.diagnostics))
                bank.adopt(candidate, bank.generation)
                replacement = skill_for_bank(bank, state["generation"]+1)
                if replacement.protected_digest != skill.protected_digest:
                    raise ValueError("cost proposal changed protected physical weights")
                candidate_policies = bp.compile_budget_policies(replacement.generation)
                proposal = dict(parent_identity=state["model_identity"], parent_generation=state["generation"],
                    bank=bank.snapshot(), skill=skill_payload(replacement), budget_policies=candidate_policies.snapshot())
                proposal["candidate_id"] = journal.digest(proposal)
                state["proposal"] = proposal
                return state, dict(candidate_id=proposal["candidate_id"], adopted=False,
                    old_cost=skill.generation.tensors["cost"].tolist(),
                    candidate_cost=replacement.generation.tensors["cost"].tolist(),
                    before=features(state, session, policies),
                    after=features(state, session.rebind(replacement), candidate_policies),
                    physical_state_unchanged=True, protected_weights_unchanged=True)
            elif op == "adopt":
                proposal = state["proposal"]
                if (set(payload) != {"candidate_id"} or type(proposal) is not dict
                        or payload["candidate_id"] != proposal["candidate_id"]
                        or proposal["parent_identity"] != state["model_identity"]
                        or proposal["parent_generation"] != state["generation"]
                        or journal.digest({k:v for k,v in proposal.items() if k != "candidate_id"}) != proposal["candidate_id"]):
                    raise ValueError("stale or mismatched proposal")
                bank = knowledge.KnowledgeBank.restore(proposal["bank"])
                replacement = restore_skill(proposal["skill"])
                policies = bp.restore_budget_policies(proposal["budget_policies"], replacement.generation)
                session = session.rebind(replacement)
                state.update(generation=state["generation"]+1, bank=bank.snapshot(),
                    skill=skill_payload(replacement), session=session.snapshot(), proposal=None,
                    model_identity=bundle_identity(bank, replacement, policies), budget_policies=policies.snapshot())
            else:
                if set(payload) != {"target_revision"}:
                    raise ValueError("invalid rollback request")
                target = self.store.snapshot_at(scope, payload["target_revision"])
                target_bank, target_skill, _, _ = _restore(target, scope)
                if target_skill.protected_digest != skill.protected_digest:
                    raise ValueError("rollback would reinterpret physical state")
                bank.rollback(target_bank.snapshot(), bank.generation)
                replacement = skill_for_bank(bank, state["generation"]+1)
                policies = bp.compile_budget_policies(replacement.generation)
                session = session.rebind(replacement)
                state.update(generation=state["generation"]+1, bank=bank.snapshot(),
                    skill=skill_payload(replacement), session=session.snapshot(), proposal=None,
                    model_identity=bundle_identity(bank, replacement, policies), budget_policies=policies.snapshot())
            _restore(state, scope)
            return state, features(state, session, policies)

        return self.store.transact(scope, request["request_id"], request["expected_revision"],
                                  request["expected_generation"], request, transition)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--budget-q24", type=int)
    parser.add_argument("--bridge", action="store_true")
    args = parser.parse_args()
    scope = {"principal": "local-provider", "run": args.scope, "cell": "shared"}
    provider = Provider(args.db)
    try:
        if args.init:
            result = provider.initialize(scope, budget_q24=args.budget_q24)
        else:
            raw = sys.stdin.buffer.readline(journal.MAX_JSON_BYTES+1)
            if len(raw) > journal.MAX_JSON_BYTES or not raw:
                raise ValueError("one bounded JSON request line required")
            request = strict_json(raw)
            if args.bridge:
                keys = {"schema", "request_id", "generation", "encoder_digest", "input_digest",
                        "input_features_q24", "expected_revision"}
                if type(request) is not dict or set(request) != keys or request["schema"] != BRIDGE:
                    raise ValueError("invalid canonical bridge envelope")
                normalized = dict(op="encode", request_id=request["request_id"],
                    expected_generation=request["generation"], expected_revision=request["expected_revision"],
                    payload={k:request[k] for k in ("encoder_digest", "input_digest", "input_features_q24")})
                normalized["payload"]["bridge_request_id"] = request["request_id"]
                result = provider.mutate(normalized, scope)
                result = dict(schema=BRIDGE, request_id=request["request_id"], generation=result["generation"],
                    encoder_digest=request["encoder_digest"], input_digest=request["input_digest"],
                    feature_vector_q24=result["feature_vector_q24"], provider_revision=result["revision"],
                    model_identity=result["model_identity"], provider_scope=args.scope)
            elif request == {"op": "read"}:
                result = provider.read(scope)
            elif request == {"op": "audit"}:
                result = provider.store.audit(scope)
            else:
                result = provider.mutate(request, scope)
        print(journal.canonical(result), flush=True)
        return 0
    except Exception as error:
        print(journal.canonical(dict(ok=False, error=type(error).__name__, message=str(error))), flush=True)
        return 2
    finally:
        provider.close()


if __name__ == "__main__":
    raise SystemExit(main())
