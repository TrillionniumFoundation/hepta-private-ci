"""Bounded real HIA native qualification; no model or panel data are used."""
import argparse
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import struct
import subprocess
import sys
import time
import traceback

COMPILER_COMMIT = "5d680b82367d77337b17fabf0f61dec6d2edb057"
MAX_DISTANCE2 = 549739036800

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def qualify(call):
    count = 0
    categories = {}
    def check(q, c, radius, category):
        nonlocal count
        assert len(q) == len(c) == 128
        assert type(radius) is int and -(1 << 63) <= radius < (1 << 63)
        assert all(type(x) is int and -32768 <= x <= 32767 for x in q+c)
        qb, cb = struct.pack("<128h", *q), struct.pack("<128h", *c)
        qa = ctypes.create_string_buffer(b"Q"+qb+b"q")
        ca = ctypes.create_string_buffer(b"C"+cb+b"c")
        value = int(call(ctypes.addressof(qa)+1, 256, ctypes.addressof(ca)+1, 256, radius))
        distance = sum((x-y)**2 for x,y in zip(q,c))
        expected = 2 if radius < 0 else int(distance < radius)
        if value != expected:
            raise AssertionError(dict(category=category, distance=distance,
                                      radius=radius, expected=expected, actual=value))
        assert qa.raw[:-1] == b"Q"+qb+b"q"
        assert ca.raw[:-1] == b"C"+cb+b"c"
        count += 1
        categories[category] = categories.get(category, 0)+1
    zero = [0]*128
    for q,c in ((zero,zero),([-32768]*128,[32767]*128),([32767]*128,[-32768]*128)):
        d = sum((x-y)**2 for x,y in zip(q,c))
        for radius in (-1,0,max(0,d-1),d,d+1,(1 << 63)-1):
            check(q,c,radius,"extreme_and_tie")
    for k in range(128):
        for value in (-32768,-1,1,32767):
            q = zero.copy()
            q[k] = value
            for radius in (value*value-1,value*value,value*value+1):
                check(q,zero,radius,"coordinate_and_signed_decode")
    rng = random.Random(20261221)
    for _ in range(256):
        q = [rng.randrange(-32768,32768) for _ in range(128)]
        c = [rng.randrange(-32768,32768) for _ in range(128)]
        d = sum((x-y)**2 for x,y in zip(q,c))
        for radius in (d-1,d,d+1,rng.randrange(MAX_DISTANCE2+1)):
            check(q,c,radius,"random_full_dimension")
    buf = ctypes.create_string_buffer(bytes(256))
    cases = [(None,0,None,0,0,2),(buf,255,buf,256,1,2),
             (buf,256,buf,255,1,2),(None,257,buf,256,1,1 << 32),
             (None,256,buf,256,1,2 << 32),(buf,256,buf,256,-1,2),
             (buf,256,buf,256,1,1)]
    for q,qn,c,cn,r,expected in cases:
        assert int(call(q,qn,c,cn,r)) == expected
    return dict(passed=True,native_oracle_comparisons=count,categories=categories,
                native_abi_boundary_checks=len(cases),
                native_computes_all_128_coordinate_differences=True,
                input_canaries_unchanged_on_all_oracle_calls=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    started = time.monotonic()
    receipt = dict(schema="pft.hia-gate128.qualification.v1",passed=False,
        compiler_commit=COMPILER_COMMIT,third_panel_reads=0,model_calls=0,
        performance_claim=False,installed_hia_runtime_replaced=False)
    try:
        head = subprocess.check_output(["git","rev-parse","HEAD"],cwd=args.compiler,text=True).strip()
        if head != COMPILER_COMMIT:
            raise ValueError("compiler commit mismatch")
        sys.path.insert(0,str(args.compiler))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import emit_program_machine,compile_program_machine
        source = (Path(__file__).resolve().parent/"gate128.hepta").read_bytes()
        program = assemble_program(source)
        image = emit_program_machine(program,foreign_buffer_exports=(("pft_gate128",256),))
        build = compile_program_machine(image,program=program,
            output=args.output/"gate128.so",linker="ld",timeout_seconds=30)
        (args.output/"BUILD_RECEIPT.private.json").write_text(json.dumps(build,indent=2,sort_keys=True)+"\n")
        raw = (args.output/"gate128.so").read_bytes()
        fd = os.memfd_create("pft-gate128",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
        assert os.write(fd,raw) == len(raw)
        fcntl.fcntl(fd,fcntl.F_ADD_SEALS,fcntl.F_SEAL_GROW|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_WRITE|fcntl.F_SEAL_SEAL)
        lib = ctypes.CDLL("/proc/self/fd/"+str(fd))
        call = lib.pft_gate128
        call.argtypes = [ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64,ctypes.c_int64]
        call.restype = ctypes.c_uint64
        receipt.update(qualify(call))
        receipt.update(source_sha256=sha(source),qualifier_sha256=sha(Path(__file__).read_bytes()),
            artifact_sha256=sha(raw),artifact_bytes=len(raw),core_sha256=build.get("core_sha256"),
            machine_profile=image.profile,exported_functions=list(image.exports),
            build_claims=build["claims"],native_execution_qualified=True,
            max_distance_squared=MAX_DISTANCE2,python=sys.version,platform=platform.platform())
    except BaseException as error:
        receipt.update(error_type=type(error).__name__,error=str(error))
        (args.output/"FAILURE.txt").write_text(traceback.format_exc())
    receipt["wall_seconds"] = time.monotonic()-started
    (args.output/"QUALIFICATION.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print(json.dumps(receipt,sort_keys=True))
    if not receipt["passed"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
