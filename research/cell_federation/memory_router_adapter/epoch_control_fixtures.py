"""Frozen synthetic bytes for the nine query controls; prediction stays in Rust."""
from dataclasses import replace
from fractions import Fraction as F

from risk_budget_ledger import RiskPlan

from .epoch_input import InputGrant
from .model_fixtures import endpoint as original_byte_constructor
from .records import Endpoint, decoded, digest, encoded

PROTOCOL_SHA256 = "cb5ebd5d091668b51b52dd3236f33d84cdeb4448b929f5c96caf42c7844f7a18"
MODEL_ID = "memory.router.cold-query.v1"
MODEL_SOURCE = digest(b"fixture.memory-router.cold-query.fixed-artifact.v1")


def endpoint(query, *, changed_model=False):
    base = original_byte_constructor("M01", first=(4096, 0),
        hidden_row=(4096, -4096, 2048, -2048),
        biases=(1,)*4 if changed_model else (0,)*4, query=(query,))
    manifest = dict(decoded(base.manifest), model_id=MODEL_ID, source_set_sha256=MODEL_SOURCE)
    manifest_raw = encoded(manifest)
    selected = dict(decoded(base.selected_json), config_id=MODEL_ID+".config",
                    model_id=MODEL_ID, model_manifest_digest=digest(manifest_raw))
    return Endpoint(base.artifact, manifest_raw, encoded(selected), base.query)


def input_name(query):
    return "input_"+str(query).replace("-", "n")


def configured_grants(plan):
    queries = sorted(set(plan["queries_q12"]) | {0, 512})
    result = []
    for query in queries:
        source = "old" if plan["id"] == "Q02" and query == -4096 else "current"
        source_id = digest(("controlled-query-input:"+plan["id"]+":"+source).encode())
        result.append(InputGrant(input_name(query), source_id, endpoint(query)))
    if plan["id"] in ("Q01", "Q03"):
        result.append(InputGrant("changed_model",
            digest(("controlled-query-input:"+plan["id"]+":current").encode()),
            endpoint(0, changed_model=True)))
    return tuple(result)


def risk_plan(case):
    return RiskPlan("query-owner-control-"+case, PROTOCOL_SHA256, F(1, 100), 8)


def reserved_contract(case, kind):
    return digest(encoded(dict(schema="hepta.query-owner.unexecuted-risk-fixture.v1",
        case=case, kind=kind, evaluator_releases=0, observations=0, rewards=False)))


def copied_permit(permit):
    return replace(permit)
