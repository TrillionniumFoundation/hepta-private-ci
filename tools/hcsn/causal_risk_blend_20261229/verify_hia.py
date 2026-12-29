"""Native paired Q24 heads and boundary checks. No labels reach HIA."""
import argparse
import ctypes
import json
from pathlib import Path
import struct
import tempfile
import numpy as np
import compare_heads as c
from compare_heads import Q, ROOT, need, sha


class Kernel(c.old_guard.Native):
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        raw = (ROOT/"blend.hepta").read_bytes()
        dest = Path(directory)/"blend.so"
        built = build_core(assemble_program(raw), dest, kind="shared", backend="native",
                           foreign_buffer_exports=(("blend", 1<<20),))
        need(built["ok"] and built["artifact_sha256"] == sha(dest.read_bytes()), "build")
        self.info = {k:built[k] for k in ("core_sha256", "implementation_sha256", "artifact_sha256",
                                          "target", "artifact_bytes", "machine_text_bytes")}
        self.info["source_sha256"] = sha(raw)
        self.lib = ctypes.CDLL(str(dest.resolve()))
        self.func = self.lib.blend
        self.func.restype = ctypes.c_uint64
        self.func.argtypes = (ctypes.c_void_p, ctypes.c_uint64)*2
        self.calls = self.lanes = self.bad = 0

    def pair(self, parent, auxiliary, cost, full):
        need(parent.shape == auxiliary.shape and parent.ndim == 1 and
             parent.dtype == auxiliary.dtype == np.dtype("i8"), "matched Q24 lanes")
        need(0 < len(parent) < 65536 and type(full) is bool and cost in (1,5), "profile")
        need(np.all((0 <= parent) & (parent <= Q) & (0 <= auxiliary) & (auxiliary <= Q)), "domain")
        words = np.column_stack((parent, auxiliary)).astype("<u8")
        packet = struct.pack("<QQ",cost,2 if full else 1)+words.tobytes()
        result = self.raw(packet, words.nbytes).reshape(-1,2).astype("i8")
        expected = c.blend(parent, auxiliary, "q24", full)
        need(np.array_equal(result[:,0],expected), "proposed score")
        need(np.array_equal(result[:,1],c.project(parent, expected, "q24", cost)), "projection")
        return result


def negatives(k):
    pack = lambda *x: struct.pack(f"<{len(x)}Q", *x)
    bad = [
        (pack(2,1,0,1),16),
        (pack(1,0,0,1),16),
        (pack(5,3,0,1),16),
        (pack(5,1,Q+1,1),16),
        (pack(5,2,0,Q+1),16),
        (pack(5,1,0),8),
        (pack(1,1,0,0),8),
        (pack(1,1,0,0),32),
        (pack(5,1,0,1,0,(1<<64)-1),32),
        (pack(1,1,1,2)[:-1],15)]
    for packet, n in bad:
        k.raw(packet,n,True)
    for cost in (1,5):
        upper, lower = c.bounds(cost,"q24")
        keys = sorted({0,1,Q-1,Q,*range(upper-2,lower+3)})
        pairs = np.array([(x,y) for x in keys for y in keys],dtype="i8")
        for full in (False,True):
            k.pair(pairs[:,0],pairs[:,1],cost,full)


def evaluate():
    records, rows, _ = c.sources()
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        kernel = Kernel(tmp)
        negatives(kernel)
        before, checked = kernel.calls, kernel.lanes//2
        saved = {}
        for tag in ("short","long"):
            cost, spans, y, _ = records[tag,"0.1B"]
            sides = c.experts(rows[tag],tag)
            results = {}
            saved[tag] = results
            for name in c.WIDTH:
                parent = records[tag,name][3] if (tag,name) in records else c.supplement(name)
                p = c.encode(parent,"q24")
                summary = {}
                results[name] = summary
                for method, auxiliary in sides.items():
                    aux = c.encode(auxiliary,"q24")
                    for full in [False,True]:
                        label = method+("_full" if full else "_half")
                        paired = kernel.pair(p,aux,cost,full)
                        metric = c.audit(p/Q,paired[:,1]/Q,y,spans,cost)
                        need(metric["alarm_flips"] == 0, "alert invariant")
                        summary[label] = dict(pair_sha256=sha(paired.astype("<i8").tobytes()),
                            projections=int((paired[:,0] != paired[:,1]).sum()),
                            **{key:metric[key] for key in ["brier","alarm_flips","fp","fn"]})
        return dict(compiler=kernel.info, authority="DENY_ALL", profile="Q24, ties up",
                    rejected_frames=kernel.bad, boundary_calls=before, boundary_pairs=checked,
                    recorded_calls=kernel.calls-before, recorded_pairs=kernel.lanes//2-checked,
                    integer_disagreements=0, results=saved)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--create",action="store_true")
    ap.add_argument("--edges",action="store_true")
    args = ap.parse_args()
    if args.edges:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            engine=Kernel(tmp)
            negatives(engine)
            print("Rejected",engine.bad,"pairs",engine.lanes//2)
    else:
        doc = evaluate()
        dest = ROOT/"NATIVE.json"
        if args.create:
            with dest.open("x") as f:
                print(json.dumps(doc,indent=2,allow_nan=False),file=f)
        need(doc == json.loads(dest.read_bytes()), "native evidence")
        print({k:v for k,v in doc.items() if k!="results"})
