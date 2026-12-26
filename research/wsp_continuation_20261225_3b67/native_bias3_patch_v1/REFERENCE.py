"""Independent patch reference using the qualified exact Fraction distance oracle."""
import hashlib
import DISTANCE_REFERENCE as distance

FUNCTION = "apply_bias3_with_exact_radius"
STATE = {"expected_attempts": 0, "expected_returns": 0, "distance_oracle_attempts": 0,
         "distance_oracle_returns": 0}


def arguments(case):
    if type(case) is not dict or case.get("function") != FUNCTION:
        raise ValueError("registered patch entry")
    entries = case.get("arguments")
    if type(entries) is not list or len(entries) != 5:
        raise ValueError("five distinct buffer arguments")
    raw = []
    for entry in entries:
        if type(entry) is not dict or set(entry) != {"bytes_hex"} or type(entry["bytes_hex"]) is not str:
            raise ValueError("canonical byte descriptor")
        value = bytes.fromhex(entry["bytes_hex"])
        if value.hex() != entry["bytes_hex"]:
            raise ValueError("canonical lowercase byte spelling")
        raw.append(value)
    return tuple(raw)


def expected(case):
    STATE["expected_attempts"] += 1
    packet, expected_parent, model, work, output = arguments(case)
    status = 0
    if tuple(map(len, (packet, expected_parent, model, work, output))) != (56, 32, 32, 3168, 8):
        status = 3
    else:
        for i in range(4):
            old = expected_parent[8*i:8*i+8]
            if old != model[8*i:8*i+8]:
                status = 5
                break
            if distance.finite_value(int.from_bytes(old, "little")) is None:
                status = 1
                break
        if not status:
            for i in range(3):
                if packet[16*i:16*i+8] != expected_parent[8*i:8*i+8]:
                    status = 5
                    break
        if not status:
            request = {"function": distance.FUNCTION,
                       "arguments": [{"bytes_hex": b.hex()} for b in (packet, work, output)]}
            STATE["distance_oracle_attempts"] += 1
            value = distance.expected(request)
            STATE["distance_oracle_returns"] += 1
            status = value["status"]
            work, output = bytes.fromhex(value["workspace_hex"]), bytes.fromhex(value["output_hex"])
            if not status:
                if int.from_bytes(output, "little") != 1:
                    status = 6
                else:
                    model = b"".join(packet[16*i+8:16*i+16] for i in range(3)) + model[24:32]
    STATE["expected_returns"] += 1
    return {"status": status, "model_hex": model.hex(), "workspace_hex": work.hex(),
            "output_hex": output.hex()}


def observation(case, result):
    packet, parent, model0, work0, output0 = arguments(case)
    if type(result) is not dict or set(result) != {"status", "model_hex", "workspace_hex", "output_hex"}:
        raise ValueError("complete reference output")
    if type(result["status"]) is not int or result["status"] not in (0, 1, 3, 4, 5, 6):
        raise ValueError("unexpected reference status")
    model, work, output = (bytes.fromhex(result[k]) for k in ("model_hex", "workspace_hex", "output_hex"))
    if tuple(map(len, (model, work, output))) != tuple(map(len, (model0, work0, output0))):
        raise ValueError("mutated extent")
    if result["status"] != 0 and model != model0:
        raise ValueError("rejection changed model bytes")
    if len(model) == 32 and model[24:] != model0[24:]:
        raise ValueError("protected belief word changed")
    def record(index, kind, blob):
        return {"argument": index, "kind": kind, "byte_length": len(blob),
                "sha256": hashlib.sha256(blob).hexdigest()}
    return {"status": "returned", "values": [result["status"]],
            "buffers": [record(i, kind, b) for i, (kind, b) in enumerate(
                (("readbuf", packet), ("readbuf", parent), ("mutbuf", model),
                 ("mutbuf", work), ("mutbuf", output)))]}
