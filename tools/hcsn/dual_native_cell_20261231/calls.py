"""Content-bound native call records; retained owner journals supply execution evidence."""
from .common import canonical, digest, identifier, identity, integer


KERNELS = {
    "memory": dict(function="clock_memory_ingest", slot="clock-memory/isolated-qualification01", kinds=["readbuf", "readbuf", "mutbuf"],
                   image="4859105242df067530b76122f91644ab6f4c01ed70fcee51dbfbfe202d69b1e3"),
    "stopping": dict(function="lattice_stopping_step", slot="hcsn-recovery-v2/lattice_stopping_step", kinds=["readbuf", "mutbuf"],
                     image="ecc8eca59575d0208d9c81347a4c24c545e74dc36b40c48f9e5806259da310c5"),
}


def complete_reference(value):
    if type(value) is not dict or set(value) != {"id", "sha256", "uri"}:
        raise ValueError("complete artifact reference required")
    identifier(value["id"])
    digest(value["sha256"])
    uri = value["uri"]
    if (type(uri) is not str or not 1 <= len(uri) <= 1024 or not uri.isascii()
            or any(ord(c) <= 32 or ord(c) == 127 for c in uri)):
        raise ValueError("complete nonempty artifact URI required")
    return value


def validate_call(record, *, role, runtime, key, arguments, expected_lease=None):
    if type(record) is not dict or set(record) != {
            "schema", "role", "runtime", "key", "lease", "receipt", "inputs_hex", "returned_hex"}:
        raise ValueError("complete numerical call record required")
    if (record["schema"] != "hepta.dual-cell-owned-call.v1" or record["role"] != role
            or record["runtime"] != runtime or record["key"] != key):
        raise ValueError("call identity differs")
    digest(runtime)
    spec = KERNELS[role]
    if record["inputs_hex"] != [value.hex() for value in arguments]:
        raise ValueError("call input bytes differ from Cell event")
    lease, receipt = record["lease"], record["receipt"]
    if (type(lease) is not dict or set(lease) != {"id", "slot", "generation", "artifact"}
            or type(lease["generation"]) is not str or lease["generation"] != "1"
            or type(lease["artifact"]) is not dict
            or set(lease["artifact"]) != {"id", "sha256", "uri"}
            or lease["artifact"]["sha256"] != spec["image"]):
        raise ValueError("complete acquired generation/image required")
    identifier(lease["id"])
    identifier(lease["slot"])
    complete_reference(lease["artifact"])
    if lease["slot"] != spec["slot"]:
        raise ValueError("acquired slot differs from the frozen numerical role")
    if expected_lease is not None and canonical(lease) != canonical(expected_lease):
        raise ValueError("call record differs from the actual acquired lease")
    if (type(receipt) is not dict or receipt.get("status") != "returned"
            or receipt.get("termination_confirmed") is not True
            or receipt.get("artifact") != lease["artifact"]
            or receipt.get("generation") != lease["generation"]
            or type(receipt.get("values")) is not list or len(receipt["values"]) != 1
            or type(receipt["values"][0]) is not int or receipt["values"][0] != 0):
        raise ValueError("successful matching native termination required")
    buffers, returned = receipt.get("buffers"), record["returned_hex"]
    if (type(buffers) is not list or type(returned) is not list
            or len(buffers) != len(spec["kinds"]) or len(returned) != len(buffers)):
        raise ValueError("all actual returned buffers required")
    payloads = []
    for i, (buffer, text, kind) in enumerate(zip(buffers, returned, spec["kinds"])):
        if type(text) is not str or len(text) != len(arguments[i])*2:
            raise ValueError("bounded exact returned buffer extent required")
        raw = bytes.fromhex(text)
        if raw.hex() != text or type(buffer) is not dict:
            raise ValueError("canonical returned bytes required")
        info = identity(raw)
        if (type(buffer.get("argument")) is not int or buffer["argument"] != i
                or buffer.get("kind") != kind or type(buffer.get("byte_length")) is not int
                or buffer["byte_length"] != info["bytes"] or buffer.get("sha256") != info["sha256"]
                or type(buffer.get("artifact")) is not dict
                or set(buffer["artifact"]) != {"id", "sha256", "uri"}
                or buffer["artifact"]["sha256"] != info["sha256"]):
            raise ValueError("returned byte identity or ABI role differs")
        complete_reference(buffer["artifact"])
        if kind == "readbuf" and raw != arguments[i]:
            raise ValueError("readonly native bytes changed")
        payloads.append(raw)
    return payloads[-1]
