"""Finite-suite event identity; declarations never establish calibrated risk."""

import json
import re

from ..model_protocol import canonical, digest
from .binding import IDENTITIES, statement_for as legacy_statement_for
from .contracts import SCHEMA as DOMAIN_SCHEMA, fields, sha256, validate_contract
from .receipts import verify_receipt


SCHEMA = "hepta.source-memory-finite-event.v3"
BINDING_SCHEMA = "hepta.source-memory-finite-binding.v3"
REPLACEMENT = {"iid_with_replacement": "with_replacement",
               "one_draw_repeated": "reuse_one_draw",
               "uniform_without_replacement": "without_replacement"}


def _identifier(value):
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", value) is None:
        raise ValueError("bounded public identity or revision required")


def _count(value):
    if type(value) is not int or not 1 <= value <= 1_000_000:
        raise ValueError("positive bounded integer count required")


def _implementation(value, extra=()):
    fields(value, ("id", "revision", "source_manifest_sha256", "runtime_semantics_sha256", *extra))
    for key in ("id", "revision"):
        _identifier(value[key])
    for key in ("source_manifest_sha256", "runtime_semantics_sha256"):
        sha256(value[key])


def unknown_finite_contract_v3():
    return dict(schema=SCHEMA, event="finite_test_failure",
                domain=dict(status="unknown"), test_protocol=dict(status="unknown"))


def validate_finite_contract_v3(value):
    fields(value, ("schema", "event", "domain", "test_protocol"))
    if type(value["schema"]) is not str or value["schema"] != SCHEMA or value["event"] != "finite_test_failure":
        raise ValueError("finite event v3 required; legacy domains and semantic proofs are insufficient")
    domain = validate_contract(dict(schema=DOMAIN_SCHEMA, event="finite_test_failure", domain=value["domain"]))["domain"]
    protocol = value["test_protocol"]
    if type(protocol) is not dict:
        raise ValueError("explicit test protocol required")
    if protocol.get("status") == "unknown":
        fields(protocol, ("status",))
        return json.loads(canonical(value))
    fields(protocol, ("status", "revision", "planned_check_count", "execution", "marginal",
                      "joint_sampling", "sampler", "stopping", "aggregation", "checker"))
    if protocol["status"] != "declared" or domain["status"] != "declared" or protocol["execution"] != "sequential":
        raise ValueError("declared public domain and sequential protocol required")
    _identifier(protocol["revision"])
    _count(protocol["planned_check_count"])
    marginal = protocol["marginal"]
    fields(marginal, ("id", "version", "descriptor_sha256", "kind", "population_size"))
    for key in ("id", "version"):
        _identifier(marginal[key])
    sha256(marginal["descriptor_sha256"])
    _count(marginal["population_size"])
    if marginal["kind"] != "uniform_finite_population" or any(marginal[key] != domain["distribution"][key] for key in ("id", "version")):
        raise ValueError("one exact declared marginal identity required")
    joint = protocol["joint_sampling"]
    fields(joint, ("law", "revision", "replacement", "suite_randomness"))
    if (type(joint["law"]) is not str or joint["law"] not in REPLACEMENT or joint["revision"] != "1"
            or joint["replacement"] != REPLACEMENT[joint["law"]] or joint["suite_randomness"] != "fresh_suite"):
        raise ValueError("registered complete joint sampling declaration required")
    if joint["law"] == "uniform_without_replacement" and protocol["planned_check_count"] > marginal["population_size"]:
        raise ValueError("without-replacement budget cannot exceed population")
    _implementation(protocol["sampler"])
    fields(protocol["stopping"], ("rule", "interruption"))
    if (protocol["stopping"]["rule"] not in ("fixed_count", "first_failure")
            or protocol["stopping"]["interruption"] != "preserve_partial"):
        raise ValueError("registered stopping and partial-result rule required")
    fields(protocol["aggregation"], ("target", "revision", "incomplete_suite"))
    if protocol["aggregation"] != dict(target="any_failure", revision="1", incomplete_suite="unknown_unless_observed_failure"):
        raise ValueError("registered any-failure event required")
    checker = protocol["checker"]
    _implementation(checker, ("public_specification_sha256", "value_comparison", "exception", "timeout", "transport"))
    sha256(checker["public_specification_sha256"])
    if (checker["value_comparison"] != "exact_builtin_type_and_value_v1" or checker["transport"] != "unknown"
            or checker["exception"] not in ("failure", "unknown") or checker["timeout"] not in ("failure", "unknown")):
        raise ValueError("explicit checker outcomes and type-sensitive comparison required")
    return json.loads(canonical(value))


def aggregate_observed_checks(contract, outcomes):
    """Interpret supplied labels only; this does not execute or attest a checker."""
    protocol = validate_finite_contract_v3(contract)["test_protocol"]
    if protocol["status"] != "declared" or type(outcomes) is not list or len(outcomes) > protocol["planned_check_count"]:
        raise ValueError("bounded outcomes under a declared protocol required")
    mapping = dict(value_match="pass", value_mismatch="failure", exception=protocol["checker"]["exception"],
                   timeout=protocol["checker"]["timeout"], transport_error="unknown")
    if any(type(label) is not str or label not in mapping for label in outcomes):
        raise ValueError("registered observed outcome labels required")
    states = [mapping[label] for label in outcomes]
    if (protocol["stopping"]["rule"] == "first_failure" and "failure" in states
            and states.index("failure") != len(states)-1):
        raise ValueError("observations after declared sequential first-failure stop")
    if "failure" in states:
        return "failure"
    return "pass" if len(states) == protocol["planned_check_count"] and all(x == "pass" for x in states) else "unknown"


def finite_binding_from_legacy(binding):
    """Retain exact old identity, never infer historical suites from current ones."""
    legacy_statement_for(binding)
    return dict(schema=BINDING_SCHEMA, legacy_binding_sha256=digest(binding),
                **{key: binding[key] for key in IDENTITIES},
                original_train_event=None, original_calibration_event=None, receipt=None)


def finite_statement_for(binding):
    fields(binding, ("schema", "legacy_binding_sha256", *IDENTITIES,
                     "original_train_event", "original_calibration_event", "receipt"))
    if binding["schema"] != BINDING_SCHEMA:
        raise ValueError("finite-event binding v3 required")
    for key in ("legacy_binding_sha256", *IDENTITIES):
        sha256(binding[key])
    events = {}
    for split in ("train", "calibration"):
        value = binding["original_"+split+"_event"]
        events[split+"_event_sha256"] = None if value is None else digest(validate_finite_contract_v3(value))
    return dict(schema="hepta.source-memory-finite-statement.v3", **events,
                **{key: binding[key] for key in ("legacy_binding_sha256", *IDENTITIES)})


def assess_finite_binding(binding, current_contract):
    target = validate_finite_contract_v3(current_contract)
    statement = finite_statement_for(binding)
    integrity = None if binding["receipt"] is None else verify_receipt(binding["receipt"], statement)
    originals = (binding["original_train_event"], binding["original_calibration_event"])
    if any(value is None for value in originals):
        status = "UNBOUND"
    elif any(value["domain"]["status"] == "unknown" for value in (*originals, target)):
        status = "UNKNOWN_DOMAIN"
    elif any(value["test_protocol"]["status"] == "unknown" for value in (*originals, target)):
        status = "UNKNOWN_TEST_PROTOCOL"
    elif any(value != target for value in originals):
        status = "EVENT_CONTRACT_MISMATCH"
    elif integrity is None:
        status = "UNBOUND"
    elif not integrity["integrity_verified"]:
        status = "INVALID_INTEGRITY"
    else:
        status = "CONSISTENT_UNANCHORED"
    return dict(schema="hepta.source-memory-finite-assessment.v3", status=status, integrity=integrity,
                binding_sha256=digest(binding), public_target_sha256=digest(target),
                qualified_risk_scope=False, qualified_risk=None, descriptors_attested=False,
                native_authority=False, adoption_status="NO_ADOPTION")
