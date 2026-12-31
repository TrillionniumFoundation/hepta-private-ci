"""Independent Fraction reaggregation of already captured native invocations."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

D, Q = 1 << 16, 1 << 30


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def oracle(config, before, observed):
    if len(config) < 12 or len(before) < 12 or observed not in (0, 1):
        return 10, before
    k, rho = struct.unpack_from("<II", config, 4)
    sk, cursor = struct.unpack_from("<II", before, 4)
    if (config[:4] != b"RQ16" or before[:4] != b"RQ30" or k != sk or not 1 <= k <= 64
            or len(config) != 12+8*k or len(before) != 12+8*k):
        return 10, before
    if cursor == 2**32-1:
        return 13, before
    parameters = list(struct.iter_unpack("<II", config[12:]))
    pairs = list(struct.iter_unpack("<II", before[12:]))
    if (rho >= D or any(p <= 0 or p >= D or h > D//2 for p, h in parameters)
            or any(a > Q or b > Q for a, b in pairs) or sum(map(sum, pairs)) > Q):
        return 11, before
    totals = [sum(pair[s] for pair in pairs) for s in (0, 1)]
    masses = []
    for (p, h), pair in zip(parameters, pairs):
        mixed = [int((1-F(rho, D))*pair[s]+F(rho, D)*F(totals[s], k))
                 for s in (0, 1)] if cursor else list(pair)
        prior = [int((1-F(h, D))*mixed[s]+F(h, D)*mixed[1-s])
                 for s in (0, 1)] if cursor else mixed
        likelihood = (p, D-p) if observed else (D-p, p)
        masses += [int(F(prior[s]*likelihood[s], D)) for s in (0, 1)]
    normalizer = sum(masses)
    if not normalizer:
        return 12, before
    after = b"RQ30"+struct.pack("<II", k, cursor+1)
    after += struct.pack("<"+"I"*(2*k), *(int(F(Q*x, normalizer)) for x in masses))
    return 0, after


def review(root):
    source = root/"evidence/regime-native-run01"
    read = lambda name: json.loads((source/name).read_text())
    protocol, calls, result = read("PROTOCOL.json"), read("NATIVE_CALLS.json"), read("RESULT.json")
    payloads = {key: bytes.fromhex(value) for key, value in read("NATIVE_BUFFER_PAYLOADS.json")["payloads"].items()}
    assert all(digest(raw) == key for key, raw in payloads.items())
    for case in protocol["raw_cases"]:
        for field in ("config_hex", "state_hex"):
            raw = bytes.fromhex(case[field]); payloads[digest(raw)] = raw
    genesis = b"RQ30"+struct.pack("<II", 12, 0)+struct.pack("<"+"I"*24, *([Q//24]*24))
    payloads[digest(genesis)] = genesis
    for call in calls:
        config = payloads[call["config"]["sha256"]]
        before = payloads[call["before"]["sha256"]]
        after = payloads[call["after"]["sha256"]]
        status, expected = oracle(config, before, call["observation"])
        assert (status, expected) == (call["status"], after), call["request_key"]
        receipt = call["native_receipt"]
        assert receipt["status"] == "returned" and receipt["termination_confirmed"] is True
        assert receipt["values"] == [status]
        assert receipt["artifact"]["sha256"] == result["native_image"]["sha256"]
        for buf, raw in zip(receipt["buffers"], (config, after)):
            assert buf["sha256"] == digest(raw) and buf["byte_length"] == len(raw)
    cold = read("COLD_RESULT.json")
    config = payloads[cold["native_receipt"]["buffers"][0]["sha256"]]
    before = payloads[cold["before_state_sha256"]]
    after = payloads[cold["after_state_sha256"]]
    assert oracle(config, before, 1) == (0, after)
    checkpoint = (source/"cold.final.state.json").read_bytes()
    assert digest(checkpoint) == cold["checkpoint_sha256"]
    assert bytes.fromhex(json.loads(checkpoint)["payload_hex"]) == after
    assert cold["native_receipt"]["termination_confirmed"] is True
    assert cold["runtime_id"] == result["runtime_id"] == read("RUNTIME.json")["runtime_id"]
    assert cold["owned_native_calls"] == 1
    for directory in ("native_main", "native_cold"):
        assert digest((source/directory/"regime_q30_step.so").read_bytes()) == result["native_image"]["sha256"]
        closure = read(directory+"/closed.json")
        assert closure["closed"] is True and closure["active"] == closure["blocked"] == []
    for name, identity in result["sources"].items():
        assert digest((root/"tools/hcsn/regime_belief_native_20261231"/name).read_bytes()) == identity
    return dict(schema="hepta.native-independent-review.v1", source_result_sha256=digest((source/"RESULT.json").read_bytes()),
                captured_main_calls_checked=len(calls), captured_cold_calls_checked=1,
                fraction_reference_mismatches=0, exact_source_and_both_images_verified=True,
                both_owners_closed_without_active_or_blocked_leases=True,
                new_native_calls=0, new_scientific_samples=0,
                reviewer_source_sha256=digest(Path(__file__).read_bytes()))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    output = root/"evidence/regime-native-independent-review.json"
    result = review(root)
    output.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps(result, sort_keys=True))
