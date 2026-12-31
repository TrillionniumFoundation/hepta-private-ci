"""Lossless test transport; this module contains no Fleet decision oracle."""
import struct

U64 = (1 << 64) - 1
HOST_TEXT = ("host_id", "failure_domain_id")
GRANT_TEXT = ("allocation_id", "request_id", "principal_id", "host_id", "failure_domain_id")


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def text(value):
    raw = value.encode("utf-8")
    return words(len(raw)) + raw


def host(value):
    return (b"".join(text(value[key]) for key in HOST_TEXT)
            + words(value["generation"], value["observed_at_ms"], value["valid_until_ms"],
                    *value["capacity"]))


def grant(value):
    return (b"".join(text(value[key]) for key in GRANT_TEXT)
            + words(value["host_generation"], value["authority_epoch"],
                    value["lease_generation"], value["expires_at_ms"], *value["resources"])
            + text(value["semantic_digest"]) + words(int(value["revoked"])))


def state(value):
    output = bytearray()
    for key, encode in (("hosts", host), ("grants", grant)):
        rows = value[key]
        output += words(len(rows))
        for name in sorted(rows):
            output += text(name) + encode(rows[name])
    return bytes(output)


def operation(value):
    op = value[0]
    if op in (1, 2):
        payload = words(*value[1], *value[2])
    elif op == 3:
        payload = host(value[1])
    elif op == 4:
        payload = words(value[1]) + grant(value[2])
    elif op == 5:
        _, now, allocation, generation, epoch, digest, expires = value
        payload = (words(now) + text(allocation) + words(generation, epoch) + text(digest)
                   + (words(0) if expires is None else words(1, expires)))
    elif op == 6:
        payload = text(value[1]) + words(value[2])
    else:
        raise ValueError(f"unknown fixture operation: {op}")
    return words(op) + payload


def scenario(case_id, value):
    raw = (words(1, case_id) + state(value) + words(len(value["commands"]))
           + b"".join(operation(command) for command in value["commands"]))
    return words(len(raw)) + raw


class Reader:
    def __init__(self, raw):
        self.raw, self.position = raw, 0

    def take(self, size):
        end = self.position + size
        assert 0 <= size and end <= len(self.raw), "truncated original output"
        value = self.raw[self.position:end]
        self.position = end
        return value

    def word(self):
        return struct.unpack("<Q", self.take(8))[0]

    def text(self):
        return self.take(self.word()).decode("utf-8")

    def resources(self):
        return tuple(self.word() for _ in range(3))

    def host(self):
        value = {key: self.text() for key in HOST_TEXT}
        value.update(generation=self.word(), observed_at_ms=self.word(), valid_until_ms=self.word(),
                     capacity=self.resources())
        return value

    def grant(self):
        value = {key: self.text() for key in GRANT_TEXT}
        value.update(host_generation=self.word(), authority_epoch=self.word(),
                     lease_generation=self.word(), expires_at_ms=self.word(),
                     resources=self.resources(), semantic_digest=self.text())
        revoked = self.word()
        assert revoked in (0, 1)
        value["revoked"] = bool(revoked)
        return value

    def state(self):
        result = {}
        for label, decode in (("hosts", self.host), ("grants", self.grant)):
            rows = {}
            for _ in range(self.word()):
                key = self.text()
                assert key not in rows
                rows[key] = decode()
            assert list(rows) == sorted(rows), "original BTreeMap order changed"
            result[label] = rows
        return result

    def result(self):
        tag = self.word()
        if tag == 0:
            return {"kind": "error", "error": self.text()}
        if tag == 1:
            return {"kind": "unit"}
        if tag == 2:
            return {"kind": "resources", "resources": self.resources()}
        if tag == 3:
            value = self.word()
            assert value in (0, 1)
            return {"kind": "fits", "fits": bool(value)}
        assert tag == 4, "unknown original result tag"
        result = {"kind": "receipt", "allocation_id": self.text(),
                  "lease_generation": self.word(), "expires_at_ms": self.word(),
                  "revoked": self.word(), "outcome": self.word(),
                  "semantic_digest": self.text()}
        assert result["revoked"] in (0, 1) and result["outcome"] in range(4)
        return result


def results(path):
    with path.open("rb") as stream:
        while length := stream.read(8):
            assert len(length) == 8
            size = struct.unpack("<Q", length)[0]
            raw = stream.read(size)
            assert len(raw) == size
            reader = Reader(raw)
            assert reader.word() == 1
            row = {"case": reader.word(), "step": reader.word(), "operation": reader.word(),
                   "result": reader.result()}
            for name in ("before", "after"):
                state_raw = reader.take(reader.word())
                state_reader = Reader(state_raw)
                row[name] = state_reader.state()
                assert state_reader.position == len(state_raw)
                row[name + "_raw"] = state_raw
            assert reader.position == len(raw), "original output tail"
            yield row
