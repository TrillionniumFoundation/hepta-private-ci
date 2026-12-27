"""Original v1 fixture builders only, with explicit v2 canonical-string generations. No tests run on import."""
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
    lease = {"id":"fixture.lease", "slot":"fixture.slot", "generation":"1", "artifact":artifact}
    initial = [packet, b"\x3c"*13144, b"\xa5"*1272]
    intent = {"request_id":"fixture.request", "session_id":"fixture.session",
        "plan_sha256":"1"*64,
        "params":{"role":"affine","function":"ldl159_rne",
                  "arguments":[{"bytes_hex":raw.hex()} for raw in initial]}}
    outputs = [packet, b"\x5a"*13144, d_raw if status == 0 else initial[2]]
    buffers = []
    for arg, raw in enumerate(outputs):
        metadata = {"lease":lease["id"],"generation":"1","artifact":artifact,
                    "function":"ldl159_rne","argument":arg,"termination_confirmed":True}
        ref = store.put_fixture("buffer."+str(arg), raw, "invocation-buffer", metadata)
        buffers.append({"argument":arg,"kind":"readbuf" if arg == 0 else "mutbuf",
                        "byte_length":len(raw),"sha256":pin(raw)["sha256"],"artifact":ref})
    response = {"termination_confirmed":True,"status":"returned","artifact":artifact,
                "generation":"1","values":[status],"buffers":buffers}
    done = {"request_sha256":dg(intent),"result":response}
    intent_raw, done_raw = wire(intent), wire(done)
    contract = {"schema":"hepta.lsq159.numeric-receipt-contract.v2","origin":"synthetic_fixture",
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


