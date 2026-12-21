"""Bounded frozen contracts; IDs and digests check consistency, not authenticity."""
from fractions import Fraction
import json
from bindings import Budget, ComponentIdentity, Partition, _bounded_json, _hex, _token, digest, exact

CAMPAIGN_SCHEMA = "hepta.adaptive-promotion.campaign.v1"
PROTOCOL_SCHEMA = "hepta.adaptive-promotion.protocol.v1"
BATCH_SCHEMA = "hepta.adaptive-promotion.batch.v1"


def integer(value, name, lo=0, hi=(1 << 63) - 1):
    return exact.integer(value, name, lo, hi)


def fields(value, keys, name):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError(name + " requires its exact declared fields")


def canonical(value, limit=1048576):
    return _bounded_json(value, limit)


def ratio(value, name, proper=False):
    if type(value) is not list or len(value) != 2:
        raise ValueError(name + " requires [numerator,denominator]")
    n, d = value
    integer(n, name, 1, 1000000)
    integer(d, name, 1, 1000000)
    f = Fraction(n, d)
    if [f.numerator, f.denominator] != value or f > 1 or (proper and f == 1):
        raise ValueError(name + " must be canonical and positive")
    return f


def wire(value):
    if type(value) is Fraction:
        return [str(value.numerator), str(value.denominator)]
    if type(value) is dict:
        return {k: wire(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [wire(v) for v in value]
    return value


def campaign(value):
    fields(value, ("schema", "ledger_id", "delta", "max_attempts",
                   "max_n", "max_arm_work", "max_elapsed_ms"), "campaign")
    if value["schema"] != CAMPAIGN_SCHEMA:
        raise ValueError("campaign schema")
    _token(value["ledger_id"])
    ratio(value["delta"], "global delta", proper=True)
    integer(value["max_attempts"], "retained attempts", 1, 128)
    integer(value["max_n"], "fixed batch limit", 1, 512)
    integer(value["max_arm_work"], "arm work bound", 1, 100000)
    integer(value["max_elapsed_ms"], "post-return deadline", 1, 60000)
    return json.loads(canonical(value))


def protocol(value, config):
    fields(value, ("schema", "candidate_digest", "baseline_digest", "scorer_digest",
                   "distribution_digest", "quantization_digest", "sampler_id",
                   "expected_n", "metrics", "preparation_cost"), "protocol")
    if value["schema"] != PROTOCOL_SCHEMA:
        raise ValueError("protocol schema")
    for key in ("candidate_digest", "baseline_digest", "scorer_digest",
                "distribution_digest", "quantization_digest"):
        _hex(value[key])
    _token(value["sampler_id"])
    integer(value["expected_n"], "predeclared n", 1, config["max_n"])
    metrics = value["metrics"]
    if type(metrics) is not list or not 1 <= len(metrics) <= 8:
        raise ValueError("one to eight fixed metrics required")
    weights, ids = [], []
    for m in metrics:
        fields(m, ("id", "min_q", "max_q", "bound_q", "threshold_q", "weight"), "metric")
        _token(m["id"])
        ids.append(m["id"])
        lo = integer(m["min_q"], "arm lower bound", -1000000000, 1000000000)
        hi = integer(m["max_q"], "arm upper bound", -1000000000, 1000000000)
        bound = integer(m["bound_q"], "paired bound", 1, 2000000000)
        if hi - lo != bound:
            raise ValueError("paired bound must equal frozen arm range")
        integer(m["threshold_q"], "threshold", -bound, bound)
        weights.append(ratio(m["weight"], "metric weight"))
    if len(set(ids)) != len(ids) or sum(weights) > 1:
        raise ValueError("unique metrics and total weight at most one required")
    cost = value["preparation_cost"]
    fields(cost, ("work_units", "wall_ns", "cpu_ns"), "preparation cost")
    for name, number in cost.items():
        if number is not None:
            integer(number, name)
    return json.loads(canonical(value))


def partition(config, j):
    return Partition("research", config["ledger_id"], "promotion-attempt", f"attempt:{j}")


def identity(config_digest, protocol_digest):
    return ComponentIdentity("adaptive-promotion-ledger-v1", protocol_digest,
                             effectful=True, configuration_digest=config_digest)


def owner_budget(config, spec):
    return Budget(max_work_units=2 * spec["expected_n"] * config["max_arm_work"] + 1,
                  max_input_bytes=65536, max_output_bytes=262144,
                  max_state_bytes=65536, max_elapsed_ms=config["max_elapsed_ms"])


def batch_claims(batch, reservation, spec):
    """Burn recognizable global receipt/unit IDs even when bounded input is refused."""
    if type(batch) is not dict:
        raise ValueError("batch must be an object")
    errors, claims = [], []
    expected = {"schema", "reservation", "sampler_id", "distribution_digest",
                "batch_receipt_id", "rows"}
    if set(batch) != expected:
        errors.append("batch_fields")
    if batch.get("schema") != BATCH_SCHEMA:
        errors.append("batch_schema")
    if batch.get("reservation") != reservation:
        errors.append("reservation_mismatch")
    source = spec["sampler_id"]
    if (batch.get("sampler_id") != source
            or batch.get("distribution_digest") != spec["distribution_digest"]):
        errors.append("sampling_protocol_mismatch")

    def claim(kind, value):
        try:
            _token(value)
        except (ValueError, TypeError):
            errors.append("invalid_" + kind + "_id")
        else:
            claims.append((kind, source, value))

    claim("batch", batch.get("batch_receipt_id"))
    rows = batch.get("rows")
    if type(rows) is not list:
        errors.append("invalid_rows")
        return sorted(set(errors)), claims
    if len(rows) != spec["expected_n"]:
        errors.append("incomplete_fixed_batch")
    if len(rows) > 512:
        errors.append("batch_capacity")
    for row in rows[:512]:
        if type(row) is not dict:
            errors.append("invalid_sample")
            continue
        if set(row) != {"receipt_id", "unit_id", "reservation_digest", "payload"}:
            errors.append("sample_fields")
        claim("receipt", row.get("receipt_id"))
        claim("unit", row.get("unit_id"))
        if row.get("reservation_digest") != reservation["receipt_digest"]:
            errors.append("sample_reservation_mismatch")
        try:
            canonical(row["payload"], 1024)
        except (ValueError, TypeError, KeyError):
            errors.append("invalid_sample_payload")
    return sorted(set(errors)), claims


def checked_return(raw, spec, config):
    fields(raw, ("metrics_q", "work_units"), "scorer return")
    values = raw["metrics_q"]
    if type(values) is not list or len(values) != len(spec["metrics"]):
        raise ValueError("all predeclared arm metrics required")
    for value, m in zip(values, spec["metrics"]):
        integer(value, "integer arm score", m["min_q"], m["max_q"])
    integer(raw["work_units"], "reported arm work", 0, config["max_arm_work"])
    return json.loads(canonical(raw))
