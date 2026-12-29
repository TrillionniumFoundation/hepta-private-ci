"""SOURCE_ONLY report admission for four explicitly frozen producers.

This selects the declared report schema/field; it does not recompute numerical
qualification, authenticate a caller, or change any historical receipt.
"""

CONTRACTS = {
    "range": (
        "267f40ec861390b44f2019262a3b6952eba4deafcd6a321beaa0771fb0f133e3",
        "hepta.moment-ndu-range-v2-qualification.v1", "passed",
    ),
    "enclosure": (
        "80455cde99fac16588f11e0f495ef43eb12f245026832124e9d7c8289c43fa4e",
        "hepta.moment-ndu-enclosure-qualification.v1", "all_passed",
    ),
    "stationary_enclosure": (
        "d046b8524aa5cd08838aff88e0b51b6b3c8fa0bed2d18a30e4041e0efc03a3da",
        None, "passed",  # Explicit legacy schema-less producer, exact source pin.
    ),
    "policy_interval": (
        "5f440e3df801a92b5eebd29b0c99529e624e9423074a59ad0d3c2ff834593f80",
        "hepta.stationary-policy-interval.qualification.v1", "passed",
    ),
}


def frozen_report_contract(stage, observed_producer_sha256, declared_key=None):
    if stage not in CONTRACTS:
        raise ValueError("unknown scientific stage")
    producer, schema, key = CONTRACTS[stage]
    if observed_producer_sha256 != producer:
        raise ValueError("unregistered scientific producer")
    if declared_key is not None and declared_key != key:
        raise ValueError("success field conflicts with frozen contract")
    return schema, key


def require_scientific_success(stage, document, observed_producer_sha256,
                               declared_key=None):
    schema, key = frozen_report_contract(stage, observed_producer_sha256, declared_key)
    if type(document) is not dict:
        raise ValueError("scientific report must be an object")
    if schema is None:
        if "schema" in document:
            raise ValueError("legacy producer has no schema field")
    elif document.get("schema") != schema:
        raise ValueError("unknown or mismatched scientific report schema")
    if document.get(key) is not True:
        raise ValueError("scientific success field is not literal true")
    return key
