"""Optional source check. Reads the archived files as bytes or JSON; executes none."""
import base64
import hashlib
import json
import struct
from pathlib import Path
from fractions import Fraction

ROOT = Path(__file__).resolve().parent.parent
W = "tools/hcsn/positive_weight_q48_20261229/"
A = "tools/hcsn/analytic_target_20261229/RESULTS.portable_v2.json"
PINS = {
    "local420/index.json": "86e816346b05f7636d7bb0b8de32bd7dd48e46fb62393d040b543f0c467bb9fc",
    "local396/index.json": "396eeefd9392a2e0c600bb7b551c4b0d09b3b52c1db30b1273314df1f2b35ab2",
    "exp380/spectrum.json": "cd0be8399cf754a635297cfd3e28aa11e2278282a2a8c95177caf42aa0a44750",
    "work394/results.json": "7420ff1ba37acf8fb47a51887957d95b3bbd1835733312e1045f613eb2529753",
    "work394/rates151.b64": "eefe6a6d44f9e4ac4c3562a45643e1fb692c21e2555c773df9713580f28a494d",
    "work396/owner396.hrq": "a79d765d46891fc19343e32dac066b0bd7c93021f1d016635174d827deaefb34",
    "work396/owner396.pin": "818ae4785ba16e8dc5079cedd4154f1684889b88e727a0c1742b8c4f98cbdf8b",
    "work398/cold_plan.json": "3b2c0481a6011653920a600b688e0a63b454da9edcd612b7626acc31881364ba",
    "recap398/cold398.json": "fc4751f56bff4778ced2cb6a8831cd0da8ef2fbc87ac2a19b68a7a93a1eb7e77",
}

def check(ok):
    if not ok:
        raise ValueError("source mismatch")


def digest(x):
    return hashlib.sha256(x).hexdigest()


def f64(seq):
    return struct.pack(">151d", *seq)


def main():
    cache = {k:(ROOT/k).read_bytes() for k in PINS}
    check({k:digest(b) for k,b in cache.items()} == PINS)
    static, index = {}, {}
    for folder, prefix in [("local420", W), ("local396", A)]:
        for row in json.loads(cache[folder+"/index.json"]):
            path = row["path"]
            if not path.startswith(prefix):
                continue
            b = (ROOT/folder/path).read_bytes()
            check(row["sha"] == hashlib.sha1(b"blob %d\0" % len(b)+b).hexdigest())
            check(row["size"] == len(b))
            index[path] = dict(sha256=digest(b), blob=row["sha"], length=len(b))
            if path.endswith(".json"):
                static[path] = json.loads(b)
    check(len(index) == 7)
    a = static[A]
    p, r, fmt = [static[W+k] for k in ("PROTOCOL.json","RESULTS.local.v1.json","FORMAT.json")]
    check(fmt["exit_code"] == 0 and fmt["unchanged"] is True)
    check(fmt["before_sha256"] == fmt["after_sha256"] ==
          {k:v["sha256"] for k,v in index.items() if k != W+"FORMAT.json"})
    check(r["source_sha256"] == {k:index[W+k]["sha256"] for k in ("compiler.py","qualify.py","PROTOCOL.json")})
    check(index[A]["sha256"] == p["source_sha256"] == r["input_result_sha256"])
    check((p["weights"],p["fraction_bits"],p["random_seed"]) == (151,48,2026122903))
    for report,n in [(a,41),(r,195)]:
        check(report["passed"] == report["checked"] == len(report["checks"]) == n)
        check(report["all_checks_passed"] and all(x["passed"] is True for x in report["checks"]))
        check(len({x["name"] for x in report["checks"]}) == n)
    check([sum(t["name"].startswith(k) for t in r["checks"])
           for k in ("aggregate_","rounding_","invalid_")] == [171,12,6])
    old = json.loads(cache["exp380/spectrum.json"])
    rates, final = (a["weights"][k] for k in ("rates","final_positive"))
    check(f64(rates) == f64(r["rates_unchanged"]) == f64(old["rates"]))
    check(len(r["integer_weights"]) == 151 and all(type(v) is int and v>0 for v in r["integer_weights"]))
    check(r["maximum_observed_abs_accumulator"] == r["proved_abs_accumulator_bound"] == 2**112)
    check(old["lock"] == a["old_files_before_sha256"]["theta_edit_selection_20261229/SELECTION.lock.json"])
    # Elementwise source comparison without relying on a serialized digest.
    total = sum(map(Fraction, final))
    shares = [Fraction(w)*(1<<48)/total for w in final]
    base = list(map(int, shares))
    rank = sorted(range(151), key=lambda i: (base[i]-shares[i], i))
    for index_to_raise in rank[:(1<<48)-sum(base)]:
        base[index_to_raise] += 1
    check(base == r["integer_weights"])
    qbytes = b"".join(x.to_bytes(6,"big") for x in r["integer_weights"])
    anchors,grid = r["checks"][4:6]
    check([x["name"] for x in (anchors,grid)] == ["actual_two_anchors","fixed_grid_perturbation"])
    hist = dict(passed=195, aggregate=171, signed_rounding=12, other_inputs=6,
                anchor_max=str(anchors["maximum_absolute_drift"]), grid=grid["points"],
                grid_max=str(grid["maximum_absolute_difference"]), max_abs_accumulator=2**112)
    cases = json.loads(cache["work394/results.json"])["cases"]
    h = {}
    for tag,data in [("spectrum151",base64.b64decode(cache["work394/rates151.b64"])),
                     ("owner256",cache["work396/owner396.hrq"])]:
        v = cases[tag]
        check(digest(data) == v["sidecar_sha256"] and len(data) == v["sidecar"])
        check(data[110:142].hex() == v["config_sha256"])
        if tag == "owner256":
            check(data[110:142] == cache["work396/owner396.pin"])
        sizes,off=[],142
        while off < len(data):
            n,bits=data[off]+1,data[off+1]
            off += 2 + (n*bits+7)//8
            sizes.append(n)
        check(off == len(data) and sum(sizes) == v["width"])
        h[tag] = {k:v[k] for k in ("raw_sha256","sidecar_sha256","config_sha256","width","checkpoint","sidecar")}
        h[tag]["groups"] = sizes
    run = json.loads(cache["recap398/cold398.json"])
    check(run["complete"] is True and run["cold_plan"] == PINS["work398/cold_plan.json"])
    cp = json.loads(cache["work398/cold_plan.json"])["files"]
    check(all(cp["owner396."+s] == PINS["work396/owner396."+s] for s in ("hrq","pin")))
    check(run["writer"]["rc"] == run["reader"]["rc"] == 0)
    check(run["control"] == run["resumed"] and run["cold"] == run["control"][:2] and len(run["cold"])==2)
    check(run["control_files"] == run["resumed_files"])
    checks = {k:[x["checkpoint"] for x in run[k]] for k in ("control","cold","resumed")}
    print(json.dumps(dict(
        pins=PINS, sources=index, reports=hist, metadata=r["metadata"],
        q48_u48be_sha256=digest(qbytes), rate_bits=f64(rates).hex(), final_bits=f64(final).hex(),
        earlier=dict(lock=old["lock"], selection=old["selection"],
                     rate_sha256=digest(f64(old["rates"])),weight_sha256=digest(f64(old["weights"])),
                     unchanged_weights=sum(a==b for a,b in zip(final,old["weights"])),
                     negative_weights=sum(w<0 for w in old["weights"])),
        hrq=h,cold_checkpoints=checks), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
