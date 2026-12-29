"""Synthetic exact-answer and refusal fixtures; no native or model execution."""
import copy
from fractions import Fraction as F
import hashlib
import json
import struct
import unittest

import numeric_receipt as nr

R = F(708199901541993, 1125899906842624)
M = F(1, 131072)
RESERVATION = "1099511627775/1099511627776"
REVIEWS = []


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def dg(value):
    return hashlib.sha256(wire(value)).hexdigest()


def words(values):
    return b"".join(struct.pack("<d", float(x)) for x in values)


class MemoryReader:
    """Fixture-only store; not an actual HIA service or execution witness."""
    def __init__(self):
        self.items = {}
        self.calls = []
        self.mutate_after = None
        self.counts = {}

    def put_fixture(self, name, raw, kind, metadata):
        ref = {"id": "fixture."+name, "sha256": pin(raw)["sha256"], "uri": "fixture://"+name}
        self.items[ref["id"]] = [ref, raw, kind, metadata]
        return copy.deepcopy(ref)

    def get(self, ref, *, kind):
        self.calls.append((ref["id"], kind))
        self.counts[ref["id"]] = self.counts.get(ref["id"], 0)+1
        expected, raw, saved_kind, metadata = self.items[ref["id"]]
        if wire(ref) != wire(expected) or kind != saved_kind:
            raise ValueError("fixture reference mismatch")
        if self.mutate_after == ref["id"] and self.counts[ref["id"]] >= 2:
            metadata["fixture_provenance"]["qualified"] = 1
        return raw, metadata  # Deliberately shares metadata, exercising deep snapshot.


def build(*, diagonal=F(1), first_delta=F(), first_rhs=F(),
          lam=F(), constant=F(), mixed=False, zero_sign=False, status=0):
    G = [F() for _ in range(3*53*53)]
    for a in range(3):
        for i in range(53):
            G[a*53*53+i*53+i] = diagonal
    b, delta = [F() for _ in range(159)], [F() for _ in range(159)]
    b[0], delta[0] = first_rhs, first_delta
    if mixed:
        G[0], G[1], G[53], G[54] = F(2), F(1), F(1), F(2)
        b[0], b[1], delta[0], delta[1] = F(1,8), F(-1,8), F(1,8), F(-1,8)
    g_raw, b_raw, d_raw = words(G), words(b), words(delta)
    lambda_raw = words([lam])
    if zero_sign:
        g_raw = g_raw[:8] + bytes.fromhex("0000000000000080") + g_raw[16:]
        d_raw = bytes.fromhex("0000000000000080") + d_raw[8:]
        lambda_raw = bytes.fromhex("0000000000000080")
    packet, c_raw = g_raw+b_raw+lambda_raw, words([constant])
    constraints = {"matrix_lower_bound": str(M), "radius": str(R),
                   "reservation": RESERVATION, "fixture_coordinate_shape": [3,53]}
    manifest = {"schema":"hepta.learned-lsq159.shared-quadratic.v1",
                "shape":[3,53], "G_shape":[3,53,53], "ridge":"1/65536",
                "files":{"G.f64le":pin(g_raw), "b.f64le":pin(b_raw), "c.f64le":pin(c_raw)},
                "binding":{"fit_constraints":constraints}}
    gram_raw = wire(manifest)
    store = MemoryReader()
    image = b"synthetic-fixture-not-an-executable"
    image_metadata = {"output_kind":"shared",
        "signatures":{"ldl159_rne":{"parameters":["readbuf","mutbuf","mutbuf"],"returns":["u32"]}},
        "fixture_provenance":{"qualified":True}}
    artifact = store.put_fixture("kernel", image, "native", image_metadata)
    lease = {"id":"fixture.lease", "slot":"fixture.slot", "generation":1, "artifact":artifact}
    initial = [packet, b"\x3c"*13144, b"\xa5"*1272]
    intent = {"request_id":"fixture.request", "session_id":"fixture.session",
        "plan_sha256":"1"*64,
        "params":{"role":"affine","function":"ldl159_rne",
                  "arguments":[{"bytes_hex":raw.hex()} for raw in initial]}}
    outputs = [packet, b"\x5a"*13144, d_raw if status == 0 else initial[2]]
    buffers = []
    for arg, raw in enumerate(outputs):
        metadata = {"lease":lease["id"],"generation":1,"artifact":artifact,
                    "function":"ldl159_rne","argument":arg,"termination_confirmed":True}
        ref = store.put_fixture("buffer."+str(arg), raw, "invocation-buffer", metadata)
        buffers.append({"argument":arg,"kind":"readbuf" if arg == 0 else "mutbuf",
                        "byte_length":len(raw),"sha256":pin(raw)["sha256"],"artifact":ref})
    response = {"termination_confirmed":True,"status":"returned","artifact":artifact,
                "generation":1,"values":[status],"buffers":buffers}
    done = {"request_sha256":dg(intent),"result":response}
    intent_raw, done_raw = wire(intent), wire(done)
    contract = {"schema":"hepta.lsq159.numeric-receipt-contract.v1","origin":"synthetic_fixture",
        "fit_constraints":copy.deepcopy(constraints), "gram_manifest":pin(gram_raw),"c":pin(c_raw),
        "packet":pin(packet),"lambda_hex":lambda_raw.hex(),"intent":pin(intent_raw),"done":pin(done_raw),
        "lease":lease,"role":"affine","kernel":{"function":"ldl159_rne","source_sha256":"2"*64,
        "image":pin(image),"metadata_sha256":dg(image_metadata)}}
    return {"contract":contract,"gram_raw":gram_raw,"c_raw":c_raw,"intent_raw":intent_raw,
            "done_raw":done_raw,"reader":store}


def revise_done(case, change):
    value = json.loads(case["done_raw"])
    change(value)
    case["done_raw"] = wire(value)
    case["contract"]["done"] = pin(case["done_raw"])


def review(name, case):
    record = {"name": name, "completed": False,
              "contract": pin(wire(case["contract"])),
              "gram_manifest": pin(case["gram_raw"]),
              "original_intent": pin(case["intent_raw"]), "original_done": pin(case["done_raw"])}
    REVIEWS.append(record)
    try:
        result = nr.review_numeric_receipt(**case)
        record.update(completed=True, status=result["status"], reason=result.get("reason"),
                      result=result, result_sha256=dg(result))
        return result
    finally:
        record["fixture_store_reads"] = len(case["reader"].calls)

def replace_capture(case, argument, raw):
    done = json.loads(case["done_raw"])
    item = next(x for x in done["result"]["buffers"] if x["argument"] == argument)
    old_ref = item["artifact"]
    entry = case["reader"].items[old_ref["id"]]
    new_ref = {**old_ref, "sha256": pin(raw)["sha256"]}
    case["reader"].items[old_ref["id"]] = [new_ref, raw, entry[2], entry[3]]
    item.update(artifact=copy.deepcopy(new_ref), sha256=pin(raw)["sha256"], byte_length=len(raw))
    case["done_raw"] = wire(done)
    case["contract"]["done"] = pin(case["done_raw"])


class NumericReceiptTests(unittest.TestCase):
    def common(self, result, expected):
        self.assertEqual(result["status"], expected)
        self.assertIsNone(result["decision"])
        self.assertIsNone(result["adoption_authority"])
        self.assertIsNone(result["epsilon_gap_gate"])
        self.assertIs(result["quality_evaluated"], False)
        self.assertIs(result["production_eligible"], False)
        self.assertEqual(result["origin"], "synthetic_fixture")
        for key in ("training_steps", "new_native_invocations", "new_model_calls",
                    "new_teacher_queries", "TEST_reads"):
            self.assertEqual(result[key], 0)

    def test_01_zero_exact_solution(self):
        result = review("zero_exact_solution", build())
        self.common(result, "NUMERIC_CERTIFIED_PROPOSAL")
        cert = result["certificate"]
        for name in ("actual_norm_squared", "exact_residual_squared",
                     "objective_on_f64_compiled_matrix", "certified_suboptimality_upper"):
            self.assertEqual(F(cert[name]), 0)
        self.assertEqual(result["residual"], ["0"]*159)
        self.assertEqual(result["SPD_certificate"]["minimum_pivot_by_block"],
                         [str(1-M)]*3)

    def test_02_fixed_lambda_exact_solution(self):
        result = review("fixed_lambda_exact_solution",
                        build(first_rhs=F(1,4), first_delta=F(1,8), lam=F(1), constant=F(1)))
        self.common(result, "NUMERIC_CERTIFIED_PROPOSAL")
        cert = result["certificate"]
        self.assertEqual(F(cert["actual_norm_squared"]), F(1,64))
        self.assertEqual(F(cert["exact_residual_squared"]), 0)
        self.assertEqual(F(cert["certified_suboptimality_upper"]), R*R-F(1,64))
        self.assertEqual(F(cert["objective_on_f64_compiled_matrix"]), F(61,64))
        self.assertGreater(F(cert["certified_suboptimality_upper"]), 0)

    def test_03_coupled_exact_solution(self):
        result = review("coupled_exact_solution", build(mixed=True, constant=F(1)))
        self.common(result, "NUMERIC_CERTIFIED_PROPOSAL")
        cert = result["certificate"]
        self.assertEqual(F(cert["actual_norm_squared"]), F(1,32))
        self.assertEqual(F(cert["exact_residual_squared"]), 0)
        self.assertEqual(F(cert["objective_on_f64_compiled_matrix"]), F(31,32))
        self.assertEqual(F(cert["certified_suboptimality_upper"]), 0)
        block = result["SPD_certificate"]["blocks"][0]
        self.assertEqual(F(block["D"][0]), 2-M)
        self.assertEqual(F(block["D"][1]), 2-M-1/(2-M))
        self.assertEqual(F(block["L_strict_lower"][1][0]), 1/(2-M))

    def test_04_large_gap_does_not_invent_threshold(self):
        result = review("nonzero_residual_no_epsilon",
                        build(first_rhs=F(1,4), constant=F(1)))
        self.common(result, "NUMERIC_CERTIFIED_PROPOSAL")
        cert = result["certificate"]
        self.assertEqual(F(cert["exact_residual_squared"]), F(1,16))
        self.assertEqual(F(cert["certified_suboptimality_upper"]), F(8192))
        self.assertEqual(F(cert["objective_on_f64_compiled_matrix"]), 1)
        self.assertEqual(result["residual"][0], "-1/4")

    def test_05_original_radius_and_next_word(self):
        boundary = review("exact_original_radius", build(first_delta=R, first_rhs=R))
        self.common(boundary, "NUMERIC_CERTIFIED_PROPOSAL")
        self.assertEqual(F(boundary["certificate"]["actual_norm_squared"]), R*R)
        self.assertEqual(F(boundary["certificate"]["certified_suboptimality_upper"]), 0)
        self.assertGreater(R, R*F(RESERVATION))
        word = int.from_bytes(words([R]), "little")
        next_value = F(struct.unpack("<d", (word+1).to_bytes(8, "little"))[0])
        self.assertGreater(next_value, R)
        outside = review("next_f64_word_outside_radius",
                         build(first_delta=next_value, first_rhs=next_value))
        self.common(outside, "NUMERICAL_INADMISSIBLE")
        self.assertEqual(outside["reason"], "EXACT_BALL")
        self.assertEqual(F(outside["certificate"]["actual_norm_squared"]), next_value**2)
        self.assertIsNone(outside["residual"])

    def test_06_signed_zero_value_and_word_identity(self):
        case = build(zero_sign=True)
        result = review("signed_zero_numeric_equality", case)
        self.common(result, "NUMERIC_CERTIFIED_PROPOSAL")
        self.assertEqual(result["candidate"]["sha256"],
                         pin(bytes.fromhex("0000000000000080")+b"\0"*1264)["sha256"])
        wrong = build(zero_sign=True)
        wrong["contract"]["lambda_hex"] = "0000000000000000"
        rejected = review("signed_zero_lambda_word_mismatch", wrong)
        self.common(rejected, "NOT_EVALUATED")
        self.assertEqual(rejected["reason"], "LAMBDA_WORD_IDENTITY")

    def test_07_nonpositive_exact_ldl(self):
        result = review("nonpositive_exact_ldl", build(diagonal=M))
        self.common(result, "NOT_EVALUATED")
        self.assertEqual(result["reason"], "EXACT_POSITIVE_LDL_PIVOT")

    def test_08_nonfinite_actual_candidate(self):
        case = build()
        replace_capture(case, 2, bytes.fromhex("000000000000f87f")+b"\0"*1264)
        result = review("nonfinite_actual_candidate", case)
        self.common(result, "NOT_EVALUATED")
        self.assertEqual(result["reason"], "NONFINITE_F64")

    def test_09_original_request_binding(self):
        case = build()
        revise_done(case, lambda d: d.update(request_sha256="3"*64))
        result = review("wrong_original_done_request", case)
        self.common(result, "NOT_EVALUATED")
        self.assertEqual(result["reason"], "ORIGINAL_DONE_REQUEST")
        self.assertEqual(case["reader"].calls, [])

    def test_10_after_metadata_json_type(self):
        case = build()
        case["reader"].mutate_after = "fixture.kernel"
        result = review("kernel_after_boolean_to_integer", case)
        self.common(result, "UNKNOWN")
        self.assertEqual(result["reason"], "RECORDED_ARTIFACT_CHANGED")
        self.assertEqual(result["prior_status"], "NUMERIC_CERTIFIED_PROPOSAL")
        self.assertIs(result["recorded_artifacts_after_equal"], False)
        self.assertIs(type(case["reader"].items["fixture.kernel"][3]
                           ["fixture_provenance"]["qualified"]), int)

    def test_11_unknown_termination_is_not_refusal(self):
        case = build()
        revise_done(case, lambda d: d["result"].update(termination_confirmed=False))
        result = review("unknown_termination", case)
        self.common(result, "UNKNOWN")
        self.assertEqual(result["reason"], "NATIVE_TERMINATION_UNKNOWN")
        self.assertEqual(case["reader"].calls, [])

    def test_12_completed_refusal_output_must_be_unchanged(self):
        good = review("completed_kernel_refusal", build(status=7))
        self.common(good, "NUMERIC_REFUSED")
        self.assertIs(good["output_unchanged_on_completed_refusal"], True)
        self.assertNotIn("SPD_certificate", good)
        case = build(status=7)
        replace_capture(case, 2, b"\0"*1272)
        bad = review("completed_refusal_changed_output", case)
        self.common(bad, "UNKNOWN")
        self.assertEqual(bad["reason"], "REFUSAL_OUTPUT_CHANGED")

    def test_13_actual_input_binding(self):
        case = build()
        initial = bytes.fromhex(json.loads(case["intent_raw"])["params"]["arguments"][0]["bytes_hex"])
        changed = bytes([initial[0]^1])+initial[1:]
        replace_capture(case, 0, changed)
        result = review("actual_input_changed", case)
        self.common(result, "UNKNOWN")
        self.assertEqual(result["reason"], "ACTUAL_INPUT_CHANGED")

    def test_14_generation_boolean_not_integer(self):
        case = build()
        revise_done(case, lambda d: d["result"].update(generation=True))
        result = review("generation_boolean_not_integer", case)
        self.common(result, "NOT_EVALUATED")
        self.assertEqual(result["reason"], "NATIVE_LEASE_IDENTITY")
        self.assertEqual(case["reader"].calls, [])


if __name__ == "__main__":
    unittest.main()
