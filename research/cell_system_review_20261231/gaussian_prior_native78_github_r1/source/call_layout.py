"""Finite exact backing allocations and foreign ranges; no native invocation."""
import ctypes
import native_common as C

CANARY = b"\xc7" * 32


def layout(standard, call):
    logical = [bytes.fromhex(standard[key]) for key in
               ("source_hex", "output_before_hex", "workspace_before_hex")]
    before = [CANARY + (raw or b"\x5d") + CANARY for raw in logical]
    ranges = [{"allocation": i, "offset": 32, "length": len(raw)}
              for i, raw in enumerate(logical)]
    expected = standard["expected_return"]
    kind = call["layout"]
    if kind in ("extent", "null", "overflow"):
        index = call["range"]
        C.need(index in (0, 1, 2), "one selected range")
        if kind == "extent":
            payload = bytes([0x5D]) * 21074
            before[index] = CANARY + payload + CANARY
            ranges[index] = {"allocation": index, "offset": 32, "length": 21074}
            expected = 1 << 32
        else:
            ranges[index] = {"literal": "0" if kind == "null" else str((1 << 64) - 8),
                             "length": 1 if kind == "null" else 16}
            expected = (2 if kind == "null" else 3) << 32
    elif kind == "alias":
        left, right = call["pair"]
        C.need([left, right] in ([0, 1], [0, 2], [1, 2]), "three original alias pairs")
        lengths = [len(logical[0]), len(logical[1]), 1]
        shared = bytearray([0xA5] * max(lengths[left], lengths[right]))
        if left == 0:
            shared[:len(logical[0])] = logical[0]
        before[left] = CANARY + bytes(shared) + CANARY
        ranges[left] = {"allocation": left, "offset": 32, "length": lengths[left]}
        ranges[right] = {"allocation": left, "offset": 32, "length": lengths[right]}
        expected = 4 << 32
    elif kind == "adjacent":
        C.need(call["order"] in ("source_output", "output_source"), "both adjacency directions")
        first, second = (0, 1) if call["order"] == "source_output" else (1, 0)
        shared = logical[first] + logical[second]
        before = [CANARY + shared + CANARY, CANARY + b"\x5d" + CANARY]
        ranges[first] = {"allocation": 0, "offset": 32, "length": len(logical[first])}
        ranges[second] = {"allocation": 0, "offset": 32 + len(logical[first]),
                          "length": len(logical[second])}
        ranges[2] = {"allocation": 1, "offset": 32, "length": 0}
        C.need(expected == 17648, "adjacency uses a positive standard")
    else:
        C.need(kind == "disjoint", "only frozen layouts")
    wanted = list(before)
    if expected == 17648:
        result = bytes.fromhex(standard["output_after_hex"])
        r = ranges[1]
        modified = bytearray(wanted[r["allocation"]])
        modified[r["offset"]:r["offset"] + r["length"]] = result
        wanted[r["allocation"]] = bytes(modified)
    C.need(sum(map(len, before)) <= 65536, "full live backing cap")
    for row in ranges:
        if "allocation" in row:
            C.need(0 <= row["allocation"] < len(before) and 0 <= row["offset"] and
                   row["offset"] + row["length"] <= len(before[row["allocation"]]),
                   "all nonliteral foreign extents within live backing")
        else:
            C.need(kind in ("null", "overflow"), "only explicit wrapper-negative literals")
    return before, wanted, ranges, expected


def allocate(before, ranges):
    owned = [ctypes.create_string_buffer(raw, len(raw)) for raw in before]
    arguments = []
    for row in ranges:
        pointer = (ctypes.addressof(owned[row["allocation"]]) + row["offset"]
                   if "allocation" in row else int(row["literal"]))
        arguments.extend((pointer, row["length"]))
    return owned, arguments


def snapshot(owned, before):
    return [ctypes.string_at(ctypes.addressof(obj), len(raw))
            for obj, raw in zip(owned, before, strict=True)]
