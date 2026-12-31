"""Encode ABI requests and project actual original Rust results onto replies."""
from fleet_lease_codec import U64, words

ERROR_CODES = {
    "InvalidDigest": 33, "InvalidTime": 34, "InvalidGeneration": 35,
    "HostCapacity": 36, "CapacityExceeded": 37, "GrantCapacityExceeded": 38,
    "HostNotFound": 39, "AllocationNotFound": 40, "Conflict": 41,
    "StaleHost": 42, "StaleLease": 43, "Revoked": 44, "ArithmeticOverflow": 45,
}
IDENTITY_FIELDS = {"allocation": 1, "request": 2, "principal": 3,
                   "host": 4, "failure domain": 5}


def text_slot(value):
    raw = value.encode("utf-8")
    return words(len(raw)) + raw[:128] + bytes(max(0, 128 - len(raw)))


def host_record(value):
    if value is None:
        return bytes(320)
    return (words(value["generation"], value["observed_at_ms"], value["valid_until_ms"],
                  *value["capacity"])
            + text_slot(value["host_id"]) + text_slot(value["failure_domain_id"]))


def grant_record(value):
    if value is None:
        return bytes(880)
    return (words(value["host_generation"], value["authority_epoch"],
                  value["lease_generation"], value["expires_at_ms"], *value["resources"],
                  int(value["revoked"]))
            + b"".join(text_slot(value[key]) for key in (
                "allocation_id", "request_id", "principal_id", "host_id",
                "failure_domain_id", "semantic_digest")))


def frame(command, before, case):
    operation = command[0]
    hosts, grants = before["hosts"], before["grants"]
    if operation in (1, 2):
        raw = words(1, operation, *command[1], *command[2])
    elif operation == 3:
        proposed = command[1]
        current = hosts.get(proposed["host_id"])
        raw = (words(1, 3, len(hosts), int(current is not None))
               + host_record(proposed) + host_record(current))
    elif operation == 4:
        _, now, proposed = command
        host = hosts.get(proposed["host_id"])
        current = grants.get(proposed["allocation_id"])
        raw = (words(1, 4, now, len(grants), int(host is not None), int(current is not None))
               + grant_record(proposed) + host_record(host) + grant_record(current))
    elif operation == 5:
        _, now, allocation, generation, epoch, digest, expires = command
        current = grants.get(allocation)
        host = hosts.get(current["host_id"]) if current is not None else None
        raw = (words(1, 5, now, generation, epoch, int(expires is not None),
                     0 if expires is None else expires, int(current is not None), int(host is not None))
               + text_slot(allocation) + text_slot(digest)
               + grant_record(current) + host_record(host))
    else:
        assert operation == 6
        _, host_id, now = command
        incoming = case.get("fold_incoming", (0, 0, 0))
        keys = sorted(grants)
        if "fold_incoming" in case:
            # The original full object has this eligible first BTreeMap row;
            # the raw fragment supplies that same already-accumulated value.
            assert keys[0] == "" and grants[""]["resources"] == incoming
            assert not grants[""]["revoked"] and grants[""]["expires_at_ms"] > now
            assert grants[""]["host_id"] == host_id
            keys = keys[1:]
        assert len(keys) <= 256
        raw = words(1, 6, len(keys), now, *incoming) + text_slot(host_id)
        for key in keys:
            value = grants[key]
            raw += (text_slot(value["host_id"])
                    + words(value["expires_at_ms"], *value["resources"], int(value["revoked"])))
    sizes = {1: 64, 2: 64, 3: 672, 4: 2128, 5: 1544}
    assert len(raw) == sizes.get(operation, 192 + 176 * len(keys) if operation == 6 else 0)
    return raw


def expected_reply(raw, command, record):
    """No Fleet decision model: use the result of the complete original owner."""
    operation, result = command[0], record["result"]
    values = [0, 0, 0]
    if result["kind"] == "error":
        error = result["error"]
        if error.startswith('InvalidIdentity("') and error.endswith('")'):
            status = 32
            values[0] = IDENTITY_FIELDS[error[len('InvalidIdentity("'):-2]]
        else:
            status = ERROR_CODES[error]
        # Capacity/readmission failures are exercised by the complete native
        # owner comparison. They are not misrepresented as preflight replies.
        if operation == 4:
            assert status not in (37, 45)
        if operation == 5:
            assert status != 37
    elif operation in (1, 6):
        assert result["kind"] == "resources"
        status, values = 0, list(result["resources"])
    elif operation == 2:
        assert result["kind"] == "fits"
        status, values[0] = 0, int(result["fits"])
    elif operation == 3:
        assert result["kind"] == "unit"
        proposed = command[1]
        status = int(record["before"]["hosts"].get(proposed["host_id"]) == proposed)
    elif operation == 4:
        assert result["kind"] == "receipt" and result["outcome"] in (0, 3)
        status = int(result["outcome"] == 3)
    else:
        assert operation == 5 and result["kind"] == "receipt"
        if result["outcome"] == 3:
            status = 1
        elif result["outcome"] == 2:
            status, values[0] = 2, result["lease_generation"]
        else:
            assert result["outcome"] == 1
            current = record["before"]["grants"][command[2]]
            status = 3
            values = [result["lease_generation"], result["expires_at_ms"],
                      int(current["expires_at_ms"] <= command[1])]
    return words(1, operation, status, *values, 0, 0) + raw


def replace_word(raw, offset, value):
    assert 0 <= offset <= len(raw) - 8
    return raw[:offset] + words(value) + raw[offset + 8:]


def malformed(raw, operation):
    """Structural corruptions only; domain errors retain a canonical frame."""
    for size in sorted({*range(16), 16, 31, 47, 63, 64, len(raw) - 1, len(raw) + 1, len(raw) + 8}):
        if size != len(raw):
            yield f"size-{size}", raw[:size] + bytes(max(0, size - len(raw)))
    for version in (0, 2, U64):
        yield f"schema-{version}", replace_word(raw, 0, version)
    for unknown in (0, 7, U64):
        yield f"operation-{unknown}", replace_word(raw, 8, unknown)
    optional = {3: [(24, 352, 320)], 4: [(32, 928, 320), (40, 1248, 880)],
                5: [(56, 344, 880), (64, 1224, 320)]}.get(operation, [])
    for flag, start, size in optional:
        yield f"presence-{flag}", replace_word(raw, flag, 2)
        absent = bytearray(replace_word(raw, flag, 0))
        absent[start:start + size] = bytes(size)
        absent[start + size - 1] = 1
        yield f"absent-nonzero-{flag}", bytes(absent)
    if operation == 4:
        yield "new-grant-revoked", replace_word(raw, 104, 2)
    if operation == 5:
        yield "disposition", replace_word(raw, 40, 2)
        yield "revoke-expiry", replace_word(replace_word(raw, 40, 0), 48, 1)
    text_offsets = {3: [80, 216], 4: [112 + 136 * i for i in range(6)],
                    5: [72, 208], 6: [56]}.get(operation, [])
    for offset in text_offsets:
        changed = bytearray(replace_word(raw, offset, 0))
        changed[offset + 8] = 1
        yield f"text-padding-{offset}", bytes(changed)
    if operation == 6:
        for count in (257, U64):
            yield f"fold-count-{count}", replace_word(raw, 16, count)
        if len(raw) > 192:
            yield "row-revoked", replace_word(raw, 192 + 168, 2)
            changed = bytearray(replace_word(raw, 192, 0))
            changed[200] = 1
            yield "row-padding", bytes(changed)
