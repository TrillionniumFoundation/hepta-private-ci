"""Four-event local single-writer rehearsal. No authority, publication or Rust invocation.

Use a fresh temporary local directory for each run. Consecutive processes share
a two-operation committed history, not a live Agentd journal. Source and file
digests detect inconsistent inputs, not coordinated rollback or unauthorized writes.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"

import argparse
import ctypes as ct
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from native import Native
from protected import edit
from stem import Q, SIZES, Stem, check, digest

# Based on 1545bbdd:tools/hcsn/renewal_evidence_20261228/q24_gemv.hepta.
# The signed division of the full biased sum matches CellHeadV1.
# The host proves the accumulator fits i64 before calling this bounded profile.
HEAD_KERNEL = b'''hia-asm.v1 hepta.hia.program.v9 hcsn_cell_readout
fn q24_head(rows:readbuf,vector:readbuf,result:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(rows:readbuf,vector:readbuf,result:mutbuf)
  first:usize = const() {"value":0}
  jump start(rows,vector,result,first,first)
block start(weights:readbuf,x:readbuf,y:mutbuf,i:usize,j:usize)
  size:usize = buffer.len(weights)
  done:bool = compare.eq(i,size)
  branch done finish() bias(weights,x,y,i,j)
block bias(matrix:readbuf,input:readbuf,output:mutbuf,base:usize,dest:usize)
  skip:usize = const() {"value":8}
  zero:usize = const() {"value":0}
  q:i64 = const() {"value":16777216}
  bword:u64 = buffer.load.u64.le(matrix,base)
  b:i64 = int.cast(bword) {"mode":"wrap"}
  initial:i64 = int.mul.checked(b,q)
  offset:usize = int.add.checked(base,skip)
  jump inner(matrix,input,output,offset,dest,zero,initial)
block inner(wbuf:readbuf,xbuf:readbuf,ybuf:mutbuf,wi:usize,yi:usize,xi:usize,subtotal:i64)
  stride:usize = const() {"value":8}
  xword:u64 = buffer.load.u64.le(xbuf,xi)
  wword:u64 = buffer.load.u64.le(wbuf,wi)
  xv:i64 = int.cast(xword) {"mode":"wrap"}
  wv:i64 = int.cast(wword) {"mode":"wrap"}
  product:i64 = int.mul.checked(xv,wv)
  total:i64 = int.add.checked(subtotal,product)
  xnext:usize = int.add.checked(xi,stride)
  wnext:usize = int.add.checked(wi,stride)
  width:usize = buffer.len(xbuf)
  full:bool = compare.eq(xnext,width)
  branch full write(wbuf,xbuf,ybuf,wnext,yi,total) inner(wbuf,xbuf,ybuf,wnext,yi,xnext,total)
block write(src:readbuf,vec:readbuf,dst:mutbuf,nextrow:usize,outpos:usize,answer:i64)
  step:usize = const() {"value":8}
  scale:i64 = const() {"value":16777216}
  truncated:i64 = int.div.checked(answer,scale)
  packed:u64 = int.cast(truncated) {"mode":"wrap"}
  _ = buffer.store.u64.le(dst,outpos,packed)
  outnext:usize = int.add.checked(outpos,step)
  jump start(src,vec,dst,nextrow,outnext)
block finish()
  ok:u32 = const() {"value":0}
  ret(ok)
end
'''


def canonical(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def sha(data):
    return sha256(data).hexdigest()


def quantize(values):
    check(np.isfinite(values).all() and np.max(np.abs(values)) <= 8, "Q24 domain")
    return np.rint(values.astype(np.float64) * Q).astype("<i8", order="C")


class Readout:
    def __init__(self, tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        path = Path(tmp) / "head.so"
        build = build_core(assemble_program(HEAD_KERNEL), path, backend="native", kind="shared",
                           foreign_buffer_exports=(("q24_head", 1 << 20),))
        check(build["ok"] and build["artifact_sha256"] == sha(path.read_bytes()), "head artifact")
        self.report = {k: build[k] for k in ("core_sha256", "artifact_sha256", "implementation_sha256")}
        self.report.update(source_sha256=sha(HEAD_KERNEL), calls=0, checked_scores=0)
        self.lib = ct.CDLL(str(path))
        self.fn = self.lib.q24_head
        self.fn.argtypes = (ct.c_void_p, ct.c_uint64) * 3
        self.fn.restype = ct.c_uint64

    def __call__(self, keys, head):
        check(keys.ndim == 2 and keys.shape[1] in range(2, 4098) and
              np.all(keys[:, -1] == 1) and head.shape == (28, keys.shape[1]), "frame")
        w = quantize(head)
        matrix = np.ascontiguousarray(np.column_stack((w[:, -1], w[:, :-1])))
        check(0 < matrix.nbytes <= 1 << 20, "HIA buffer budget")
        x = quantize(keys[:, :-1])
        y = np.empty((len(x), len(w)), dtype="<i8")
        for row, output in zip(x, y, strict=True):
            # abs(b*Q) + max_i |x_i| * sum_i |w_i| bounds every partial sum.
            # The row L1 sum fits i64 at the validated width and ±8 bound.
            bound = int(abs(w[:, -1]).max())*Q + int(abs(row).max())*int(abs(w[:, :-1]).sum(1).max())
            check(bound < 1 << 63, "head accumulator bound")
            code = self.fn(matrix.ctypes.data, matrix.nbytes, row.ctypes.data,
                           row.nbytes, output.ctypes.data, output.nbytes)
            check(code == 0 and output.min() >= -8*Q and output.max() <= 8*Q, "head status")
            # Independent arbitrary-width reference. No floating division.
            for coeff, actual in zip(w, output, strict=True):
                s = int(coeff[-1])*Q + sum(int(a)*int(b) for a,b in zip(row, coeff[:-1], strict=True))
                check(int(actual) == (-1 if s < 0 else 1)*(abs(s)//Q), "head arithmetic")
            self.report["calls"] += 1
            self.report["checked_scores"] += len(output)
        return y.reshape(len(x), 7, 4)


def events():
    # Signed observations and availability. No labels, external actions or permissions.
    data = np.zeros((1,4,32), dtype="<f4")
    data[0,:,:4] = [[.25,-.5,.5,.25], [.5,.125,-.25,.5],
                    [.5,.25,-.25,.375], [-.125,.5,-.25,.25]]
    data[0,:,4:8] = 1
    data[0,:,12:16] = [0,.125,.25,.5]
    data[0,:,16:20] = [1,1,0,1]
    data[0,:,28:] = .5
    return data


def next_prediction(row):
    return np.concatenate((2*row[2]-Q, row[1]))


def channels(outputs, previous):
    pairs = []
    for row in outputs:
        drive = np.concatenate((row[0], row[1]))
        check(drive.shape == previous.shape == (8,) and
              max(abs(drive).max(), abs(previous).max()) <= 8*Q, "Cell representation")
        pairs.append(dict(drive=drive.tolist(), prediction=previous.tolist(), abstain=True))
        previous = next_prediction(row)
    return pairs


def write_once(path, raw):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        check(f.write(raw) == len(raw), "short snapshot write")
        f.flush()
        os.fsync(f.fileno())
    os.link(f.name, path)
    os.unlink(f.name)
    fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Owner:
    """One local writer with immutable operation slots. Only the 1 -> 2 transition is allowed."""
    def __init__(self, directory, weights):
        self.directory = directory
        self.weights = weights
        self.parent = sha(weights.read_bytes())
        self.model = Stem.load(weights)
        self.source = digest(events())
        self.calls = 0
        self.seen = {}
        self.head = self.model.head
        self.state = None
        self.previous = np.zeros(8, dtype="<i8")
        self.anchor = self.parent
        self.next_tick = 0
        self.generation = 1
        for offset in (0,2):
            path = self.directory/f"{offset}.npz"
            if path.exists():
                self.restore(path)

    def request(self, op_id, x):
        return dict(operation=op_id, tick=self.next_tick, source=self.source,
                    parent=self.parent, anchor=self.anchor, generation=self.generation,
                    head=digest(self.head), events=digest(x))

    def restore(self, path):
        with np.load(path, allow_pickle=False) as data:
            meta = json.loads(data["meta"].tobytes())
            state, head, scores = (data[k] for k in ("state","head","scores"))
        r = meta["request"]
        op_id = r["operation"]
        offset = self.next_tick
        check(path.name == f"{offset}.npz" and op_id not in self.seen and
              r == self.request(op_id,events()[:,offset:offset+2]), "unexpected predecessor")
        check(state.shape == (self.model.layers,2,1,self.model.d) and state.dtype == np.int64
              and state.min() >= 0 and state.max() <= Q, "state")
        check(scores.shape == (2,7,4) and scores.dtype == np.int64 and scores.min() >= -8*Q
              and scores.max() <= 8*Q, "readouts")
        check(head.shape == self.head.shape and head.dtype == np.float32
              and np.isfinite(head).all(), "readout weights")
        fixed = [i for i in range(28) if i != 8]
        check(np.array_equal(head[fixed],self.head[fixed])
              and (offset == 0) == (not np.array_equal(head[8],self.head[8])), "edit scope")
        check([digest(state),digest(head),digest(scores)] == meta["digests"]
              and channels(scores, self.previous) == meta["channels"]
              and meta["authority"] == "DENY_ALL" and meta["next_generation"] == 2,
              "snapshot mismatch")
        self.previous = next_prediction(scores[-1])
        self.anchor = sha(canonical(meta))
        self.seen[op_id] = meta
        self.head, self.state = head, state
        self.next_tick, self.generation = offset+2, 2

    def submit(self, request, x, native=None, project=None):
        check(request["events"] == digest(x), "different payload")
        op_id = request["operation"]
        if op_id in self.seen:
            check(self.seen[op_id]["request"] == request, "operation conflict")
            return self.seen[op_id]
        check(request == self.request(op_id,x), "stale identity")
        t = self.next_tick
        check(t in (0,2) and x.dtype == np.float32 and
              np.array_equal(x,events()[:,t:t+2]), "unexpected source prefix")
        self.calls += 1
        self.model.head = self.head.copy()
        h, end = self.model.run(x, self.state, native=native)
        keys = h[0]
        scores = project(keys,self.head)
        fp_error = float(np.max(abs(scores/Q-self.model.predict(keys))))
        check(fp_error < 1e-4, "Q24 vs F32")
        next_head = self.head.copy()
        if t == 0:
            # Change exactly one forecast row. Preserve event 0 and the intercept.
            keep = np.vstack((keys[:1],np.eye(1,len(keys[0]),len(keys[0])-1,dtype=np.float32)))
            target = keys[1:2]@self.head[8:9].T + 1/32
            next_head[8:9], stats = edit(self.head[8:9],keys[1:2],target,keep,max_norm=1.)
            after = project(keys,next_head)
            delta = after[:,2,0]-scores[:,2,0]
            check(abs(int(delta[0])) <= 256 and abs(int(delta[1])-Q//32) <= 256,
                  "stored Q24 edit or retention")
            audit = dict(stored_norm=stats["stored_norm"], changed=stats["changed_coefficients"],
                         target_shift_q24=int(delta[1]), protected_shift_q24=int(delta[0]))
        else:
            old = project(keys,Stem.load(self.weights).head)
            diff = scores-old
            check(np.count_nonzero(diff) == np.count_nonzero(diff[:,2,0])
                  and diff[0,2,0] != 0, "successor consumption")
            audit = dict(new_minus_parent_q24=diff[:,2,0].tolist(), unchanged_other_rows=27)
        meta = dict(request=request, channels=channels(scores,self.previous), authority="DENY_ALL",
                    next_generation=2, audit=audit, f32_vs_q24_max_abs=fp_error,
                    digests=[digest(end),digest(next_head),digest(scores)],
                    state_words=end.size, renewal=native.report, readout=project.report)
        buf = io.BytesIO()
        np.savez(buf, meta=np.frombuffer(canonical(meta), dtype=np.uint8),
                 state=end, head=next_head, scores=scores)
        path = self.directory/f"{t}.npz"
        write_once(path,buf.getvalue())
        self.restore(path)
        return self.seen[op_id]


def rehearse(weights, folder, child):
    owner = Owner(folder,weights)
    x = events()
    with tempfile.TemporaryDirectory(dir=folder) as td:
        if child:
            req = owner.request("prefix",x[:,:2])
            owner.submit(req,x[:,:2],Native(td),Readout(td))
            # Simulate process loss after durable commit, before returning an ACK.
            os._exit(73)
        check(owner.next_tick == 2 and owner.generation == 2, "cold prefix")
        prefix = owner.seen["prefix"]
        req = prefix["request"].copy()
        check(owner.submit(req,x[:,:2]) == prefix and owner.calls == 0, "prefix replay")
        suffix = owner.request("suffix",x[:,2:])
        bad = [dict(req,generation=2), dict(suffix,generation=1),
               dict(suffix,anchor=req["anchor"]), dict(suffix,head=req["head"]),
               dict(suffix,source="0"*64)]
        for request in bad:
            try:
                owner.submit(request,x[:,:2] if request["operation"]=="prefix" else x[:,2:])
            except ValueError:
                continue
            raise ValueError("invalid request accepted")
        check(owner.calls == 0, "duplicate or stale dispatch")
        before = owner.previous.copy()
        result = owner.submit(suffix,x[:,2:],Native(td),Readout(td))
        check(result["channels"][0]["prediction"] == before.tolist() and
              not any(prefix["channels"][0]["prediction"]) and owner.calls == 1, "delayed prediction")
        cold = Owner(folder,weights)
        check(cold.submit(suffix,x[:,2:]) == result and cold.calls == 0 and
              np.array_equal(cold.state,owner.state) and cold.anchor == owner.anchor, "cold suffix")
        return dict(preset=owner.model.preset, prefix=prefix, suffix=result,
                    rejected_conflicts=len(bad), duplicate_forward_calls=0,
                    committed_operations=len(cold.seen), child_exit_after_commit=73,
                    authority="DENY_ALL", all_abstain=True, final_digest=cold.anchor)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path,help="folder containing <preset>/weights.npz")
    parser.add_argument("preset",choices=SIZES)
    parser.add_argument("--child", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    weights = (args.root/args.preset/"weights.npz").resolve()
    check(Stem.load(weights).preset == args.preset,"preset mismatch")
    if args.child:
        rehearse(weights,args.child,True)
    with tempfile.TemporaryDirectory() as tmp:
        child = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),
                                str(args.root.resolve()),args.preset,"--child",tmp],check=False)
        check(child.returncode == 73, "interruption was not reached")
        report = rehearse(weights,Path(tmp),False)
        report.update(source_sha256=sha(Path(__file__).read_bytes()),
                      scope="synthetic four-event local single-writer rehearsal; no Rust, Agentd or authority")
        print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
