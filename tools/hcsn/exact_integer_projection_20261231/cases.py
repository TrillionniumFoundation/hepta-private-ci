"""Fixed arithmetic boundary cases and retained native-state provenance."""
import hashlib
import json
import struct
import zipfile

from . import raw

CAPTURE_SHA256 = "e080ff388a4395b11cb83342e6213d35dd01b512ce2450fddc904d695bedcaa8"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def patch(data, offset, value):
    result = bytearray(data)
    struct.pack_into("<I", result, offset, value)
    return bytes(result)


def case(name, payload, output, status=0, origin="authored arithmetic boundary"):
    expected_status, expected = raw.reference(payload, output)
    assert status == expected_status
    return dict(name=name, input_hex=payload.hex(), before_hex=output.hex(),
                expected_status=status, expected_sha256=sha(expected), origin=origin)


def boundaries():
    result = []
    def positive(name, masses, limbs=2, cursor=0):
        result.append(case(name, raw.pack_input(masses, limbs, cursor), raw.pack_output(len(masses)//2, limbs, cursor)))
    positive("exact-half", [1, 1])
    positive("non-dyadic-third", [1, 2], cursor=9)
    positive("last-positive-grid-bin", [raw.Q30-1, 1])
    positive("tiny-component-projects-zero", [raw.Q30, 1])
    positive("full-top-limb-and-maximum-clock", [1, (1 << 64)-1], cursor=0xffffffff)
    positive("total-carry-beyond-input-limbs", [(1 << 64)-1]*2)
    positive("multi-limb-borrow", [(1 << 128)-1, (1 << 96)+1, 1, (1 << 64)-1], 4, 77)
    positive("unequal-128-components", [(1 << 96)-j for j in range(1, 129)], 3, 0xfffffffe)
    positive("maximum-extent-and-total-top-127", [(1 << (32*1023))-1]*128, 1023, 0xffffffff)
    positive("maximum-extent-tiny-127-components", [(1 << (32*1023))-1]+[1]*127, 1023, 1)
    payload, before = raw.pack_input([17, 5, 3, 1], 4, 7), raw.pack_output(2, 4, 7)
    for name, p, b, status in (
        ("short-input-header", payload[:15], before, 10),
        ("short-output-header", payload, before[:15], 10),
        ("input-magic", b"XXXX"+payload[4:], before, 10),
        ("output-magic", payload, b"XXXX"+before[4:], 10),
        ("zero-k", patch(payload, 4, 0), patch(before, 4, 0), 10),
        ("excess-k", patch(payload, 4, 65), patch(before, 4, 65), 10),
        ("one-limb", patch(payload, 8, 1), patch(before, 8, 1), 10),
        ("excess-limbs", patch(payload, 8, 1024), patch(before, 8, 1024), 10),
        ("k-mismatch", patch(payload, 4, 3), before, 10),
        ("limb-mismatch", payload, patch(before, 8, 5), 10),
        ("cursor-mismatch", payload, patch(before, 12, 8), 10),
        ("input-short", payload[:-1], before, 10),
        ("input-extra", payload+b"x", before, 10),
        ("output-short", payload, before[:-1], 10),
        ("output-extra", payload, before+b"x", 10),
        ("early-zero", raw.pack_input([0, 5, 3, 1], 4, 7), before, 12),
        ("late-zero", raw.pack_input([17, 5, 3, 0], 4, 7), before, 12),
        ("extent-before-zero", raw.pack_input([0, 5, 3, 1], 4, 7)+b"x", before, 10),
    ):
        result.append(case(name, p, b, status))
    return result


def retained(path):
    data = path.read_bytes()
    if sha(data) != CAPTURE_SHA256:
        raise ValueError("exact cell R2 capture identity changed")
    result = []
    with zipfile.ZipFile(path) as archive:
        payloads = json.loads(archive.read("INTEGER_PAYLOADS.json"))
        calls = json.loads(archive.read("INTEGER_CALLS.json"))
        selected = {"dense64": (1, 8, 16, 32, 64), "reversal": (19, 24, 25, 49), "capacity": (2,)}
        config_ids = {"dense64": "198630a3fa1fb2b40ee586acff62de5e397ba808d7656124caaaa5d6a1f392cb",
                      "reversal": "35a803564dab2d65ff47186da85828db2b37f9255eff3d8cd7753ce7db4b8299",
                      "capacity": "0f74adeb0f5aab2a31b2cbf526fb5eaa3f5834e8a5003c9008b3145b6c80cf13"}
        for profile, cursors in selected.items():
            for cursor in cursors:
                matches = []
                for index, call in enumerate(calls):
                    if call["config"]["sha256"] != config_ids[profile] or call["status"]:
                        continue
                    after = bytes.fromhex(payloads[call["after"]["sha256"]])
                    assert sha(after) == call["after"]["sha256"]
                    k, limbs, clock = struct.unpack_from("<III", after, 4)
                    if clock != cursor:
                        continue
                    payload = after[:16+8*k*limbs]
                    assert after == payload+payload[16:]
                    assert call["native_receipt"]["values"] == [0]
                    assert call["native_receipt"]["buffers"][1]["sha256"] == sha(after)
                    matches.append((index, call, payload, k, limbs))
                assert len(matches) == 1
                index, call, payload, k, limbs = matches[0]
                origin = dict(kind="retained actual HIA recurrence output", capture_sha256=CAPTURE_SHA256,
                    call_member="INTEGER_CALLS.json", call_index=index, envelope_sha256=call["after"]["sha256"],
                    payload_sha256=sha(payload), profile=profile, cursor=cursor, new_scientific_sample=False)
                result.append(case(profile+"-cursor-"+str(cursor), payload, raw.pack_output(k, limbs, cursor), origin=origin))
        long = json.loads(archive.read("long.state.json"))
        payload = bytes.fromhex(long["payload_hex"])
        assert sha(payload) == long["payload_sha256"]
        k, limbs, cursor, masses = raw.parse_input(payload)
        assert (k, limbs, cursor) == (1, 1023, 1023)
        assert masses == (65535**1023 * 65536**1022, 65536**1022)
        result.append(case("closed-form-long-state", payload, raw.pack_output(k, limbs, cursor), origin=dict(
            kind="closed-form synthetic state, not 1023 native recurrence calls", capture_sha256=CAPTURE_SHA256,
            member="long.state.json", payload_sha256=sha(payload), new_scientific_sample=False)))
    return result
