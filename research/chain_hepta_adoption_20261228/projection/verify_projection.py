"""Verify registered receipts without compiling or executing any external binary."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
import json
import runpy
import sys

ROOT = Path(__file__).resolve().parent
REFERENCE = "87c70da9e413335ff78c3bd928bfca5eb5a9508173ecc520e5c7222eaed93219"
EXPECTED = "538bf900c6c7d448e1d624e6f0840dc8d5ebb499b9fdb62023ce21256bdd0fc3"
SPAN = "8cc3e783bb4ee74718b653da1814fa0cf3ff6aee49af533369470b1eed8d635d"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def load(path, pin):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == pin, path.name)
    return raw


def projection(x,d,a):
    """Mirror bounded limbs to compare with unbounded Fraction reference."""
    one, scale, base = 2**48, 2**102, 2**51
    m = x - d*one
    sign = (m>0) - (m<0)
    A,B = divmod(abs(m),base)
    C,D = divmod(a,base)
    low = B*D
    mid = A*D + B*C + low//base
    q = A*C + mid//base
    r = mid%base*base + low%base
    require(q*scale+r == abs(m)*a and 0 <= r < scale, "exact product")
    require(max(low,mid,q,r) < 2**103, "intermediates")
    def finish(k,u,v):
        return k + sign*int(u > v or (u==v and k%2==1))
    return (finish(d*one+sign*q,r,scale//2),
            finish(d+sign*(q//one),(q%one,r),(one//2,0)))


def main():
    parser = ArgumentParser()
    parser.add_argument("--observed", type=Path, help="optional direct or direct + old receipt")
    parser.add_argument("--spans", type=Path, help="optional independent span_math.json")
    opt = parser.parse_args()
    ref = ROOT/"reference.py"
    load(ref, REFERENCE)
    raw = load(ROOT/"expected.json", EXPECTED)
    baseline = json.loads(raw)
    code = runpy.run_path(str(ref))
    argv = sys.argv
    output = StringIO()
    try:
        sys.argv = [str(ref)]
        with redirect_stdout(output):
            code["main"]()
    finally:
        sys.argv = argv
    require(output.getvalue().encode() == raw, "recompute complete reference")
    count = 0
    for _, x,d,a,_ in code["stream"]():
        check = projection(x,d,a)
        require(check == code["exact"](x,d,a), "limb differential")
        count += 1
    require(count == baseline["direct_out"]["rows"], "input cardinality")
    s = baseline["exact"]
    result = dict(limb_matches=count, double_vs_single=sum(x["different_q24"] for x in s.values()),
                  hidden_ties=sum(x["hidden_ties"] for x in s.values()),
                  external_ties=sum(x["external_ties"] for x in s.values()),
                  span_pairs=0, native={})
    if opt.spans:
        data = json.loads(load(opt.spans, SPAN))["observations"]
        require(len(data)==len(baseline["spans"])==4, "span length")
        for v,o in zip(baseline["spans"],data):
            a = o["hte5_or_direct"]
            b = o["final_reference"]
            fields = (o["rate_q102"],o["drive_q24"],o["times"][-1]-o["times"][0],
                      a["rounded_hidden"],a["q24"],a["exact_product_q24"],o["hte4_split"]["q24"],
                      b["retention_used_q102"],b["nearest_q24"])
            require(fields == (v["rate_q102"],v["drive"],v["elapsed_us"],v["hidden"],
                               v["anchored_double"],v["single"],v["incremental_double"],
                               v["retention"],v["analytical"]), "span comparison")
        result["span_pairs"] = len(data)
    if opt.observed:
        got = json.loads(opt.observed.read_bytes())
        rec = got.pop("observed")
        got["observed"] = {}
        require(got == baseline and set(rec) in ({"direct"},{"direct","old"}), "bound references")
        for name, data in rec.items():
            target = baseline[name+"_out"]
            require(data == dict(rows=target["rows"],sha256=target["sha256"],exit=0), "native receipt")
            result["native"][name] = data["rows"]
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
