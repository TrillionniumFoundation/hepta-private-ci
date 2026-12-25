"""Build and exercise the HIA state transition. No prebuilt image is loaded."""
import argparse
import ctypes
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import torch

from cell import BIAS, GAIN, advance, A, B, K, U, W
from data import audio_bank, split
from study import Classifier, write

S = 1 << 26
STRIDE = 2*S


def q(v):
    return math.floor(S*v+.5)


def integer(b, a, r):
    def mul(x, y):
        return (x*y+S//2)//S
    def sat(x):
        return min(S,max(0,x))
    margin = r - 16*S - mul(q(GAIN),b)
    y = min(abs(margin),16*S)
    t = (y+8)//16
    z = 0
    for i in range(11,-1,-1):
        z = q(1/math.factorial(i)) - mul(z,t)
    for _ in range(4):
        z = mul(z,z)
    z2 = mul(z,z)
    if margin >= 0:
        c = sat(S-mul(q(K/4/B),z)+mul(q(A/B),mul(z2,z))+
                mul(q(U/B)+mul(q(W/B),y),mul(z2,z2)))
        p = sat(mul(S+3*y,mul(z,z2)))
        f = sat(mul(5*S//8+y//2,z2))
    else:
        c,p,f = 0,S,S-mul(3*S//8,z2)
    j = mul(a,f)
    return ((16*b+9*c+27*p+12*j+32)//64, (S+a-2*j+1)//2)


def compile_op(directory, source=None):
    if source is None:
        source = Path(__file__).with_name("erlang.hepta")
    obj = directory/"step.o"
    image = directory/"step.so"
    main = "from hepta.cli import hia_main; raise SystemExit(hia_main())"
    build = json.loads(subprocess.check_output([
        sys.executable, "-c",main,"build",str(source),"--backend","native","-o",str(obj)]))
    if (not build["claims"]["direct_machine_code"] or build["claims"]["fallback_used"]
            or hashlib.sha256(obj.read_bytes()).hexdigest() != build["artifact_sha256"]):
        raise RuntimeError("expected a direct, matching HIA object")
    subprocess.run(["cc","-shared",str(obj),"-o",str(image)],check=True)
    fn = ctypes.CDLL(str(image)).erlang_step
    fn.argtypes = [ctypes.c_uint64]*3
    fn.restype = ctypes.c_uint64
    return fn, dict(object_sha256=build["artifact_sha256"], object_bytes=build["artifact_bytes"],
                    source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    direct=build["claims"]["direct_machine_code"], fallback=build["claims"]["fallback_used"])


def state_test(op):
    rng = np.random.default_rng(607)
    cases = [(b,a,r) for b in [0,1,S//2,S-1,S] for a in [0,1,S//2,S-1,S]
             for r in (0,1,16*S-1,16*S,16*S+1,32*S-1,32*S)]
    cases.extend(rng.integers(0,[S+1,S+1,32*S+1],size=(50000,3)).tolist())
    for b,a,r in cases:
        pair = divmod(op(b,a,r),STRIDE)
        if pair != integer(b,a,r) or min(pair)<0 or max(pair)>S:
            raise AssertionError((b,a,r,pair))
    b,a,r = np.asarray(cases,dtype=np.float64).T / S
    ref = advance(*[torch.from_numpy(v) for v in (b,a,16+BIAS-r)])
    actual = np.array([divmod(op(*row),STRIDE) for row in cases])/S
    error = np.max(np.abs(actual-torch.stack(ref[:2],dim=1).numpy()),axis=0)
    assert max(error) < 1e-5
    return dict(cases=len(cases),mismatches=0,one_step_max=error.tolist())


def forward(op, net, x):
    h = x.transpose(0,1)
    n_clipped = 0
    calls = 0
    for layer in net.layers:
        d = layer(h).numpy()
        b,a = np.full((2,d.shape[1]*d.shape[2]),S//2,dtype=np.int64)
        parts = []
        for u in d:
            raw = 16+BIAS-u.reshape(-1)
            n_clipped += int(((raw<0)|(raw>32)).sum())
            r = np.floor(np.clip(raw,0,32)*S+.5).astype(np.int64)
            results = np.array([op(*args) for args in zip(b.tolist(),a.tolist(),r.tolist())])
            b,a = np.divmod(results,STRIDE)
            calls += len(b)
            parts.append((b/S).reshape(u.shape))
        h = 6*(torch.from_numpy(np.stack(parts))-.375)
    return net.head(h.transpose(0,1).flatten(1)),calls,n_clipped


@torch.no_grad()
def test_predictions(op,task,fold,bank):
    train,_,test = split(task,fold,bank)
    net = Classifier(train[0].shape[-1],"dual")
    write(net,*train)
    x,y = test
    fp32 = net(x)
    net.double()
    ref = net(x.double())
    actual,calls,clipped = forward(op,net,x.double())
    error = (ref-actual).abs().max().item()
    flips = (actual.argmax(1)!=ref.argmax(1)).sum().item()
    assert error < .002 and not flips and not clipped
    return dict(task=task,fold=fold,n=len(x),calls=calls,clipped=clipped,max_error=error,
                flips=flips,fp32_flips=int((fp32.argmax(1)!=actual.argmax(1)).sum()),
                correct=int((y==actual.argmax(1)).sum()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fsdd")
    args = ap.parse_args()
    torch.set_num_threads(1)
    with tempfile.TemporaryDirectory() as tmp:
        op, report = compile_op(Path(tmp))
        report["state"] = state_test(op)
        bank = audio_bank(args.fsdd) if args.fsdd else None
        tasks = ["digits","pen"] + (["audio"] if bank else [])
        report["predictions"] = [test_predictions(op,t,k,bank) for t in tasks for k in range(6)]
        print(json.dumps(report,indent=2,allow_nan=False))
