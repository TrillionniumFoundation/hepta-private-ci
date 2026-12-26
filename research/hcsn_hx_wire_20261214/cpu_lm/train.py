"""One small causal operator per LM, an untied readout and full temporal BP."""
import os
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
import ctypes as ct
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter, process_time
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow
from language import data

D, T, V, B, EPOCHS = 16, data.T, 65, 64, 5
TAGS = ("hx", "leak", "front", "front_leak", "no_call", "no_panic", "tanh", "attn")
SEEDS = (13, 41, 97)
TABLE = np.ascontiguousarray(np.column_stack((flow._CALL.c.T, flow._PANIC.c.T)))
FLAGS = ("-std=c++17", "-O3", "-march=native", "-fno-math-errno", "-ffp-contract=off",
         "-fPIC", "-shared", "-Wall", "-Wextra", "-Werror")
NAT = math.log(2.)


def read(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != data.HASH:
        raise ValueError("wrong input file hash")
    byte = np.frombuffer(raw, dtype=np.uint8)
    a, b = len(raw)*9//10, len(raw)*19//20
    alphabet = np.unique(byte[:a])
    if len(alphabet) != V or not np.array_equal(np.unique(byte), alphabet):
        raise ValueError("held-out symbol missing from training alphabet")
    code = alphabet.searchsorted(byte).astype(np.uint8)
    parts = (code[:a], code[a:b], code[b:])
    return parts[0], data.windows(parts[1]), data.windows(parts[2]), list(map(len, parts))


class Kernel:
    def __init__(self, channels=None):
        self.table, self.c0, self.p0 = channels if channels is not None else (TABLE, flow.C0, flow.P0)
        if self.table.shape != (5120,8) or not np.isfinite(self.table).all():
            raise ValueError("invalid coefficient table")
        with TemporaryDirectory(dir=HERE) as tmp:
            so = Path(tmp) / "mix.so"
            subprocess.run(["c++", *FLAGS, str(HERE / "mix.cpp"), "-o", str(so)], check=True)
            self.lib = ct.CDLL(str(so))
        self.lib.mix.restype = ct.c_int
        f = np.ctypeslib.ndpointer(np.float64, flags=("C_CONTIGUOUS", "ALIGNED"))
        b = np.ctypeslib.ndpointer(np.uint8, flags=("C_CONTIGUOUS", "ALIGNED"))
        self.lib.mix.argtypes = [ct.c_int, ct.c_int, ct.c_bool, f, f, f, ct.c_double,
                                 ct.c_double, f, f, f, f, f, f]
        self.lib.scatter.argtypes = [ct.c_int, b, f, f]
        self.lib.scatter.restype = None

    def move(self, name, x, w, dy=None, tape=None):
        n = len(x)
        if x.shape != (n,T,D) or w.shape != (D,D) or n < 1 or n > B:
            raise ValueError("mixer shape")
        back = dy is not None
        if not back:
            tape = np.empty((n,T,4,D))
        elif tape.shape != (n,T,4,D) or dy.shape != x.shape:
            raise ValueError("backward shape")
        buf = np.zeros_like(x) if back else np.empty_like(x)
        dv = np.zeros_like(w)
        crossed = np.zeros(1)
        # The inactive pointers supply storage of the correct length but are never read.
        rc = self.lib.mix(TAGS.index(name), n, back, x, w, self.table, self.c0, self.p0, buf,
                          tape, dy if back else x, buf, dv, crossed)
        if rc:
            raise FloatingPointError("margin outside interpolation range")
        return (buf, dv) if back else (buf, tape, int(crossed[0]))

    def scatter(self, ids, dx):
        if ids.shape != (len(dx),T) or dx.shape != (len(ids),T,D) or ids.max() >= V:
            raise ValueError("embedding gradient shape or index")
        grad = np.zeros((V,D))
        self.lib.scatter(len(ids), ids, dx, grad)
        return grad


def init(seed):
    rng = np.random.default_rng(seed)
    return dict(e=rng.normal(0, .55, (V,D)), w=rng.normal(0, .32/math.sqrt(D), (D,D)),
                h=rng.normal(0, 1/math.sqrt(D), (D,V)), b=np.zeros(V))


def logits(kernel, tag, p, rows):
    if rows.shape != (len(rows),T+1) or rows.dtype != np.uint8 or rows.max() >= V:
        raise ValueError("invalid tokens")
    ids = np.ascontiguousarray(rows[:,:T])
    x = p["e"][ids]
    y, tape, count = kernel.move(tag, x, p["w"])
    states = y.reshape(-1,D)
    z = states @ p["h"] + p["b"]
    return z, (x, ids, states, tape), count


def loss(kernel, tag, p, rows, back=False):
    z, saved, count = logits(kernel, tag, p, rows)
    x, ids, states, tape = saved
    ix = np.arange(len(z)), rows[:,1:].reshape(-1)
    z -= z.max(1, keepdims=True)
    gold = z[ix]
    np.exp(z, out=z)
    mass = z.sum(1)
    ce = (np.log(mass) - gold).reshape(-1,T).mean(1)
    if not np.isfinite(ce).all():
        raise FloatingPointError("nonfinite CE")
    if not back:
        return ce, count
    z /= mass[:,None]
    z[ix] -= 1.
    z /= len(z)
    dy = np.ascontiguousarray(z @ p["h"].T).reshape(-1,T,D)
    dx, dw = kernel.move(tag, x, p["w"], dy, tape)
    grads = dict(e=kernel.scatter(ids, dx), w=dw, h=states.T@z, b=z.sum(0))
    return ce, count, grads


def evaluate(kernel, tag, p, rows):
    ce, count = zip(*(loss(kernel, tag, p, rows[i:i+B]) for i in range(0,len(rows),B)))
    return np.concatenate(ce)/NAT, sum(count)


def update(p, grad, first, second, step, total):
    norm = math.sqrt(sum(float(g.ravel() @ g.ravel()) for g in grad.values()))
    if not math.isfinite(norm):
        raise FloatingPointError("nonfinite gradient")
    clip = min(1., 1/(norm+1e-6))
    lr = .003*min(1.,step/32)*(.15+.85*(.5+.5*math.cos(math.pi*(step-1)/total)))
    for k, g in grad.items():
        g *= clip
        m, v = first[k], second[k]
        m *= .9
        m += .1*g
        v *= .98
        v += .02*g*g
        p[k] *= 1 - lr*.03
        p[k] -= (lr/(1-.9**step))*m/(np.sqrt(v/(1-.98**step))+1e-8)
    return int(clip < 1), norm


def train(kernel, tag, seed, train, valid, test, warm=False):
    start, cpu = perf_counter(), process_time()
    p = init(seed)
    rng = np.random.default_rng(seed*173)
    nsteps = (len(train)-1)//(T*B)
    best, trace, clipped, maximum = math.inf, [], 0, 0.
    first, second = [{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    sampling = hashlib.sha256()
    for ep in range(EPOCHS):
        starts = rng.integers(0,len(train)-T,(nsteps,B,1))
        sampling.update(starts.astype("<i8", copy=False).tobytes())
        batches = train[starts+np.arange(T+1)]
        total = 0.
        for i, rows in enumerate(batches):
            ce, _, grad = loss(kernel, tag, p, rows, True)
            clipped_now, norm = update(p, grad, first, second, ep*nsteps+i+1, EPOCHS*nsteps)
            total += ce.mean()
            clipped += clipped_now
            maximum = max(maximum, norm)
            if warm and i == 3:
                evaluate(kernel, tag, p, valid[:B])
                return
        val, _ = evaluate(kernel, tag, p, valid)
        score = float(val.mean())
        trace.append([round(total/nsteps/NAT,8),round(score,8)])
        if score < best:
            best, chosen = score, ep+1
            selected = {k:v.copy() for k,v in p.items()}
    wall_s, cpu_s = perf_counter()-start, process_time()-cpu
    a = test[:8].copy()
    b = a.copy()
    b[:,63:] = (b[:,63:]+1)%V
    f = lambda u: logits(kernel, tag, selected, u)[0].reshape(-1,T,V)[:,:63]
    future = float(np.max(np.abs(f(a)-f(b))))
    if future > 1.e-11:
        raise ValueError("future token leakage")
    z, down = evaluate(kernel, tag, selected, test)
    return dict(tag=tag, seed=seed, params=sum(v.size for v in p.values()),
                wall_s=round(wall_s,5),cpu_s=round(cpu_s,5), chosen=chosen, trace=trace,
                future=future, clip_count=clipped,max_grad=round(maximum,8),
                bpc=round(float(z.mean()),8), crossings=down if tag not in ("attn","tanh") else None,
                chunks=[round(float(a.mean()),8) for a in np.array_split(z,15)],
                starts_sha256=sampling.hexdigest(),
                selected_sha256=hashlib.sha256(b"".join(
                    selected[k].astype("<f8").tobytes() for k in ("e","w","h","b"))).hexdigest())


def verify(kernel, train):
    """Directional differences for every array and an independent NumPy forward."""
    rows = train[np.array([111,1444])[:,None] + np.arange(T+1)]
    rng = np.random.default_rng(70)
    p = init(71)
    result = {}
    for tag in TAGS:
        _, _, grad = loss(kernel, tag, p, rows, True)
        error = {}
        for key in p:
            v = rng.normal(size=p[key].shape)
            v /= np.linalg.norm(v)
            h = 2e-5
            def value(delta):
                return loss(kernel, tag, {**p, key:p[key]+delta*v}, rows)[0].mean()
            diff = (value(h)-value(-h))/(2*h)
            error[key] = float(abs(diff - np.sum(v*grad[key])))
        x = p["e"][rows[:,:T]]
        if tag == "attn":
            q, k = np.split(x @ p["w"], 2, axis=-1)
            lag = np.arange(T)[:,None]-np.arange(T)
            l = q @ k.transpose(0,2,1)/np.sqrt(8) - lag*.25
            l[:,lag<0] = -np.inf
            prob = np.exp(l-l.max(-1,keepdims=True))
            y = (prob/prob.sum(-1,keepdims=True))@x
        elif tag == "tanh":
            y = np.zeros_like(x)
            for i in range(T):
                y[:,i] = np.tanh(x[:,i]+y[:,i-1]@p["w"])
        else:
            prior = dict(win=np.eye(D),b=np.zeros(D),w=p["w"],out=np.eye(2*D),bias=np.zeros(2*D))
            y = flow.run({"front":"hx","front_leak":"leak"}.get(tag,tag),prior,x)[3]["wire"]
            if "front" in tag:
                pad = np.pad(y, ((0,0),(2,0),(0,0)))
                y = (y-.97*pad[:,1:-1]+.217*pad[:,:-2])/.4446
        error["forward"] = float(np.max(np.abs(kernel.move(tag,x,p["w"])[0]-y)))
        if error["forward"] > 1e-11 or max(error.values()) > 2e-8:
            raise ValueError((tag,error))
        result[tag] = error
    return result


def run(path, seed, output):
    trainset, val, test, sizes = read(path)
    op = Kernel()
    verify_result = verify(op, trainset)
    print("numeric check", max(max(v.values()) for v in verify_result.values()), flush=True)
    if seed is None:
        return
    offset = 3*SEEDS.index(seed)
    order = TAGS[offset:]+TAGS[:offset]
    report = dict(hash=data.HASH,seed=seed,parts=sizes,test_tokens=len(test)*T,
                  train_tokens=EPOCHS*((len(trainset)-1)//(T*B))*T*B,
                  numpy=np.__version__,compiler=subprocess.check_output(
                      ["c++","--version"],text=True).splitlines()[0],flags=FLAGS,
                  check=verify_result,rows=[])
    for tag in order:
        train(op, tag, 3, trainset, val, test, warm=True)
        row = train(op, tag, seed, trainset, val, test)
        report["rows"].append(row)
        print(seed,tag,row["bpc"],row["cpu_s"],row["wall_s"],flush=True)
        temp = output.with_suffix(".partial")
        temp.write_text(json.dumps(report,allow_nan=False,indent=2)+"\n")
        temp.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus",type=Path)
    parser.add_argument("--seed",type=int,choices=SEEDS)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    if args.seed and not args.out:
        parser.error("--out is required for training")
    run(args.corpus,args.seed,args.out)
