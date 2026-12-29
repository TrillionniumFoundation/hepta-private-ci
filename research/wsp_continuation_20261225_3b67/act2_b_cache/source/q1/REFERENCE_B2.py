"""Independent B-only wrapper oracle using the frozen exact rational RN oracle.

This file defines functions only. Actual case construction is counted in the
native qualification process, after trusted completion of the capture process.
"""
import hashlib


def expected(case, rn, accounting):
    def scalar(operation, left, right):
        accounting["reference_scalar_intents"] += 1
        accounting[operation + "_intents"] += 1
        answer = getattr(rn, operation + "_words")(left, right)
        accounting["reference_scalar_returns"] += 1
        accounting[operation + "_returns"] += 1
        return answer
    raw = bytes.fromhex(case["arguments"][0]["bytes_hex"])
    initial = bytes.fromhex(case["arguments"][1]["bytes_hex"])
    trace = []
    output = initial
    status = 3
    if len(raw) == 20 and len(initial) == 8:
        words = [int.from_bytes(raw[offset:offset + 4], "little") for offset in (0, 4, 8, 12, 16)]
        bases, t, bs = words[:2], words[2], words[3:]
        totals = []
        status = 0
        for index in (0, 1):
            product = scalar("mul", bs[index], t)
            trace.append({"operation": "mul", "channel": index, "left": bs[index], "right": t,
                          "packed_result": product})
            if product >> 32:
                status = product >> 32
                break
            total = scalar("add", bases[index], product)
            trace.append({"operation": "add", "channel": index, "left": bases[index], "right": product,
                          "packed_result": total})
            if total >> 32:
                status = total >> 32
                break
            totals.append(total)
        if status == 0:
            output = b"".join(word.to_bytes(4, "little") for word in totals)
    def buffer(index, kind, value):
        return {"argument": index, "kind": kind, "byte_length": len(value),
                "sha256": hashlib.sha256(value).hexdigest()}
    observation = {"status": "returned", "values": [status],
                   "buffers": [buffer(0, "readbuf", raw), buffer(1, "mutbuf", output)]}
    return {"status": status, "output_hex": output.hex(), "scalar_trace": trace,
            "expected_observation": observation}
