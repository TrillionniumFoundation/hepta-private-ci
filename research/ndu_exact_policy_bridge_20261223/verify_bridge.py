"""Fixed functional checks of the exact integer policy bridge; no model or RNG."""
from __future__ import annotations
import hashlib, json, os, platform, struct, sys
from fractions import Fraction
from math import lcm
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()

def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: verify_bridge.py NEW_OUTPUT_DIRECTORY")
    here = Path(__file__).resolve().parent
    manifest_bytes = (here/"SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    before = {}
    for name, expected in manifest["files"].items():
        b = (here/name).read_bytes()
        observed = {"bytes":len(b), "sha256":sha(b)}
        if observed != expected:
            raise ValueError("source mismatch: "+name)
        before[name] = observed
    from exact_policy_bridge import exact_law, count16, count16_action, direct_action, mixture_intervals, hia_u32_law
    output = Path(sys.argv[1])
    if output.exists() or output.resolve() != output:
        raise ValueError("new absolute output required")
    os.umask(0o077)
    output.mkdir(mode=0o700, parents=True)
    raw_cases = [
        ("uniform_02_words", struct.pack("<5I", *([0x3E4CCCCD]*5))),
        ("all_minimum", struct.pack("<5I", *([0x37800000]*5))),
        ("all_maximum", struct.pack("<5I", *([0x3F800000]*5))),
        ("unequal_five", struct.pack("<5f", 0.10,0.15,0.20,0.25,0.30)),
        ("small_stop_lead", struct.pack("<5f", 0.198,0.199,0.20,0.199,0.204)),
        ("exact_count16_reduction", struct.pack("<5f", 0.75,0.5,0.5,0.5,0.5)),
    ]
    for k in range(5):
        raw_cases.append(("one_large_"+str(k), struct.pack("<5I", *[0x3F800000 if j==k else 0x37800000 for j in range(5)])))
    raw_cases.append(("profile_spanning_coprime", struct.pack("<5I",0x3F800000,0x37800001,0x3E4CCCCD,0x3E99999A,0x3ECCCCCD)))
    rows = []; boundary_count = 0; action_checks = 0; capacity_rejections = []; hia_compatible = 0
    for name, raw in raw_cases:
        original = tuple(Fraction(x) for x in struct.unpack("<5f",raw))
        expected = tuple(Fraction(1,16)+Fraction(11,16)*x/sum(original) for x in original)
        masses, denominator = exact_law(raw)
        if tuple(Fraction(n,denominator) for n in masses) != expected:
            raise AssertionError("independent F32/Fraction law")
        try:
            hia_masses, hia_denominator = hia_u32_law(raw)
        except ValueError:
            if name != "profile_spanning_coprime":
                raise
            capacity_rejections.append("hia_capacity:"+name)
            hia_law = None
        else:
            if name == "profile_spanning_coprime":
                raise AssertionError("missing HIA capacity rejection")
            if not 16 <= hia_denominator <= (1<<32)-16 or hia_denominator % 16:
                raise AssertionError("HIA denominator profile")
            if tuple(Fraction(n,hia_denominator) for n in hia_masses) != expected:
                raise AssertionError("exact reduced HIA law")
            if not all(hia_denominator//16 <= n <= 3*hia_denominator//4 for n in hia_masses):
                raise AssertionError("HIA count profile")
            if hia_denominator != lcm(16, *(p.denominator for p in expected)):
                raise AssertionError("minimum exact multiple-of-16 denominator")
            if name == "exact_count16_reduction" and (hia_masses,hia_denominator) != ((4,3,3,3,3),16):
                raise AssertionError("hand-derived second-gcd case")
            hia_compatible += 1
            hia_law = {"masses":list(hia_masses),"denominator":hia_denominator}
        total, intervals = mixture_intervals(raw)
        if denominator != 16*total or intervals[0][0] != 0 or intervals[-1][1] != total:
            raise AssertionError("mixture support")
        if any(a[1] != b[0] for a,b in zip(intervals,intervals[1:])):
            raise AssertionError("mixture partition")
        integrated = [Fraction(0) for _ in range(5)]
        for lo,hi,counts in intervals:
            for u in sorted({lo,hi-1,(lo+hi-1)//2}):
                if count16(raw,u) != counts:
                    raise AssertionError("count boundary")
                hist = [0]*5
                for v in range(16):
                    c,a = count16_action(raw,u,v)
                    if c != counts or not 0 <= a < 5:
                        raise AssertionError("count action")
                    hist[a] += 1
                    action_checks += 1
                if tuple(hist) != counts:
                    raise AssertionError("sixteen-ticket action histogram")
                boundary_count += 1
            for a,n in enumerate(counts):
                integrated[a] += Fraction(hi-lo,total)*Fraction(n,16)
        if tuple(integrated) != expected:
            raise AssertionError("exact mixture marginal")
        prefix = 0
        for a,n in enumerate(masses):
            for w in sorted({prefix, prefix+n-1}):
                if direct_action(raw,w) != a:
                    raise AssertionError("direct boundary")
            prefix += n
        rows.append({"name":name, "raw_f32_le_hex":raw.hex(), "direct_masses":list(masses),
                     "direct_denominator":denominator, "rounding_denominator":total, "hia_u32_law":hia_law,
                     "mixture_intervals":[{"lo":lo,"hi":hi,"counts":list(c)} for lo,hi,c in intervals],
                     "expected_probabilities":[[str(x.numerator),str(x.denominator)] for x in expected]})
    good = raw_cases[0][1]
    invalid = [
        ("short",good[:-1]),("long",good+b"\0"),("bytearray",bytearray(good))
    ]
    for name,w in [("zero",0),("negative_zero",0x80000000),("negative",0xBF000000),
                   ("positive_inf",0x7F800000),("negative_inf",0xFF800000),("nan",0x7FC00001),
                   ("below_minimum",0x377FFFFF),("above_maximum",0x3F800001)]:
        invalid.append((name,struct.pack("<5I",w,*([0x3E4CCCCD]*4))))
    rejected=list(capacity_rejections)
    for name,raw in invalid:
        try: exact_law(raw)
        except ValueError: rejected.append(name)
        else: raise AssertionError("accepted invalid: "+name)
    total,_ = mixture_intervals(good)
    _,den = exact_law(good)
    invalid_calls = [
        ("round_negative",lambda:count16(good,-1)),("round_upper",lambda:count16(good,total)),
        ("round_bool",lambda:count16(good,True)),("action_negative",lambda:count16_action(good,0,-1)),
        ("action_upper",lambda:count16_action(good,0,16)),("action_bool",lambda:count16_action(good,0,False)),
        ("direct_negative",lambda:direct_action(good,-1)),("direct_upper",lambda:direct_action(good,den)),
        ("direct_bool",lambda:direct_action(good,True))
    ]
    for name,fn in invalid_calls:
        try: fn()
        except ValueError: rejected.append(name)
        else: raise AssertionError("accepted invalid: "+name)
    after = {}
    for name in before:
        b=(here/name).read_bytes();after[name]={"bytes":len(b),"sha256":sha(b)}
    if after != before or (here/"SOURCE_MANIFEST.json").read_bytes()!=manifest_bytes:
        raise AssertionError("source changed")
    result={"schema":"exact-policy-bridge-functional-checks-v1","passed":True,
            "valid_cases":len(rows),"expected_rejections":len(rejected),"rejections":rejected,
            "rounding_boundary_points":boundary_count,"count16_action_checks":action_checks,
            "exact_Fraction_marginals":True,"random_samples":0,"model_calls":0,"optimizer_calls":0,
            "HIA_native_execution":False,"hia_u32_compatible_cases":hia_compatible,
            "hia_u32_capacity_rejections":capacity_rejections,"complete_F32_domain_exhaustively_tested":False,
            "source_manifest_sha256":sha(manifest_bytes),"source_before_after":before,
            "python":platform.python_version(),"rows":rows}
    b=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    with (output/"RESULT.json").open("xb") as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    if (output/"RESULT.json").read_bytes()!=b:
        raise AssertionError("result readback")
    print(json.dumps({"passed":True,"bytes":len(b),"sha256":sha(b),"valid_cases":len(rows),
                      "expected_rejections":len(rejected),"random_samples":0,"model_calls":0},sort_keys=True))

if __name__ == "__main__": main()
