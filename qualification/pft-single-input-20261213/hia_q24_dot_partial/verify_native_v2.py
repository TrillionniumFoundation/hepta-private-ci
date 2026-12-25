"""Frozen finite native execution. Only serialization/oracles run in Python."""
from pathlib import Path
import argparse
import base64
import ctypes
import gzip
import hashlib
import json
import platform
import struct
import time

Q = 1 << 24
BOUND = 8 * Q
PAD = 16


def sha(data):
    return hashlib.sha256(data).hexdigest()


def emit(value):
    print(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)


def pack(values):
    return struct.pack("<" + "q"*len(values), *values)


class Harness:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.dot = self.library.q24_dot_partial
        self.dot.argtypes = [ctypes.c_void_p, ctypes.c_uint64]*3 + [ctypes.c_uint64]
        self.dot.restype = ctypes.c_uint64
        self.finalize = self.library.finalize_bounded_wide
        self.finalize.argtypes = [ctypes.c_int64]*3
        self.finalize.restype = ctypes.c_int64
        self.rows = []

    @staticmethod
    def allocation(payload, left, right):
        before = bytes([left])*PAD + payload + bytes([right])*PAD
        value = ctypes.create_string_buffer(before, len(before))
        return value, ctypes.addressof(value)+PAD, before

    def invoke(self, name, x, w, n, *, expected=None, expected_status=(0,0),
               overrides=None, readonly_alias=False, zero_null=False):
        overrides = {} if overrides is None else dict(overrides)
        xb, xp, xbefore = self.allocation(pack(x), 0x51, 0x52)
        wb, wp, wbefore = self.allocation(pack(w), 0x61, 0x62)
        ob, outp, obefore = self.allocation(bytes([0xa5])*8, 0x71, 0x72)
        xlen, wlen, olen = len(x)*8, len(w)*8, 8
        if readonly_alias:
            if x != w:
                raise ValueError("Read-only alias control requires identical values")
            wp = xp
        if zero_null:
            if x or w or n:
                raise ValueError("Zero-null control only applies to empty inputs")
            xp = wp = 0
        pointers = {"x": xp, "w": wp, "o": outp}
        lengths = {"x": xlen, "w": wlen, "o": olen}
        for key, value in overrides.items():
            if key.endswith("len"):
                lengths[key[0]] = value
            elif key.endswith("ptr"):
                pointers[key[0]] = value
            elif key == "output_alias":
                pointers["o"] = pointers[value]
            else:
                raise ValueError("Unknown override")
        started = time.perf_counter_ns()
        returned = int(self.dot(pointers["x"], lengths["x"], pointers["w"], lengths["w"],
                                pointers["o"], lengths["o"], n))
        elapsed = time.perf_counter_ns()-started
        status = (returned >> 32, returned & ((1 << 32)-1))
        xafter, wafter, oafter = bytes(xb), bytes(wb), bytes(ob)
        actual = struct.unpack("<q", oafter[PAD:PAD+8])[0] if status == (0,0) else None
        unchanged_inputs = xafter == xbefore and wafter == wbefore
        canaries = oafter[:PAD] == obefore[:PAD] and oafter[-PAD:] == obefore[-PAD:]
        output_contract = canaries if status == (0,0) else oafter == obefore
        passed = status == expected_status and unchanged_inputs and output_contract
        if expected_status == (0,0):
            passed = passed and actual == expected
        row = {"kind": "dot", "id": name, "n": str(n), "lengths": lengths,
               "raw_return": str(returned), "abi_status": status[0], "core_status": status[1],
               "expected_status": list(expected_status), "actual": None if actual is None else str(actual),
               "expected": None if expected is None else str(expected), "ctypes_call_ns": elapsed,
               "input_bytes_unchanged": unchanged_inputs, "output_canaries_unchanged": canaries,
               "output_contract": output_contract, "output_before_hex": obefore.hex(),
               "output_after_hex": oafter.hex(), "x_before_sha256": sha(xbefore),
               "x_after_sha256": sha(xafter), "w_before_sha256": sha(wbefore),
               "w_after_sha256": sha(wafter), "readonly_alias": readonly_alias,
               "zero_null": zero_null, "passed": bool(passed)}
        if not unchanged_inputs:
            row["changed_x_base64"] = base64.b64encode(xafter).decode()
            row["changed_w_base64"] = base64.b64encode(wafter).decode()
        self.rows.append(row)
        emit(row)
        return actual

    def finish_value(self, name, left, right, bias, expected):
        started = time.perf_counter_ns()
        actual = int(self.finalize(left, right, bias))
        elapsed = time.perf_counter_ns()-started
        row = {"kind": "finalize", "id": name, "arguments": list(map(str,(left,right,bias))),
               "actual": str(actual), "expected": str(expected), "passed": actual == expected,
               "ctypes_call_ns": elapsed}
        self.rows.append(row)
        emit(row)


def controls(h):
    zero = [0]*256
    h.invoke("core_n_257", [], [], 257, expected_status=(0,1))
    h.invoke("core_n_usize_max", [], [], (1 << 64)-1, expected_status=(0,1))
    h.invoke("core_x_short", zero, zero, 256, overrides={"xlen": 2047}, expected_status=(0,2))
    h.invoke("core_w_short", zero, zero, 256, overrides={"wlen": 2047}, expected_status=(0,2))
    h.invoke("core_output_short", zero, zero, 256, overrides={"olen": 7}, expected_status=(0,2))
    h.invoke("core_output_long", zero, zero, 256, overrides={"olen": 9}, expected_status=(0,2))
    for vector in ("x", "w"):
        for position in (0,255):
            for sign in (-1,1):
                x, w = zero.copy(), zero.copy()
                (x if vector == "x" else w)[position] = sign*(BOUND+1)
                h.invoke(f"core_value_{vector}_{position}_{sign}", x,w,256, expected_status=(0,3))
    for vector in ("x", "w", "o"):
        h.invoke("abi_extent_"+vector, zero, zero, 256,
                 overrides={vector+"len":2049}, expected_status=(1,0))
        h.invoke("abi_null_"+vector, [0], [0], 1,
                 overrides={vector+"ptr":0}, expected_status=(2,0))
        h.invoke("abi_address_"+vector, [0], [0], 1,
                 overrides={vector+"ptr":(1 << 64)-1}, expected_status=(3,0))
    for vector in ("x","w"):
        h.invoke("abi_alias_output_"+vector, [0], [0], 1,
                 overrides={"output_alias":vector}, expected_status=(4,0))
    alias_values = [BOUND,-BOUND,17,-3]
    h.invoke("valid_readonly_alias", alias_values,alias_values,4,
             readonly_alias=True, expected=sum(v*v for v in alias_values))
    h.invoke("valid_zero_null", [],[],0,zero_null=True,expected=0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    root, run = Path(args.root), Path(args.run)
    freeze = json.loads((root/"freeze_v2.json").read_text())
    for name, spec in freeze["files"].items():
        raw = (root/name).read_bytes()
        if sha(raw) != spec["sha256"] or len(raw) != spec["bytes"]:
            raise ValueError("Frozen input changed: "+name)
    build = json.loads((run/"build.json").read_text())
    library = run/"q24_dot.so"
    if sha(library.read_bytes()) != build["artifact_sha256"]:
        raise ValueError("Native bytes differ from actual build")
    if build["foreign_buffer_exports"] != [["q24_dot_partial",2048]]:
        raise ValueError("Different borrowed manifest")
    started = time.perf_counter_ns()
    h = Harness(library)
    data = {name:json.loads((root/"fixtures"/(name+".json")).read_text())
            for name in ("gate","start","next0","next1","start_alt")}
    archived = json.loads((root/"archived_cases.json").read_text())
    for row in archived:
        d = data[row["fixture"]]
        x = d["cases"][row["case_index"]]["features"]
        w = d["weights"][row["row"]*512:(row["row"]+1)*512]
        name = f'{row["fixture"]}_{row["case_index"]}_{row["row"]}'
        values = []
        for side,start in enumerate((0,256)):
            values.append(h.invoke(name+"_"+str(side), x[start:start+256],w[start:start+256],256,
                                   expected=int(row["raw_partials"][side])))
        if any(v is None for v in values):
            raise ValueError("No valid native partial for finalization")
        h.finish_value(name,values[0],values[1],row["bias"],int(row["score"]))
    for row in json.loads(gzip.decompress((root/"synthetic_cases.json.gz").read_bytes())):
        independent = sum(int(x)*int(w) for x,w in zip(row["x"],row["w"]))
        if independent != int(row["expected"]):
            raise ValueError("Synthetic oracle changed")
        h.invoke(row["id"],row["x"],row["w"],row["n"],expected=independent)
    controls(h)
    big = 1 << 62
    corners = [(big,big,BOUND),(-big,-big,-BOUND),(big,-big,0),
               (-1,-1,0),(Q-1,1,0),(-Q+1,-1,0)]
    for index,(left,right,bias) in enumerate(corners):
        numerator = left+right+bias*Q
        oracle = (1 if numerator>=0 else -1)*(abs(numerator)//Q)
        h.finish_value("wide_corner_"+str(index),left,right,bias,oracle)
    counts = {"dot":sum(r["kind"]=="dot" for r in h.rows),
              "finalize":sum(r["kind"]=="finalize" for r in h.rows),
              "core_refusals":sum(r["kind"]=="dot" and r["expected_status"][0]==0 and r["expected_status"][1]!=0 for r in h.rows),
              "abi_refusals":sum(r["kind"]=="dot" and r["expected_status"][0]!=0 for r in h.rows)}
    expected_counts = {"dot":733,"finalize":306,"core_refusals":14,"abi_refusals":11}
    result = {"kind":"summary", "schema":"pft-hia-q24-dot-native-v1",
              "counts":counts, "expected_counts":expected_counts, "case_count":len(h.rows),
              "passed_count":sum(r["passed"] for r in h.rows),
              "all_passed":counts==expected_counts and all(r["passed"] for r in h.rows),
              "native_sha256":build["artifact_sha256"], "core_sha256":build["core_sha256"],
              "implementation_sha256":build["implementation_sha256"],
              "freeze_sha256":sha((root/"freeze_v2.json").read_bytes()),
              "ctypes_call_ns_total":sum(r["ctypes_call_ns"] for r in h.rows),
              "verification_wall_ns":time.perf_counter_ns()-started,
              "timing_scope":"ctypes calls include FFI overhead; wall also includes serialization, Python oracles and streamed evidence",
              "platform":platform.platform(), "new_two_host_execution":False,
              "new_model_forward":False, "production_owner_changed":False,
              "complete_training_or_speedup_claim":False}
    emit(result)
    return 0 if result["all_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
