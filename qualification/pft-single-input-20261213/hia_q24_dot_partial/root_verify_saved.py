"""Reconstruct saved HIA Q24 observations with unbounded integers. Never loads the ELF."""
from pathlib import Path
import collections, gzip, hashlib, json, struct

ROOT = Path(__file__).resolve().parent
ORIG = ROOT / "evidence/native_v2/original"
Q = 1 << 24
LIMIT = 8 * Q
def sha(b): return hashlib.sha256(b).hexdigest()
def read(p): return json.loads(p.read_text())
def toward_zero(n): return (1 if n >= 0 else -1) * (abs(n) // Q)
def packed(v): return struct.pack("<" + "q" * len(v), *v)
def padded(v, first, last): return bytes([first])*16 + packed(v) + bytes([last])*16

manifest = read(ORIG / "EVIDENCE_MANIFEST.json")
for name, f in manifest["files"].items():
    raw = (ORIG / name).read_bytes()
    assert len(raw) == f["bytes"] and sha(raw) == f["sha256"], name
freeze = read(ROOT / "freeze_v2.json")
for name, f in freeze["files"].items():
    raw = (ROOT / name).read_bytes()
    assert len(raw) == f["bytes"] and sha(raw) == f["sha256"], name

build = read(ORIG / "execution/build.json")
summary = read(ORIG / "execution/summary.json")
assert build["artifact_sha256"] == sha((ORIG / "execution/q24_dot.so").read_bytes())
assert build["object_sha256"] == sha((ORIG / "execution/q24_dot.o").read_bytes())
assert build["core_sha256"] == sha((ORIG / "execution/canonical_core.json").read_bytes())
assert build["raw_core_sha256"] == sha((ROOT / "core.json").read_bytes())
assert summary["implementation_before"] == summary["implementation_after"] == build["implementation_sha256"]
assert build["foreign_buffer_exports"] == [["q24_dot_partial", 2048]]
assert build["binary_inventory"]["unresolved_imports"] == ["abort"]

normal = {}
finals = {}
fixtures = {}
for name in ("gate", "start", "next0", "next1", "start_alt"):
    fixtures[name] = read(ROOT / "fixtures" / (name + ".json"))
for case in read(ROOT / "archived_cases.json"):
    d = fixtures[case["fixture"]]
    x = d["cases"][case["case_index"]]["features"]
    w = d["weights"][512*case["row"]:512*(case["row"]+1)]
    assert len(x) == len(w) == 512
    stem = f'{case["fixture"]}_{case["case_index"]}_{case["row"]}'
    partials = []
    for side in (0, 1):
        a, b = x[256*side:256*(side+1)], w[256*side:256*(side+1)]
        val = sum(u*v for u, v in zip(a, b))
        assert val == int(case["raw_partials"][side])
        normal[stem + "_" + str(side)] = (a, b, val)
        partials.append(val)
    rows = d["actions"] + 2
    assert d["cols"] == 512 and len(d["weights"]) == rows*513
    bias = d["weights"][rows*512 + case["row"]]
    assert bias == case["bias"]
    value = toward_zero(sum(partials) + bias*Q)
    assert value == int(case["score"])
    external_score = d["cases"][case["case_index"]]["expected"][case["row"]] if case["row"] < d["actions"] else 0
    assert value == external_score
    finals[stem] = (partials[0], partials[1], bias, value)
for c in json.loads(gzip.decompress((ROOT / "synthetic_cases.json.gz").read_bytes())):
    assert len(c["x"]) == len(c["w"]) == c["n"]
    val = sum(u*v for u, v in zip(c["x"], c["w"]))
    assert val == int(c["expected"])
    normal[c["id"]] = (c["x"], c["w"], val)
normal["valid_readonly_alias"] = ([LIMIT, -LIMIT, 17, -3], [LIMIT, -LIMIT, 17, -3], 2*LIMIT*LIMIT + 17*17 + 9)
normal["valid_zero_null"] = ([], [], 0)

reject = {}
z = [0]*256
reject["core_n_257"] = ([], [], 257, (0, 1), {"x":0,"w":0,"o":8})
reject["core_n_usize_max"] = ([], [], (1<<64)-1, (0, 1), {"x":0,"w":0,"o":8})
for vec in ("x", "w"):
    lengths = {"x":2048,"w":2048,"o":8}; lengths[vec] = 2047
    reject["core_"+vec+"_short"] = (z.copy(), z.copy(), 256, (0, 2), lengths)
for label, n in (("short", 7), ("long", 9)):
    reject["core_output_"+label] = (z.copy(), z.copy(), 256, (0, 2), {"x":2048,"w":2048,"o":n})
for vec in ("x", "w"):
    for index in (0, 255):
        for sign in (-1, 1):
            a, b = z.copy(), z.copy()
            (a if vec == "x" else b)[index] = sign*(LIMIT+1)
            reject[f"core_value_{vec}_{index}_{sign}"] = (a,b,256,(0,3),{"x":2048,"w":2048,"o":8})
for vec in ("x", "w", "o"):
    lengths={"x":2048,"w":2048,"o":8};lengths[vec]=2049
    reject["abi_extent_"+vec]=(z.copy(),z.copy(),256,(1,0),lengths)
    reject["abi_null_"+vec]=([0],[0],1,(2,0),{"x":8,"w":8,"o":8})
    reject["abi_address_"+vec]=([0],[0],1,(3,0),{"x":8,"w":8,"o":8})
for vec in ("x","w"):
    reject["abi_alias_output_"+vec]=([0],[0],1,(4,0),{"x":8,"w":8,"o":8})
big=1<<62
for i,(a,b,c) in enumerate([(big,big,LIMIT),(-big,-big,-LIMIT),(big,-big,0),(-1,-1,0),(Q-1,1,0),(-Q+1,-1,0)]):
    finals["wide_corner_"+str(i)]=(a,b,c,toward_zero(a+b+c*Q))
assert len(normal)==708 and len(reject)==25 and len(finals)==306
assert not (set(normal)&set(reject))

raw=(ORIG/"execution/collected/native/stdout.bin").read_bytes()
rows=[json.loads(s) for s in raw.decode().splitlines()]
assert len(rows)==1040 and rows[-1]["kind"]=="summary"
reported=rows[-1]; observations=rows[:-1]
assert sha((ROOT / "freeze_v2.json").read_bytes()) == manifest["freeze_sha256"] == build["freeze_sha256"] == reported["freeze_sha256"]
assert reported["native_sha256"] == build["artifact_sha256"]
assert reported["core_sha256"] == build["core_sha256"]
assert reported["implementation_sha256"] == build["implementation_sha256"]
by_id={r["id"]:r for r in observations}
assert len(by_id)==1039 and set(by_id)==set(normal)|set(reject)|set(finals)
counts=collections.Counter()
timing=0
macs=0
for name,r in by_id.items():
    timing+=r["ctypes_call_ns"]
    assert type(r["ctypes_call_ns"]) is int and r["ctypes_call_ns"]>=0
    if name in finals:
        a,b,c,val=finals[name]
        assert r["kind"]=="finalize" and list(map(int,r["arguments"]))==[a,b,c]
        assert int(r["actual"])==int(r["expected"])==val and r["passed"] is True
        counts["finalize"]+=1
        continue
    if name in normal:
        a,b,val=normal[name];n=len(a);status=(0,0);lengths={"x":8*n,"w":8*n,"o":8}
        assert n<=256 and max(map(abs,a+b),default=0)<=LIMIT
        assert int(r["actual"])==int(r["expected"])==val
        assert abs(val)<=1<<62
        macs+=n;counts["dot_success"]+=1
    else:
        a,b,n,status,lengths=reject[name]
        assert r["actual"] is None and r["expected"] is None
        counts["abi_refusal" if status[0] else "core_refusal"]+=1
    assert r["kind"]=="dot" and int(r["n"])==n and r["lengths"]==lengths
    assert (r["abi_status"],r["core_status"])==status
    assert tuple(r["expected_status"])==status and int(r["raw_return"])==(status[0]<<32)|status[1]
    assert r["x_before_sha256"]==r["x_after_sha256"]==sha(padded(a,0x51,0x52))
    assert r["w_before_sha256"]==r["w_after_sha256"]==sha(padded(b,0x61,0x62))
    before=bytes([0x71])*16+bytes([0xa5])*8+bytes([0x72])*16
    after=bytes.fromhex(r["output_after_hex"])
    assert bytes.fromhex(r["output_before_hex"])==before
    if status==(0,0):
        assert after==before[:16]+struct.pack("<q",val)+before[-16:]
    else:
        assert after==before
    assert r["readonly_alias"]==(name=="valid_readonly_alias")
    assert r["zero_null"]==(name=="valid_zero_null")
    assert all(r[k] is True for k in ("input_bytes_unchanged","output_canaries_unchanged","output_contract","passed"))
assert counts=={"finalize":306,"dot_success":708,"abi_refusal":11,"core_refusal":14}
assert timing==reported["ctypes_call_ns_total"]
assert reported["case_count"]==reported["passed_count"]==len(observations)
assert summary["observed_native_case_count"]==len(observations)
assert summary["native_observation_complete"] is True and summary["malformed_output_lines"]==0
assert reported["all_passed"] is True and summary["all_passed"] is True

out={
"schema":"pft-hia-dot-root-independent-saved-evidence-verification-v1",
"source":"Unbounded integer arithmetic reconstructed from frozen fixtures and synthetic inputs; no harness imported and no shared library loaded.",
"manifest_original_files_verified":len(manifest["files"]),
"freeze_input_files_verified":len(freeze["files"]),
"call_counts":dict(counts),
"complete_observation_rows":len(observations),
"successful_dot_scalar_products_recomputed":macs,
"ctypes_call_ns_total":timing,
"native_stdout_sha256":sha(raw),
"native_sha256":build["artifact_sha256"],
"core_sha256":build["core_sha256"],
"implementation_sha256":build["implementation_sha256"],
"new_native_executions":0,"new_model_forwards":0,"new_distributed_runs":0,
"all_checks_passed":True,
"limitations":["Finite saved observations only; not whole-domain machine-code proof.","Caller-provided live allocation and exclusive mutable borrowing remain premises.","FFI time includes Python/ctypes overhead and is not a training speedup.","This original qualification ran on one host; two-host native execution is a separate future protocol."]
}
(ROOT/"root_saved_verification.json").write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
print(json.dumps(out,ensure_ascii=False))

