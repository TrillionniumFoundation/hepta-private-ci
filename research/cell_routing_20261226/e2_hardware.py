"""Pinned HIA control-flow comparison. One thread, paired byte checks and timing."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as now

import torch

from e2_shard_run import (D, Y, MATRIX, N, L2, WIDTH, Machine, InitialStatePortfolio,
                          SEEDS, load, rollout, compact, scatter, dense, stage, check)
from e2_shard import HEADER
from hia_lower import E2, E2_LINKED, ROOT, build, digest

PRIOR = "e81f536aec06aafeefda22780a9db37e0d54ccc86f30ab00ce651f936d74c93b"


def summary(v):
    return dict(median_ns=median(v),min_ns=min(v),max_ns=max(v),samples_ns=v)


def solve(x,y,p):
    xt = (x*p).transpose(1,2)
    a = xt.bmm(x)
    a.diagonal(dim1=1,dim2=2).add_(L2*(3*Y/2))
    return torch.linalg.solve(a,xt.bmm(y))


def sha(value):
    return sha256(value).hexdigest()


def same(record,old):
    check(record["seed"]==old["seed"],"seed")
    for a,b in zip(record["local"],old["local"],strict=True):
        check(all(a[k]==b[k] for k in ("slot","cell","stats","ticket","rows")),"local matrix")
    for a,b in zip(record["stages"],old["stages"],strict=True):
        check(a["step"]==b["step"] and a["digest"]==b["digest"],"weights")
        for x,y in zip(a["heads"],b["heads"],strict=True):
            check(x["wire"]==y["wire"] and x["readout"]==y["readout"],"per-head")
        check(a["autograd_norm"]<=2e-6 and max(a["abs_max"])<=1e-9,"dense comparison")
        check(a["dev"]==b["dev"],"same-host metrics")


def timings(seed,train,prior,native,hardware):
    begin = now()
    model = InitialStatePortfolio(Y,WIDTH,seed).double()
    old = rollout(model,train)
    mask = torch.ones(len(train[0]),dtype=torch.bool)
    x,y = old.x,old.y
    p = old.hidden*old.log_weights.exp().view(1,-1,1)
    tab = compact(old)
    mass = scatter(tab,tab.logp.exp())
    data = torch.cat((mass,tab.x,tab.y),-1).numpy().astype("<f8")
    inputs = [block[j*N:(j+1)*N].tobytes() for block in data for j in range(8)]
    check(len(inputs)==32 and list(map(sha,inputs))==[v["rows"] for v in prior["local"]],"rows")
    prep = now()-begin

    def local(machine):
        return [machine.local(raw) for raw in inputs]
    def merge(machine):
        return [machine.merge(packet) for packet in packets]

    begin = now()
    sh = local(native)
    base_local = now()-begin
    packets = [HEADER.pack(8)+b"".join(sh[i:i+8]) for i in range(0,32,8)]
    begin = now()
    w = merge(native)
    base_merge = now()-begin
    check([sha(v) for v in sh]==[t["stats"] for t in prior["local"]],"original local")
    check(sha(b"".join(w))==prior["stages"][0]["digest"],"original solve")
    trusted = torch.frombuffer(bytearray(b"".join(w)),dtype=torch.float64).view(4,D,Y)

    methods = {
        "local32": (lambda:local(hardware),sh),
        "merge4": (lambda:merge(hardware),w),
        "dense_masked": (lambda:dense(old,mask),None),
        "dense_prepared": (lambda:solve(x,y,p),None),
        "folded_prepared": (lambda:solve(tab.x,tab.y,mass),None),
    }

    def run(name):
        task,expected = methods[name]
        start = now()
        out = task()
        cost = now()-start
        if expected is None:
            error = (out-trusted).abs().max().item()
            check(error<=1e-9,"torch solution")
            errors[name] = max(errors.get(name,0.),error)
        else:
            check(out==expected,"bitwise match")
        return cost

    errors = {}
    order = list(methods)
    samples = {name:[] for name in order}
    for name in order:
        run(name)
    for j in range(12):
        for name in (order if j%2==0 else order[::-1]):
            samples[name].append(run(name))
    samples["call_sum"] = [a+b for a,b in zip(samples["local32"],samples["merge4"],strict=True)]
    return dict(seed=seed,prepare_ns=prep,one_original_local_ns=base_local,
                one_original_merge_ns=base_merge,abs_max=errors,
                methods={k:summary(v) for k,v in samples.items()})


def main(archive,linked,original,out):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    fragment = ROOT/"e2_shard.hepta"
    check(digest(linked)==E2_LINKED and linked.read_bytes().startswith(fragment.read_bytes()),
          "program")
    old = ROOT/"e2_shard.json"
    check(digest(old)==PRIOR,"prior")
    prior = json.loads(old.read_bytes())
    out.mkdir(mode=0o700)
    report = build(fragment,E2,out/"hardware")
    check(all(report["instructions"][t]>0 for t in ("mulsd","divsd","addsd")),"hardware")
    class FreshMachine(Machine):
        image = report["objects"]["first"]
    machine = FreshMachine(out/"hardware/a.so")
    base = Machine(original)
    train,dev,meta = load(archive)
    # The loader uses a tuple of locale names. Compare the JSON representation.
    check(json.loads(json.dumps(meta))==prior["bank"],"public features")
    results = dict(schema="hepta.hia.e2.lowered.v1",self_hosted=False,source=E2,
                   linked=E2_LINKED,native=base.image,prior=PRIOR,build=report,
                   torch=str(torch.__version__),seeds=[],times=[],new_test_data=False)
    for seed,old_seed in zip(SEEDS,prior["seeds"],strict=True):
        measured = stage(machine,seed,train,dev)
        same(measured,old_seed)
        results["seeds"].append(measured)
        with torch.no_grad():
            t = timings(seed,train,old_seed,base,machine)
        results["times"].append(t)
        print(seed,{k:v["median_ns"] for k,v in t["methods"].items()},flush=True)
    (out/"e2_hardware.json").write_text(json.dumps(results,sort_keys=True,separators=(",",":"))+"\n")


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
