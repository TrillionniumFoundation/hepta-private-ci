"""Reconcile fixed receipts with independent integer replay, without importing the host."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LIMIT = (1 << 32)-1


def verify(ok):
    if not ok:
        raise ValueError("inconsistent carry trace")


def read(path, pin):
    raw = path.read_bytes()
    verify(sha256(raw).hexdigest() == pin)
    return raw


def reference(budget, debits):
    result = budget
    verify(type(budget) is int and budget in range(1 << 32) and len(debits) == 4)
    for d in debits:
        verify(type(d) is int and 0 <= d <= result)
        result -= d
    return [budget, *debits, result]


def main(work, index, hia):
    pin = "f7de846c3a8833ec3711f336b559df83fa631c4b3b9001fcc642d1c56069d3d0"
    t = json.loads(read(HERE/"carry_results.json", pin))
    verify(t["plan"] == "6ef31ab897c0577f92c10a382979ccd24f5c1811" and t["identical"] is True and t["isolated"] == 20)
    verify(all(t[k] is False for k in ("production", "real_orders", "settlement")))
    for file in ("carry_host.py", "carry_trial.py"):
        read(HERE/file, t["scripts"][file])
    c = t["compiled"]
    read(hia, c["source"])
    verify(len(c["identities"]) == 2 and c["identities"][0] == c["identities"][1])
    gen = c["identities"][0]
    verify(gen["core_sha256"] == gen["input_sha256"] == c["core"])
    verify(c["images"] == [gen["artifact_sha256"]]*2 and t["retained"]["image"] not in c["images"])
    verify(gen["object_sha256"] == t["retained"]["object"])
    w = json.loads(read(work, t["workload"]))["cases"]
    m = json.loads(read(index, t["mapping"]))
    verify(len(w) == 100 and len(m) == len(t["records"]) == 20)
    different = distinct = cases = 0
    for i, (g, r) in enumerate(zip(m, t["records"], strict=True)):
        u = [1, 12, 24, LIMIT][i%4]
        verify(r["policy"] == g["policy_index"] == [0, 4, 32, 55, 59][i//4])
        verify(r["units"] == g["units"] == u and g["case_start"] == 5*i and g["case_count"] == 5)
        events = []
        for j in range(5):
            case = w[5*i+j]
            a = case["arguments"]
            e = reference(u if j == 0 else events[0][5], a[1:])
            verify(e[:5] == a and case["function"] == "remaining")
            verify(case["expected"] == {"status": "returned", "values": e[5:]})
            events.append(e)
            cases += 1
        verify(r["events"] == events)
        verify([e[-1] for e in events] == [g["early_returned_carry"], *g["late_returned"]])
        different += u != events[0][5]
        distinct += len({tuple(e[1:5]) for e in events[1:]}) > 1
    controls = t["controls"]
    verify(controls["frozen"] is True and controls["rejected_stub_calls"] == 1)
    def reveal(b):
        return [reference(b, [j+2 if i == j else 0 for i in range(4)]) for j in range(4)]
    verify(controls["native"] == [[reference(24, [a, 0, 0, 0]), *reveal(24-a)] for a in (7, 12)])
    verify(controls["stub_late"] == [reveal(6), reveal(13)])
    valid = 0
    for b in range(8):
        for x in range(b+1):
            for y in range(b-x+1):
                for z in range(b-x-y+1):
                    valid += b-x-y-z+1
    verify(t["checks"] == dict(small_valid=valid, small_rejected=8**5-valid,
                               other_valid=6, other_rejected=35))
    print(json.dumps(dict(result=pin, same_native_object=True, byte_equal_images=False,
                          early=len(m), contingent=cases-len(m), nontrivial_early=different,
                          differing_late_vectors=distinct, common_trace_verified=True,
                          exhaustive_u3_admitted=valid, full_u32_proof=False, settlement=False),
                     separators=(",", ":"), sort_keys=True))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
