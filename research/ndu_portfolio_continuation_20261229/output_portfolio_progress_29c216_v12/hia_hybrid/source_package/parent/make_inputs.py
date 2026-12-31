"""Construct a fixed native-kernel input set; no producer or reader is invoked."""
import hashlib
import json
import math
import os
from fractions import Fraction as F
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent
Q = F(1, 2000)

def bits(x):
    return struct.pack(">d", x).hex()

def frac_pair(x):
    return [str(x.numerator), str(x.denominator)]

def outward(x, upper):
    v = float(x)
    f = F.from_float(v)
    if (upper and f < x) or (not upper and f > x):
        v = math.nextafter(v, math.inf if upper else -math.inf)
    assert (F.from_float(v) >= x) if upper else (F.from_float(v) <= x)
    return bits(v)

cases = []

def add_case(name, values, *, counts=None, h=F(1,4), beta=F(1,2),
             domain=(F(-9,8),F(1,8)), fee=(F(0),F(0)), tag=None):
    if counts is None:
        counts = [1] * len(values)
    atoms = []
    for count, value in zip(counts, values, strict=True):
        lo, hi = value if type(value) is tuple else (value,value)
        lo, hi = F(lo), F(hi)
        atoms.append({"count":count,"lo":outward(lo,False),"hi":outward(hi,True),
                      "source_interval":[frac_pair(lo),frac_pair(hi)]})
    row = {"id":name,"h":outward(F(h),False),"beta":outward(F(beta),False),
           "lower":outward(F(domain[0]),False),"upper":outward(F(domain[1]),True),
           "fee_lo":outward(F(fee[0]),False),"fee_hi":outward(F(fee[1]),True),
           "atoms":atoms,"expected":"ACCEPT","tag":tag,
           "source_fee":[frac_pair(F(fee[0])),frac_pair(F(fee[1]))]}
    assert F.from_float(struct.unpack(">d",bytes.fromhex(row["h"]))[0]) == F(h)
    assert F.from_float(struct.unpack(">d",bytes.fromhex(row["beta"]))[0]) == F(beta)
    cases.append(row)
    return row

add_case("P00_constant", [F(-1,2)], tag="constant")
add_case("P01_paid_noop", [F(-1,2)], fee=(Q,Q), tag="paid_noop")
add_case("P02_free_noop", [F(-1,2)], tag="free_noop")
add_case("P03_origin_base", [F(-3,4),F(-1,4)], counts=[1,3], tag="origin_base")
add_case("P04_origin_shift", [F(1,2),F(1)], counts=[1,3],
         domain=(F(1,8),F(11,8)), tag="origin_shift_5_over_4")
add_case("P05_equal_risk", [F(-3,4),F(-1,4)])
add_case("P06_zero_nominal", [F(-1),F(-1,2),F(0)], counts=[0,1,3])
add_case("P07_child_boxes", [(F(-7,8),F(-3,4)),(F(-3,8),F(-1,4))],
         counts=[3,5],fee=(Q,Q))
add_case("P08_beta_zero", [F(-1),F(-1,3),F(0)],counts=[1,2,3],beta=F(0))
add_case("P09_max_mass", [F(-1),F(0)], counts=[500000000,500000000])
add_case("P10_rare", [F(-1),F(0)], counts=[1,999999999])
add_case("P11_adjacent", [F.from_float(math.nextafter(-0.5,-math.inf)),
                          F.from_float(math.nextafter(-0.5,math.inf))])
add_case("P12_subnormal", [F(-1,1<<1074),F(0)])
add_case("P13_sixteen", [F(-i,16) for i in range(16)],counts=list(range(1,17)))
add_case("P14_fee_box", [F(-1,2),F(-1,4)],fee=(Q,2*Q))
add_case("P15_small_h", [F(-1),F(0)],h=F(1,1<<20))
add_case("P16_large_h", [F(-1),F(0)],h=F(1<<20))
for i in range(12):
    add_case("P%02d_grid"%(17+i),
             [F(-16+((i*7+j*3)%16),16) for j in range(4)],
             counts=[1,2,3,4], beta=[F(0),F(1,8),F(1,2)][i%3],
             h=[F(1,16),F(1,4),F(1),F(4)][i%4],fee=(Q,Q))

def bad(name, code, change):
    row=json.loads(json.dumps(cases[0]))
    row["id"]=name;row["expected"]=code;row["tag"]="registered_rejection"
    change(row);cases.append(row)

bad("R00_zero_h","RISK_DOMAIN",lambda r:r.update(h=bits(0.0)))
bad("R01_negative_beta","RISK_DOMAIN",lambda r:r.update(beta=bits(-0.5)))
bad("R02_nan_h","NONFINITE",lambda r:r.update(h="7ff8000000000001"))
bad("R03_inf_atom","NONFINITE",lambda r:r["atoms"][0].update(hi="7ff0000000000000"))
bad("R04_empty_domain","VALUE_DOMAIN",lambda r:r.update(lower=r["upper"]))
bad("R05_reverse_fee","FEE_DOMAIN",lambda r:r.update(fee_lo=bits(0.5),fee_hi=bits(0.0)))
bad("R06_negative_fee","FEE_DOMAIN",lambda r:r.update(fee_lo=bits(-0.5)))
bad("R07_reverse_atom","ATOM_DOMAIN",lambda r:r["atoms"][0].update(lo=bits(0.0)))
bad("R08_outside_atom","ATOM_DOMAIN",lambda r:r["atoms"][0].update(lo=bits(-2.0)))
bad("R09_zero_mass","COUNT_MASS",lambda r:r["atoms"][0].update(count=0))
bad("R10_large_mass","COUNT_MASS",lambda r:r["atoms"][0].update(count=1000000001))
bad("R11_support","FULL_SUPPORT_UNPROVEN",lambda r:r.update(beta=bits(2.0)))
bad("R12_empty_atoms","ATOM_COUNT",lambda r:r.update(atoms=[]))
bad("R13_seventeen","ATOM_COUNT",lambda r:r.update(atoms=[dict(r["atoms"][0]) for _ in range(17)]))
bad("R14_boundary_uncertain","FULL_SUPPORT_UNPROVEN",
    lambda r:r.update(lower=bits(math.nextafter(-2.0,math.inf)),upper=bits(0.0)))

lines=["HEPTA_CASH_GPLUS_V1 "+str(len(cases))]
for row in cases:
    keys=["h","beta","lower","upper","fee_lo","fee_hi"]
    lines.append("CASE "+row["id"]+" "+str(len(row["atoms"]))+" "+" ".join(row[k] for k in keys))
    for atom in row["atoms"]:
        lines.append("ATOM "+str(atom["count"])+" "+atom["lo"]+" "+atom["hi"])
wire=("\n".join(lines)+"\n").encode("ascii")
assert len(wire)<=65536
plan={"schema":"hepta-native-cash-gplus-cases-v1","cases":cases,
      "counts":{"positive":29,"negative":15},
      "native_scope":"Exact dyadic intervals after recorded rational outward conversion",
      "rounding_unresolved_case":"R14 is real-valid but conservatively not admitted by the native guard",
      "input":{"bytes":len(wire),"sha256":hashlib.sha256(wire).hexdigest()},
      "origin_shift":["5","4"],"native_actual":None}
for name,raw in [("INPUT.txt",wire),("CASES.json",(json.dumps(plan,sort_keys=True,indent=2)+"\n").encode())]:
    p=ROOT/name
    with p.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==raw
print(json.dumps({"passed":True,"cases":len(cases),"positive":29,"negative":15,
                  "input_bytes":len(wire),"input_sha256":plan["input"]["sha256"],
                  "mathematical_producer_calls":0}))
