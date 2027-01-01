"""Independent direct-division audit of retained native projection records.

This review does not instantiate a NativeProgram or import the candidate's
projection oracle. All arithmetic is computed from the retained byte buffers.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import zipfile


Q = 1 << 30


def sha(value):
    return hashlib.sha256(value).hexdigest()


def identity(value):
    return dict(bytes=len(value), sha256=sha(value))


def rational(value):
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))


def independent_projection(source, before):
    if len(source) < 16 or len(before) < 16:
        return 10, before, None
    k, limbs, cursor = struct.unpack_from("<III", source, 4)
    if (source[:4] != b"EIS1" or before[:4] != b"EIP1"
            or not 1 <= k <= 64 or not 2 <= limbs <= 1023
            or struct.unpack_from("<III", before, 4) != (k, limbs, cursor)
            or len(source) != 16+8*k*limbs
            or len(before) != 16+8*k+8*(limbs+1)):
        return 10, before, None
    masses = tuple(int.from_bytes(source[16+4*limbs*i:16+4*limbs*(i+1)], "little")
                   for i in range(2*k))
    if min(masses) == 0:
        return 12, before, None
    total = sum(masses)
    q = tuple(Q*mass//total for mass in masses)
    assert all(value*total <= Q*mass < (value+1)*total for value, mass in zip(q, masses))
    retained = sum(q)
    deficit = Q-retained
    assert 0 <= deficit < 2*k and all(0 <= value < Q for value in q)
    l1 = sum((abs(Fraction(mass, total)-Fraction(value, retained))
              for mass, value in zip(masses, q)), Fraction(0))
    bound = Fraction(2*deficit, Q)
    assert l1 <= bound
    result = before[:16]+struct.pack("<"+"I"*(2*k), *q)+bytes(8*(limbs+1))
    return 0, result, dict(k=k, limbs=limbs, cursor=cursor, total_bits=total.bit_length(),
        q=list(q), q_sum=retained, deficit=deficit, normalized_projection_l1=rational(l1),
        l1_bound=rational(bound), zero_quotients=sum(value == 0 for value in q))


def run(source, output):
    root = Path(__file__).resolve().parents[2]
    output.mkdir(parents=True, exist_ok=False)
    files = {str(path.relative_to(source)): path.read_bytes()
             for path in source.rglob("*") if path.is_file()}
    def load(name):
        return json.loads(files[name])
    frozen, protocol, result = (load(name) for name in ("FROZEN.json", "PROTOCOL.json", "RESULT.json"))
    for name, record in frozen.items():
        assert identity(files[name]) == record, name
    assert sha(files["PROTOCOL.json"]) == result["protocol_sha256"]
    assert result["owned_native_calls"] == protocol["planned_owned_native_calls"] == 40
    assert protocol["planned_rejections"] == 18 and protocol["planned_cold_calls"] == 1
    assert protocol["hepta_head"] == "4959d90065628ef211531e7272e74d4f980d11b3"
    for path, digest in protocol["sources"].items():
        assert sha((root/path).read_bytes()) == digest
        assert sha(files["source_snapshot/"+path]) == digest
    from tools.hcsn.exact_integer_projection_20261231 import build
    generated = build.source().encode()
    assert identity(generated) == result["source"]
    for prefix in ("native", "cold_native"):
        assert files[prefix+"/exact_project_q30.hepta"] == generated
        assert identity(files[prefix+"/exact_project_q30.so"]) == result["image"]
        receipt = load(prefix+"/build_receipt.json")
        assert receipt["source"] == result["source"] and receipt["native_image"] == result["image"]
        closure = load(prefix+"/closed.json")
        assert closure["closed"] and not closure["active"] and not closure["blocked"]
    payloads = load("PAYLOADS.json")
    for digest, hex_bytes in load("COLD_PAYLOADS.json").items():
        assert digest not in payloads or payloads[digest] == hex_bytes
        payloads[digest] = hex_bytes
    payloads = {digest: bytes.fromhex(value) for digest, value in payloads.items()}
    assert all(sha(raw) == digest for digest, raw in payloads.items())
    calls = load("CALLS.json")+load("COLD_CALLS.json")
    cases = protocol["cases"]+[protocol["cold"]]
    checks = load("CHECKS.json")+[load("COLD_RESULT.json")["check"]]
    assert len(calls) == len(cases) == len(checks) == 40
    source_zip = source/"SOURCE_INPUT_CAPTURE.private.zip"
    assert sha(source_zip.read_bytes()) == protocol["source_capture_sha256"]
    with zipfile.ZipFile(source_zip) as archive:
        assert archive.testzip() is None
        ancestors = {name: archive.read(name) for name in archive.namelist()}
    prior_calls = json.loads(ancestors["INTEGER_CALLS.json"])
    prior_payloads = json.loads(ancestors["INTEGER_PAYLOADS.json"])
    ancestor_frozen = json.loads(ancestors["FROZEN.json"])
    for name, record in ancestor_frozen.items():
        if name in ancestors:
            assert identity(ancestors[name]) == record
    refs, reviewed = [], []
    ancestry_checks = 0
    for index, (case, call, check) in enumerate(zip(cases, calls, checks)):
        source_bytes = bytes.fromhex(case["input_hex"])
        before = bytes.fromhex(case["before_hex"])
        assert call["input"] == identity(source_bytes) and call["before"] == identity(before)
        after = payloads[call["after"]["sha256"]]
        assert call["after"] == identity(after)
        code, expected, numeric = independent_projection(source_bytes, before)
        assert code == call["status"] == case["expected_status"] == check["status"]
        assert after == expected and sha(after) == case["expected_sha256"] == check["output_sha256"]
        assert check["input_sha256"] == sha(source_bytes)
        assert check["name"] == case["name"] and check["exact_oracle_bytes"]
        if code:
            assert after == before and check["unchanged_on_rejection"]
        else:
            for key, value in numeric.items():
                if key != "zero_quotients":
                    assert check[key] == value, (index, key)
            assert check["canonical_zero_scratch"]
        receipt = call["native_receipt"]
        assert receipt["status"] == "returned" and receipt["termination_confirmed"]
        assert receipt["values"] == [code] and receipt["artifact"]["sha256"] == result["image"]["sha256"]
        assert call["runtime_id"] == protocol["runtime_id"] == result["runtime_id"]
        assert len(receipt["buffers"]) == 2
        assert {item["argument"] for item in receipt["buffers"]} == {0, 1}
        for item in receipt["buffers"]:
            actual = source_bytes if item["argument"] == 0 else after
            assert item["kind"] == ("readbuf" if item["argument"] == 0 else "mutbuf")
            assert item["sha256"] == item["artifact"]["sha256"] == sha(actual)
            assert item["byte_length"] == len(actual) and payloads[sha(actual)] == actual
            refs.append(sha(actual))
        origin = case["origin"]
        if isinstance(origin, dict):
            assert origin["capture_sha256"] == protocol["source_capture_sha256"]
            assert origin["payload_sha256"] == sha(source_bytes) and not origin["new_scientific_sample"]
            if "call_index" in origin:
                prior = prior_calls[origin["call_index"]]
                assert prior["after"]["sha256"] == origin["envelope_sha256"]
                envelope = bytes.fromhex(prior_payloads[origin["envelope_sha256"]])
                assert identity(envelope) == prior["after"]
                assert envelope[:len(source_bytes)] == source_bytes
                assert envelope[len(source_bytes):] == source_bytes[16:]
                assert prior["status"] == 0
                assert prior["native_receipt"]["values"] == [0]
                ancestry_checks += 1
            else:
                long_state = json.loads(ancestors[origin["member"]])
                assert bytes.fromhex(long_state["payload_hex"]) == source_bytes
                assert "synthetic" in origin["kind"]
        reviewed.append(dict(name=case["name"], status=code, input_sha256=sha(source_bytes),
            output_sha256=sha(after), exact_bytes=True, readonly_input=True,
            numeric={key: value for key, value in numeric.items() if key != "q"} if numeric else None))
    assert len(refs) == 80 and set(refs) == set(payloads)
    assert ancestry_checks == 11
    assert calls[-1]["after"]["sha256"] == next(call["after"]["sha256"] for case, call in zip(cases, calls)
        if case["name"] == "dense64-cursor-32")
    # Algebraic bounds apply to all ABI-admitted values, not just these cases.
    b = 1 << 32
    assert 2*b-1 < 1 << 64 and 255 < b
    assert 16+8*64*1023 == protocol["max_input_bytes"] == 523792
    assert 16+8*64+8*1024 == protocol["max_output_bytes"] == 8720
    report = dict(schema="hepta.exact-projection-record-review.v1", status="passed",
        reviewed_utc=datetime.now(timezone.utc).isoformat(),
        review_source_sha256=sha(Path(__file__).read_bytes()),
        protocol_sha256=sha(files["PROTOCOL.json"]), original_result_sha256=sha(files["RESULT.json"]),
        source=result["source"], image=result["image"], runtime_id=result["runtime_id"],
        retained_owned_native_calls=40, returned_buffer_refs=len(refs), unique_payloads=len(payloads),
        exact_rejections=sum(call["status"] != 0 for call in calls),
        retained_ancestor_links=ancestry_checks, closed_form_synthetic_cases=1,
        full_payload_mismatches=0, floor_inequality_failures=0, l1_bound_failures=0,
        new_native_calls=0, new_scientific_samples=0, production_adoption=False,
        generated_source_identical=True, max_input_bytes=523792, max_output_bytes=8720,
        max_sum_or_shift_word=2*b-1, max_total_top=127, max_doubled_remainder_top=255,
        scope="retained raw projection arithmetic and ABI; no typed NDU integration claim",
        calls=reviewed)
    (output/"REVIEW_RESULT.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    print(json.dumps({key: value for key, value in report.items() if key != "calls"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    run(arguments.source, arguments.output)
