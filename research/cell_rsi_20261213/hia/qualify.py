"""Build real HIA/Rust probes and compare finite projected plasticity arithmetic.

Original Rust helpers are extracted byte-for-byte after whole-source identity
verification. This does not run the original owner or authorize parameter writes.
"""
import argparse
import ctypes
from fractions import Fraction
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import struct
import subprocess
import time

Q = 1 << 24
SUBJECT = "2675fd4f54a24996e68635f305cfc3ba18bcdca2aab3d183c6b21ec97bbfdb4e"
COMPILER = "b1c851a0896fa6071f800e1146c3c27d0c6cf85059e9a6281b46d42908a3f59f"
HERE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def frame(rows, lr=Q, cap=4 * Q, global_cap=4 * Q):
    return (struct.pack("<8Q", 1, len(rows), lr, cap, global_cap, 0, 111, 222)
            + b"".join(struct.pack("<3q", e, m, 333) for e, m in rows))


def exact(raw):
    """Independent rational oracle; round(Fraction) uses nearest ties-to-even."""
    version, n, lr, cap, global_cap, reserved, _, _ = struct.unpack_from("<8Q", raw)
    require(version == 1 and reserved == 0 and len(raw) == 64 + 24 * n, "reference frame")
    deltas, clips = [], 0
    for i in range(n):
        e, m, _ = struct.unpack_from("<3q", raw, 64 + 24 * i)
        first = round(Fraction(lr * m, Q))
        unbounded = round(Fraction(first * e, Q))
        bounded = max(-cap, min(cap, unbounded))
        deltas.append(bounded)
        clips += unbounded != bounded
    l1 = sum(abs(x) for x in deltas)
    if l1 > global_cap:
        deltas = [int(Fraction(x * global_cap, l1)) for x in deltas]
        clips += 1
    result = bytearray(raw)
    struct.pack_into("<2Q", result, 48, clips, l1)
    for i, delta in enumerate(deltas):
        struct.pack_into("<q", result, 80 + 24 * i, delta)
    require(sum(abs(x) for x in deltas) <= global_cap, "rational L1 bound")
    return bytes(result)


def cases():
    edges = [-4*Q, -Q-1, -Q, -3, -1, 0, 1, 3, Q, Q+1, 4*Q]
    mods = [-Q, -Q//2-1, -Q//2, -3, -1, 0, 1, 3, Q//2, Q//2+1, Q]
    rates = [0, 1, Q//2-1, Q//2, Q//2+1, Q-1, Q]
    for e, m, lr in itertools.product(edges, mods, rates):
        yield "scalar_edges_and_rounding", frame([(e, m)], lr)
    rng = random.Random(20261213)
    for n in [1, 2, 7, 64, 256]:
        for _ in range(250):
            rows = [(rng.randrange(-4*Q,4*Q+1), rng.randrange(-Q,Q+1)) for _ in range(n)]
            yield "seeded_batches", frame(rows, rng.randrange(Q+1), rng.randrange(1,4*Q+1), rng.randrange(1,4*Q+1))
        for lr, cap, glob in itertools.product([0, 1, Q], [1, Q, 4*Q], [1, Q, 4*Q]):
            yield "batch_extremes", frame([(4*Q*(-1 if i%2 else 1),Q) for i in range(n)],lr,cap,glob)
    for rows, lr, cap, glob in [([(Q+1,1)],Q//2,4*Q,4*Q),
                               ([(1,Q),(3,Q),(-1,Q),(-3,Q)],Q//2,4*Q,4*Q),
                               ([(-3,Q),(2,Q)],Q,4*Q,1)]:
        yield "nonfused_ties_and_signed_rescale", frame(rows,lr,cap,glob)


def invalid_cases():
    raw = frame([(Q,Q),(-Q,Q)])
    for length in [0, 1, 7, 8, 63, 64, 65, len(raw)-1]:
        yield "short_or_mismatched_length", raw[:length]
    yield "trailing_byte", raw+b"x"
    for off, values in [(0,[0,2]),(8,[0,257,2**64-1]),(16,[Q+1,2**64-1]),
                        (24,[0,4*Q+1,2**64-1]),(32,[0,4*Q+1,2**64-1]),(40,[1])]:
        for value in values:
            bad=bytearray(raw);struct.pack_into("<Q",bad,off,value)
            yield "invalid_header", bytes(bad)
    for i in [0,1]:
        for off, values in [(64,[-4*Q-1,4*Q+1,-2**63,2**63-1]),(72,[-Q-1,Q+1,-2**63,2**63-1])]:
            for value in values:
                bad=bytearray(raw);struct.pack_into("<q",bad,off+24*i,value)
                yield "invalid_projected_value", bytes(bad)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler",type=Path,required=True)
    parser.add_argument("--rustc",type=Path,required=True)
    parser.add_argument("--rust-subject",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    require(platform.system()=="Linux" and platform.machine()=="x86_64", "qualified target is Linux x86-64")
    output=args.output.resolve();output.mkdir(parents=True,exist_ok=False)
    bound={}
    for p in [args.compiler,args.rust_subject,HERE/"plasticity_q24.hepta",HERE/"oracle_wrapper.rs",Path(__file__).resolve()]:
        bound[p.resolve()]=p.read_bytes()
    require(sha(bound[args.compiler.resolve()])==COMPILER,"compiler SHA256 mismatch")
    original=bound[args.rust_subject.resolve()]
    require(sha(original)==SUBJECT,"original Rust subject SHA256 mismatch")
    text=original.decode();helpers=[]
    for name in ["mul_q24","round_q24","scale_toward_zero"]:
        start=text.index("fn "+name+"(");end=text.index("\n}\n",start)+3
        helpers.append(text[start:end])
    oracle=("const Q: i64 = 1 << 24;\n#[derive(Debug)] enum PlasticityError { Arithmetic }\n"
            +'\n'.join(helpers)+'\n'+(HERE/"oracle_wrapper.rs").read_text())
    (output/"oracle.rs").write_text(oracle)
    report={"schema":"hepta.cell.q24-plasticity-native.v1","status":"BUILDING","subject_commit":"e76b324a27d8fdb4a3aeddbf2794123c860c48d5",
            "original_rust_sha256":SUBJECT,"compiler_sha256":COMPILER,"commands":[],"claims":{"native_numeric_execution":False,"whole_owner_equivalence":False,"production_adoption":False,"training_speedup":False,"RSI":False}}
    report["inputs"]={p.name:{"bytes":len(raw),"sha256":sha(raw)} for p,raw in bound.items()}
    report["platform"]={"system":platform.system(),"machine":platform.machine(),"python":platform.python_version()}
    def save(): (output/"RESULT.json").write_text(json.dumps(report,indent=2)+"\n")
    def run(command, label, data=None):
        start=time.perf_counter();p=subprocess.run(command,input=data,capture_output=True,timeout=60)
        (output/(label+".stdout")).write_bytes(p.stdout);(output/(label+".stderr")).write_bytes(p.stderr)
        report["commands"].append({"label":label,"exit":p.returncode,"wall_seconds":time.perf_counter()-start,"stdout_sha256":sha(p.stdout),"stderr_sha256":sha(p.stderr)})
        save();require(p.returncode==0,"failed command "+label);return p.stdout
    try:
        report["rustc_version"]=run([str(args.rustc),"--version"],"rustc-version").decode().strip()
        obj=run([str(args.compiler)],"hia-compile",(HERE/"plasticity_q24.hepta").read_bytes());(output/"plasticity.o").write_bytes(obj)
        run(["ld","-shared","-z","noexecstack","-Bsymbolic","-o",str(output/"hia.so"),str(output/"plasticity.o")],"hia-probe-link")
        run([str(args.rustc),"--edition=2021","--crate-type=cdylib","-C","opt-level=3","-C","panic=abort",str(output/"oracle.rs"),"-o",str(output/"rust.so")],"rust-oracle-build")
        native={}
        for name in ["hia","rust"]:
            lib=ctypes.CDLL(str(output/(name+".so")));fn=lib.plasticity_step
            fn.argtypes=[ctypes.POINTER(ctypes.c_uint64),ctypes.POINTER(ctypes.c_uint64)];fn.restype=None
            native[name]=(lib,fn)
        def invoke(name,raw):
            b=ctypes.create_string_buffer(raw,max(1,len(raw)));slots=(ctypes.c_uint64*2)(ctypes.addressof(b),len(raw));result=(ctypes.c_uint64*2)()
            native[name][1](slots,result);return result[0],b.raw[:len(raw)]
        counts={};records=[];start=time.perf_counter()
        for category,raw in cases():
            expected=exact(raw);h=invoke("hia",raw);r=invoke("rust",raw)
            require(h==r==(0,expected),"numeric mismatch "+category)
            counts[category]=counts.get(category,0)+1
            records.append(dict(category=category,input=raw.hex(),status=0,output=expected.hex()))
        controls=[]
        for row, (name, correct, wrong) in zip(records[-3:], [
                ("two_rounds_differ_from_fused_rounding", [0], [1]),
                ("signed_ties_even_differs_from_truncation", [0,2,0,-2], [0,1,0,-1]),
                ("global_truncation_differs_from_floor", [0,0], [-1,0])]):
            actual=bytes.fromhex(row["output"])
            observed=[struct.unpack_from("<q",actual,80+24*i)[0] for i in range(len(correct))]
            require(observed==correct and observed!=wrong,"discrimination control failed: "+name)
            controls.append(dict(name=name,expected=correct,observed=observed,rejected_alternative=wrong))
        report["semantic_discrimination_controls"]=controls
        valid_count=len(records)
        for category,raw in invalid_cases():
            h=invoke("hia",raw);r=invoke("rust",raw)
            require(h==r==(1,raw),"rejection changed bytes or disagreed "+category)
            counts[category]=counts.get(category,0)+1
            records.append(dict(category=category,input=raw.hex(),status=1,output=raw.hex()))
        report.update(valid_cases=valid_count,invalid_cases=len(records)-valid_count,categories=counts,qualification_wall_seconds=time.perf_counter()-start)
        data=('\n'.join(json.dumps(row,separators=(',',':')) for row in records)+'\n').encode()
        (output/"CASES.jsonl.gz").write_bytes(gzip.compress(data,mtime=0));report["case_records_sha256"]=sha(data)
        timings=[]
        for n in [1,7,64,256]:
            raw=frame([(Q+i,(-1 if i%2 else 1)*(Q-i)) for i in range(n)],Q//2,Q,2*Q)
            for order in ["hia","rust","rust","hia"]:
                b=ctypes.create_string_buffer(raw,len(raw));slots=(ctypes.c_uint64*2)(ctypes.addressof(b),len(raw));result=(ctypes.c_uint64*2)();fn=native[order][1]
                for _ in range(5):fn(slots,result)
                start=time.perf_counter_ns()
                for _ in range(256):fn(slots,result)
                elapsed=time.perf_counter_ns()-start
                require((result[0],b.raw)==(0,exact(raw)),"benchmark result mismatch")
                timings.append(dict(groups=n,implementation=order,calls=256,call_loop_ns=elapsed))
        report.update(status="PASS_FINITE_NUMERIC_PARITY",timings=timings,ffi_scope="same two-pointer slot ABI; timings include Python ctypes loop and per-call Rust Vec allocation, exclude build and byte-buffer creation",source_files_unchanged=all(p.read_bytes()==raw for p,raw in bound.items()))
        report["claims"]["native_numeric_execution"]=True
        report["artifacts"]={p.name:{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in output.iterdir() if p.name!="RESULT.json"}
        require(report["source_files_unchanged"],"source changed during qualification")
        save();print(json.dumps({k:report[k] for k in ["status","valid_cases","invalid_cases","categories","qualification_wall_seconds"]}))
    except BaseException as e:
        report.update(status="FAILED",error=repr(e));save();raise


if __name__=="__main__":
    main()
