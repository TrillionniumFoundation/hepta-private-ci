"""Optional persisted-artifact deployment beside the frozen v2 provider.

Parameter publication is explicitly pinned. This local advisory process has
the same nine Q24 feature contract and no external action authority.
"""

import argparse
from dataclasses import dataclass, replace
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

from ... import provider as base
from ... import readback
from . import portable_weights as portable

journal,knowledge,dynamics,fc,bp,bf = (base.journal,base.knowledge,base.dynamics,
                                     base.fc,base.bp,base.bf)
SCHEMA = "hepta.hcsn.artifact-provider.v1"
ARTIFACT_SCHEMA = "hepta.hcsn.published-parameter-artifact.v1"
BRIDGE,Q = base.BRIDGE,base.Q
MAX_ARTIFACT_BYTES = 262144


def _copy(value):
    return base.strict_json(journal.canonical(value))


def source_contract():
    if base.SCHEMA != "hepta.hcsn.composed-provider.v2" or len(base.CONTRACT["feature_fields"]) != 9:
        raise ValueError("artifact deployment requires the frozen nine-feature v2 interface")
    return dict(schema=SCHEMA,base=base.source_contract(),
        sources={Path(p).name:hashlib.sha256(Path(p).read_bytes()).hexdigest()
                 for p in (__file__,portable.__file__)},
        imported_identity="explicit whole-artifact publication pin; no identity rounding",
        physical_validation="exact declared input and physical tensors",
        parameter_validation="persisted tables and independent exact-rational alpha error bound",
        scope_authentication=False,external_action_authority=False,dense_stem_integrated=False)


def _parameter_identity(bank,skill,policies):
    """Coefficient/layout content, independent of deployment and generation counters."""
    return journal.digest(dict(schema="hepta.hcsn.parameter-content.v1",
        bank_contract=bank.snapshot()["contract_identity"],bank_weights=fc.tensor_digest(bank.weights),
        dynamics={k:fc.tensor_digest(a) for k,a in fc.numeric_tables(skill.generation).items()},
        event_weights=fc.tensor_digest(skill.event_weights),
        prediction_weights=fc.tensor_digest(skill.prediction_weights),
        budget_levels=[dict(alpha=fc.tensor_digest(x.alpha),actions=fc.tensor_digest(x.actions),
            children=fc.tensor_digest(x.children),costs=[bp.rational_payload(c) for c in x.costs])
            for x in policies.levels]))


def _pack(bank,skill,policies):
    artifact=dict(schema=ARTIFACT_SCHEMA,interface=_copy(base.CONTRACT),bank=bank.snapshot(),
                  skill=base.skill_payload(skill),budget_policies=policies.snapshot(),
                  parameter_identity=_parameter_identity(bank,skill,policies))
    artifact["artifact_identity"]=journal.digest(artifact)
    if len(journal.canonical(artifact).encode()) > MAX_ARTIFACT_BYTES:
        raise ValueError("parameter artifact exceeds its bound")
    return artifact


@dataclass(frozen=True)
class LoadedArtifact:
    bank: object
    skill: object
    policies: object
    artifact_identity: str
    parameter_identity: str
    validation_report: dict


def load_artifact(artifact, *, expected_artifact_identity):
    """Require the external publication pin before constructing inference objects."""
    journal.identity(expected_artifact_identity)
    artifact=_copy(artifact)
    keys={"schema","interface","bank","skill","budget_policies","parameter_identity","artifact_identity"}
    if (type(artifact) is not dict or set(artifact) != keys or artifact["schema"] != ARTIFACT_SCHEMA
            or len(journal.canonical(artifact).encode()) > MAX_ARTIFACT_BYTES):
        raise ValueError("invalid bounded parameter artifact")
    if (artifact["artifact_identity"] != expected_artifact_identity
            or journal.digest({k:v for k,v in artifact.items() if k != "artifact_identity"}) != expected_artifact_identity):
        raise ValueError("published artifact pin does not bind the actual bytes")
    if journal.canonical(artifact["interface"]) != journal.canonical(base.CONTRACT):
        raise ValueError("artifact interface differs from the deployed v2 semantics")
    bank=knowledge.KnowledgeBank.restore(artifact["bank"])
    skill,skill_report=portable.restore_skill(artifact["skill"],
        expected_identity=artifact["skill"]["model_digest"])
    policies,budget_report=portable.restore_budget(artifact["budget_policies"],skill.generation,
        expected_identity=artifact["budget_policies"]["model_identity"])
    # Fresh compilation is only a declared-law check here, never the imported alpha identity.
    expected=base.skill_for_bank(bank,1)
    if set(skill.generation.tensors) != set(expected.generation.tensors):
        raise ValueError("declared model tensor inventory differs")
    for key,array in skill.generation.tensors.items():
        if fc.tensor_digest(array) != fc.tensor_digest(expected.generation.tensors[key]):
            raise ValueError("artifact law differs from current typed prices or physical declaration: "+key)
    if skill.protected_digest != expected.protected_digest:
        raise ValueError("artifact protected physical weights differ")
    parameter_identity=_parameter_identity(bank,skill,policies)
    if artifact["parameter_identity"] != parameter_identity:
        raise ValueError("parameter content identity mismatch")
    return LoadedArtifact(bank,skill,policies,expected_artifact_identity,parameter_identity,
                          dict(skill=skill_report,budget=budget_report))


def author_artifact(coefficients=None, authoring_generation=1):
    """Author a literal v2 model locally; no data fitting or gradient operation."""
    journal.counter(authoring_generation,"authoring generation",1)
    bank=knowledge.build_default_bank()
    if coefficients is not None:
        candidate=bank.propose_edit({"execution_cost":coefficients})
        if not candidate.accepted:
            raise ValueError("invalid authored objective")
        bank.adopt(candidate,bank.generation)
    skill=base.skill_for_bank(bank,authoring_generation)
    policies=bp.compile_budget_policies(skill.generation)
    artifact=_pack(bank,skill,policies)
    load_artifact(artifact,expected_artifact_identity=artifact["artifact_identity"])
    return artifact


def deployment_identity(artifact):
    return journal.digest(dict(contract=source_contract(),artifact_identity=artifact["artifact_identity"],
                               parameter_identity=artifact["parameter_identity"]))


def _protected_bank(bank):
    index=bank.names.index("execution_cost")
    return fc.tensor_digest(np.delete(bank.weights,index,axis=1))


def _republish_parameters(skill,policies,publication_generation):
    """Advance publication labels while retaining historical coefficient bytes."""
    identifier="publication-"+str(journal.counter(publication_generation,"next publication",1))
    g=skill.generation
    generation=fc.Generation(identifier,None,None,g.horizon,g.tensors,g.levels)
    assembled=dynamics._assemble(generation)
    if (assembled.protected_digest != skill.protected_digest
            or fc.generation_digest(assembled.generation) != fc.generation_digest(g)):
        raise ValueError("metadata republication changed historical parameters")
    result=dynamics.Skill(assembled.generation,skill.event_weights,skill.prediction_weights,
                          assembled.model_digest,skill.protected_digest)
    return result,replace(policies,generation_id=identifier)


def _restore(state,scope):
    keys={"schema","generation","model_identity","contract","artifact","session",
          "spent_utility_exact","last_cost","episode_budget","profile_mismatches","proposal"}
    if type(state) is not dict or set(state) != keys or state["schema"] != SCHEMA:
        raise ValueError("invalid artifact provider snapshot")
    if state["contract"] != source_contract():
        raise ValueError("artifact provider code/deployment contract changed")
    journal.counter(state["generation"],"publication generation",1)
    loaded=load_artifact(state["artifact"],expected_artifact_identity=state["artifact"]["artifact_identity"])
    if state["model_identity"] != deployment_identity(state["artifact"]):
        raise ValueError("deployment identity differs from persisted parameter artifact")
    session=dynamics.restore_session(loaded.skill,state["session"],journal.digest(scope))
    bf.valid_spent(state["spent_utility_exact"])
    if type(state["profile_mismatches"]) is not int or not 0 <= state["profile_mismatches"] <= session.revision:
        raise ValueError("invalid profile mismatch count")
    value=state["last_cost"]
    if type(value) not in (int,float) or not math.isfinite(value) or not 0 <= value <= 2048:
        raise ValueError("invalid observed cost")
    budget=state["episode_budget"]
    if budget is not None and (type(budget) not in (int,float) or not math.isfinite(budget) or not 0 <= budget <= 8):
        raise ValueError("invalid bound episode budget")
    return loaded,session


def _outputs(state,session,policies):
    result=base.features(state,session,policies)
    result.update(artifact_identity=state["artifact"]["artifact_identity"],
                  parameter_identity=state["artifact"]["parameter_identity"],
                  deployment_code_identity=journal.digest(source_contract()))
    return result


class ArtifactProvider:
    def __init__(self,path):
        self.store=journal.Journal(path)

    def close(self):
        self.store.close()

    def initialize(self,scope,artifact,*,expected_artifact_identity,prior_ready=.4,budget_q24=None):
        scope=json.loads(journal.scope_key(scope))
        artifact=_copy(artifact)
        journal.identity(expected_artifact_identity)
        if budget_q24 is not None and (type(budget_q24) is not int or not 0 <= budget_q24 <= 8*Q):
            raise ValueError("initial budget must be bounded Q24")
        request=dict(op="initialize_artifact",artifact=artifact,expected_artifact_identity=expected_artifact_identity,
                     prior_ready=prior_ready,budget_q24=budget_q24)
        def create(current):
            if current is not None:
                raise ValueError("scope already initialized")
            loaded=load_artifact(artifact,expected_artifact_identity=expected_artifact_identity)
            session=dynamics.start_session(loaded.skill,prior_ready,journal.digest(scope))
            state=dict(schema=SCHEMA,generation=1,model_identity=deployment_identity(artifact),
                contract=source_contract(),artifact=artifact,session=session.snapshot(),
                spent_utility_exact=bp.rational_payload(0),last_cost=0.,
                episode_budget=None if budget_q24 is None else budget_q24/Q,
                profile_mismatches=0,proposal=None)
            return state,_outputs(state,session,loaded.policies)
        return self.store.transact(scope,"initialize",-1,1,request,create)

    def read(self,scope):
        current=self.store.read(scope)
        loaded,session=_restore(current["state"],scope)
        return dict(ok=True,revision=current["revision"],generation=current["generation"],
                    model_identity=current["state"]["model_identity"],
                    **_outputs(current["state"],session,loaded.policies))

    def mutate(self,request,scope):
        request=_copy(request)
        scope=json.loads(journal.scope_key(scope))
        if (type(request) is not dict or set(request) != {"op","request_id","expected_revision","expected_generation","payload"}
                or type(request["payload"]) is not dict):
            raise ValueError("invalid artifact-provider mutation envelope")
        op,payload=request["op"],request["payload"]
        if op not in ("encode","propose_cost","adopt","rollback"):
            raise ValueError("unknown artifact-provider operation")
        def transition(state):
            if state is None:
                raise ValueError("initialize this artifact scope first")
            loaded,session=_restore(state,scope)
            bank,skill,policies=loaded.bank,loaded.skill,loaded.policies
            if op == "encode":
                if set(payload) != {"input_features_q24","encoder_digest","input_digest","bridge_request_id"}:
                    raise ValueError("invalid encode payload")
                if payload["bridge_request_id"] != request["request_id"] or payload["encoder_digest"] != state["model_identity"]:
                    raise ValueError("request or encoder identity differs")
                journal.identity(payload["input_digest"])
                x=payload["input_features_q24"]
                if (type(x) is not list or len(x) != 6 or any(type(v) is not int or not 0 <= v <= 8*Q for v in x)
                        or x[0] not in (0,Q) or x[1] not in (0,Q)):
                    raise ValueError("encode requires the six bounded v2 typed coordinates")
                if base.input_digest(x) != payload["input_digest"]:
                    raise ValueError("input digest does not bind its actual coordinates")
                v=[z/Q for z in x]
                action,observation=int(v[0]),int(v[1])
                if abs(v[2]-float(skill.generation.tensors["duration"][action])) > .5/Q:
                    raise ValueError("duration differs from the declared action law")
                if session.revision >= base.CONTRACT["max_events"]:
                    raise ValueError("bounded episode exhausted")
                if state["episode_budget"] is not None and state["episode_budget"] != v[5]:
                    raise ValueError("episode budget binding changed")
                cost=base.observed_cost(bank,*v[2:5])
                session.observe(fc.ACTIONS[action],fc.OBSERVATIONS[observation])
                conforming=tuple(v[2:5]) == bf.action_profile(base.CONTRACT["action_profiles"][action])
                state.update(session=session.snapshot(),spent_utility_exact=bf.add_cost(state["spent_utility_exact"],cost),
                    last_cost=cost,episode_budget=v[5],profile_mismatches=state["profile_mismatches"]+int(not conforming))
            elif op == "propose_cost":
                if set(payload) != {"coefficients"}:
                    raise ValueError("invalid objective proposal")
                protected=_protected_bank(bank)
                candidate=bank.propose_edit({"execution_cost":payload["coefficients"]})
                if not candidate.accepted:
                    raise ValueError("objective proposal rejected")
                bank.adopt(candidate,bank.generation)
                replacement=base.skill_for_bank(bank,state["generation"]+1)
                if replacement.protected_digest != skill.protected_digest or _protected_bank(bank) != protected:
                    raise ValueError("objective edit changed protected knowledge or physical state weights")
                candidate_policies=bp.compile_budget_policies(replacement.generation)
                artifact=_pack(bank,replacement,candidate_policies)
                load_artifact(artifact,expected_artifact_identity=artifact["artifact_identity"])
                proposal=dict(parent_identity=state["model_identity"],parent_generation=state["generation"],artifact=artifact)
                proposal["candidate_id"]=journal.digest(proposal)
                state["proposal"]=proposal
                return state,dict(candidate_id=proposal["candidate_id"],
                    expected_artifact_identity=artifact["artifact_identity"],
                    candidate_parameter_identity=artifact["parameter_identity"],adopted=False,
                    old_cost=skill.generation.tensors["cost"].tolist(),candidate_cost=replacement.generation.tensors["cost"].tolist(),
                    before=_outputs(state,session,policies),
                    after=base.features(state,session.rebind(replacement),candidate_policies),
                    physical_state_unchanged=True,protected_weights_unchanged=True)
            elif op == "adopt":
                proposal=state["proposal"]
                if (set(payload) != {"candidate_id","expected_artifact_identity"} or type(proposal) is not dict
                        or payload["candidate_id"] != proposal["candidate_id"]
                        or proposal["parent_identity"] != state["model_identity"]
                        or proposal["parent_generation"] != state["generation"]
                        or journal.digest({k:v for k,v in proposal.items() if k != "candidate_id"}) != proposal["candidate_id"]):
                    raise ValueError("stale or mismatched objective proposal")
                candidate=load_artifact(proposal["artifact"],expected_artifact_identity=payload["expected_artifact_identity"])
                if (candidate.skill.protected_digest != skill.protected_digest or _protected_bank(candidate.bank) != _protected_bank(bank)
                        or candidate.bank.generation != bank.generation+1):
                    raise ValueError("adoption changed protected data or skipped the bank generation fence")
                session=session.rebind(candidate.skill)
                policies=candidate.policies
                state.update(generation=state["generation"]+1,artifact=proposal["artifact"],session=session.snapshot(),
                    model_identity=deployment_identity(proposal["artifact"]),proposal=None)
            else:
                if set(payload) != {"target_revision","expected_target_artifact_identity"}:
                    raise ValueError("rollback requires an explicitly pinned historical artifact")
                target=self.store.snapshot_at(scope,payload["target_revision"])
                previous,_=_restore(target,scope)
                if previous.artifact_identity != payload["expected_target_artifact_identity"]:
                    raise ValueError("historical rollback artifact differs from its expected publication")
                if previous.skill.protected_digest != skill.protected_digest or _protected_bank(previous.bank) != _protected_bank(bank):
                    raise ValueError("rollback would reinterpret physical state or protected knowledge")
                bank.rollback(previous.bank.snapshot(),bank.generation)
                # Preserve historical coefficients and advance publication/bank generation labels.
                historical_skill,historical_policies=_republish_parameters(previous.skill,previous.policies,state["generation"]+1)
                artifact=_pack(bank,historical_skill,historical_policies)
                restored=load_artifact(artifact,expected_artifact_identity=artifact["artifact_identity"])
                session=session.rebind(restored.skill)
                policies=restored.policies
                state.update(generation=state["generation"]+1,artifact=artifact,session=session.snapshot(),
                    model_identity=deployment_identity(artifact),proposal=None)
            _restore(state,scope)
            return state,_outputs(state,session,policies)
        return self.store.transact(scope,request["request_id"],request["expected_revision"],
                                   request["expected_generation"],request,transition)


def read_original(path,scope,wire):
    """The unchanged v2 read-only protocol; never constructs ArtifactProvider."""
    return readback.read_original(path,scope,wire)


def _wire_request(wire):
    keys={"schema","request_id","generation","encoder_digest","input_digest","input_features_q24","expected_revision"}
    if type(wire) is not dict or set(wire) != keys or wire["schema"] != BRIDGE:
        raise ValueError("invalid canonical v2 bridge envelope")
    return dict(op="encode",request_id=wire["request_id"],expected_generation=wire["generation"],
                expected_revision=wire["expected_revision"],payload=dict(
                    input_features_q24=wire["input_features_q24"],encoder_digest=wire["encoder_digest"],
                    input_digest=wire["input_digest"],bridge_request_id=wire["request_id"]))


def wire_response(result,wire,scope):
    return dict(schema=BRIDGE,request_id=wire["request_id"],generation=result["generation"],
        encoder_digest=wire["encoder_digest"],input_digest=wire["input_digest"],
        feature_vector_q24=result["feature_vector_q24"],provider_revision=result["revision"],
        model_identity=result["model_identity"],provider_scope=scope["run"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db")
    parser.add_argument("--scope")
    parser.add_argument("--init",action="store_true")
    parser.add_argument("--artifact")
    parser.add_argument("--expected-artifact-identity")
    parser.add_argument("--budget-q24",type=int)
    parser.add_argument("--bridge",action="store_true")
    parser.add_argument("--recover",action="store_true")
    parser.add_argument("--author-out")
    args=parser.parse_args()
    provider=None
    try:
        if args.author_out:
            artifact=author_artifact()
            with Path(args.author_out).open("x") as stream:
                stream.write(journal.canonical(artifact)+"\n")
            print(journal.canonical(dict(artifact_identity=artifact["artifact_identity"],
                                         parameter_identity=artifact["parameter_identity"])));return 0
        if not args.db or not args.scope:
            raise ValueError("a database and configured local scope are required")
        scope=dict(principal="local-provider",run=args.scope,cell="shared")
        if args.init:
            if args.recover or args.bridge or not args.artifact or not args.expected_artifact_identity:
                raise ValueError("artifact initialization requires a file and explicit published identity")
            with Path(args.artifact).open("rb") as stream:
                raw=stream.read(MAX_ARTIFACT_BYTES+1)
            if len(raw)>MAX_ARTIFACT_BYTES:
                raise ValueError("artifact file exceeds its bound")
            provider=ArtifactProvider(args.db)
            result=provider.initialize(scope,base.strict_json(raw),expected_artifact_identity=args.expected_artifact_identity,
                                       budget_q24=args.budget_q24)
        else:
            raw=sys.stdin.buffer.readline(journal.MAX_JSON_BYTES+1)
            if not raw or len(raw)>journal.MAX_JSON_BYTES:
                raise ValueError("one bounded JSON request is required")
            request=base.strict_json(raw)
            if args.recover:
                result=read_original(args.db,scope,request)
            else:
                provider=ArtifactProvider(args.db)
                if args.bridge:
                    result=wire_response(provider.mutate(_wire_request(request),scope),request,scope)
                elif request == {"op":"read"}:
                    result=provider.read(scope)
                elif request == {"op":"audit"}:
                    result=provider.store.audit(scope)
                else:
                    result=provider.mutate(request,scope)
        print(journal.canonical(result),flush=True);return 0
    except Exception as error:
        print(journal.canonical(dict(ok=False,error=type(error).__name__,message=str(error))),flush=True);return 2
    finally:
        if provider is not None:
            provider.close()


if __name__ == "__main__":
    raise SystemExit(main())
