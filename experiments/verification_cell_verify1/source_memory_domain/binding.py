"""Bind original dataset domains to an exact research estimator, fail closed."""

from ..model_protocol import digest
from .contracts import fields, sha256, validate_contract
from .receipts import verify_receipt


SCHEMA = "hepta.source-memory-domain-binding.recovery-v2"
IDENTITIES = ("checkpoint_sha256", "risk_estimator_sha256", "calibration_mapping_canonical_sha256",
              "training_dataset_sha256", "calibration_dataset_sha256")


def legacy_binding(checkpoint_sha256, risk_estimator_sha256, calibration_mapping, original_training_sha256):
    """Record absent old provenance explicitly; current values cannot recover it."""
    result = dict(schema=SCHEMA, checkpoint_sha256=checkpoint_sha256,
                  risk_estimator_sha256=risk_estimator_sha256,
                  calibration_mapping_canonical_sha256=digest(calibration_mapping),
                  training_dataset_sha256=original_training_sha256,
                  calibration_dataset_sha256=calibration_mapping["data_sha256"],
                  original_train_domain=None, original_calibration_domain=None, receipt=None)
    _validate(result)
    return result


def _validate(binding):
    fields(binding, ("schema", *IDENTITIES, "original_train_domain", "original_calibration_domain", "receipt"))
    if binding["schema"] != SCHEMA:
        raise ValueError("registered original domain binding required")
    for name in IDENTITIES:
        sha256(binding[name])
    for name in ("original_train_domain", "original_calibration_domain"):
        if binding[name] is not None:
            validate_contract(binding[name])


def statement_for(binding):
    _validate(binding)
    return dict(schema="hepta.source-memory-original-domain-statement.recovery-v2",
                **{key: binding[key] for key in IDENTITIES},
                train_domain_sha256=None if binding["original_train_domain"] is None else digest(binding["original_train_domain"]),
                calibration_domain_sha256=None if binding["original_calibration_domain"] is None else digest(binding["original_calibration_domain"]))


def assess_binding(binding, current_contract):
    """Integrity and matching declarations are insufficient to qualify risk."""
    target = validate_contract(current_contract)
    statement = statement_for(binding)
    integrity = None if binding["receipt"] is None else verify_receipt(binding["receipt"], statement)
    originals = (binding["original_train_domain"], binding["original_calibration_domain"])
    if any(value is None for value in originals):
        status = "UNBOUND"
    elif target["event"] != "finite_test_failure" or any(value["event"] != "finite_test_failure" for value in originals):
        status = "UNSUPPORTED_UNIVERSAL_CLAIM"
    elif any(value["domain"]["status"] == "unknown" for value in (*originals, target)):
        status = "UNKNOWN_DOMAIN"
    elif any(value != target for value in originals):
        status = "DOMAIN_MISMATCH"
    elif integrity is None:
        status = "UNBOUND"
    elif not integrity["integrity_verified"]:
        status = "INVALID_INTEGRITY"
    else:
        status = "CONSISTENT_UNANCHORED"
    return dict(schema="hepta.source-memory-domain-assessment.recovery-v2", status=status,
                binding_sha256=digest(binding), public_target_sha256=digest(target),
                integrity=integrity, qualified_risk_scope=False, qualified_risk=None,
                native_authority=False, adoption_status="NO_ADOPTION")
