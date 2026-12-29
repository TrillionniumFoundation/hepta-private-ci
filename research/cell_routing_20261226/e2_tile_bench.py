"""Measure interleaved, matched-column HIA reductions on the archived E2 task."""
import ctypes as ct
import json
from pathlib import Path
import sys
from time import perf_counter_ns as now

import torch
from e2_hardware import PRIOR,sha,same,solve,summary
from e2_shard_run import (D,Y,N,WIDTH,MATRIX,Machine,InitialStatePortfolio,SEEDS,
                          load,rollout,compact,scatter,stage,check)
from e2_shard import WEIGHTS,HEADER
from e2_tile import fragment,WIDTHS
from hia_lower import E2,E2_LINKED,ROOT,build,digest


class Ready:
    """Separate preallocated calls from checked Python round trips."""
    def __init__(self, raw, expected):
        self.pool = []
        self.expected = expected
        self.raw = raw
        check(len(raw)==len(expected),"coverage")
        for x,y in zip(raw,expected,strict=True):
            src = ct.create_string_buffer(x+b"\x88"*16)
            dst = ct.create_string_buffer(b"\x55"*(len(y)+16))
            work = ct.create_string_buffer(b"\x22"*(MATRIX.size+16))
            self.pool.append((src,len(x),dst,len(y),work,MATRIX.size))

    def call(self, machine):
        for _,_,dst,n,_,_ in self.pool:
            ct.memset(dst,0x55,n)
        begin = now()
        status = [machine.run(*args) for args in self.pool]
        elapsed = now()-begin
        check(all(rc==0 for rc in status),"return code")
        for x,y,args in zip(self.raw,self.expected,self.pool,strict=True):
            src,n,dst,m,work,k = args
            check(src.raw==x+b"\x88"*16+b"\0" and dst.raw==y+b"\x55"*16+b"\0"
                  and work.raw[k:]==b"\x22"*16+b"\0","result or guard bytes")
        return elapsed


def compile_all(out):
    machines,reports = {},{}
    for w in WIDTHS:
        src = out/f"tile{w}.hepta"
        src.write_bytes(fragment(w))
        path = out/f"tile{w}"
        r = build(src,digest(src),path)
        class Current(Machine):
            image = r["objects"]["first"]
        machines[w],reports[w] = Current(path/"a.so"),r
    return machines,reports


def trial(seed,train,prior,programs):
    start = now()
    old = rollout(InitialStatePortfolio(Y,WIDTH,seed).double(),train)
    tab = compact(old)
    p = scatter(tab,tab.logp.exp())
    data = torch.cat((p,tab.x,tab.y),-1).numpy().astype("<f8")
    raw = [g[i*N:(i+1)*N].tobytes() for g in data for i in range(8)]
    prepared = now()-start
    check(len(raw)==32 and [sha(x) for x in raw]==[e["rows"] for e in prior["local"]],"design")
    ref = [programs[1].local(x) for x in raw]
    check([sha(x) for x in ref]==[e["stats"] for e in prior["local"]],"statistics")
    packets = [HEADER.pack(8)+b"".join(ref[i:i+8]) for i in range(0,len(ref),8)]
    outputs = [programs[1].merge(t) for t in packets]
    target = sha(b"".join(outputs))
    check(target==prior["stages"][0]["digest"] and
          all(len(x)==WEIGHTS.size for x in outputs),"readouts")
    t = torch.frombuffer(bytearray(b"".join(outputs)),dtype=torch.float64).view(4,D,Y)
    l = Ready([HEADER.pack(0)+x for x in raw],ref)
    m = Ready(packets,outputs)
    def roundtrip(machine):
        start = now()
        a = [machine.local(x) for x in raw]
        mid = now()
        b = [machine.merge(t) for t in packets]
        end = now()
        check(a==ref and b==outputs,"checked match")
        return mid-start,end-mid
    def cost(w,reverse):
        a = programs[w]
        if reverse:
            ml,mm = roundtrip(a)
        pl = l.call(a)
        pm = m.call(a)
        if not reverse:
            ml,mm = roundtrip(a)
        return pl,pm,pl+pm,ml,mm,ml+mm
    names = ("pool_local","pool_merge","pool_total","local","merge","checked_total")
    stats = {w:{n:[] for n in names} for w in WIDTHS}
    errors,torch_ns = [],[]
    for w in WIDTHS:
        cost(w,False)
    solve(tab.x,tab.y,p)
    for j in range(4*len(WIDTHS)):
        order = list(WIDTHS)
        rotate = j%len(order)
        order = order[rotate:]+order[:rotate]
        if (j//len(order))%2:
            order.reverse()
        order.insert(j%(len(order)+1),0)
        for w in order:
            if w==0:
                start = now()
                fit = solve(tab.x,tab.y,p)
                torch_ns.append(now()-start)
                errors.append(float((fit-t).abs().max()))
                continue
            for name,v in zip(names,cost(w,bool(j%2)),strict=True):
                stats[w][name].append(v)
    check(max(errors)<=1e-9,"dense")
    return dict(seed=seed,prep_ns=prepared,weights=target,folded=summary(torch_ns),
                abs_max=max(errors),methods={w:{k:summary(a) for k,a in d.items()}
                                            for w,d in stats.items()})


def main(archive,linked,out):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    out.mkdir(mode=0o700)
    old = ROOT/"e2_shard.json"
    check(digest(old)==PRIOR and digest(linked)==E2_LINKED and
          linked.read_bytes().startswith(fragment(1)),"pinned inputs")
    prior = json.loads(old.read_bytes())
    train,dev,bank = load(archive)
    check(json.loads(json.dumps(bank))==prior["bank"],"feature bank")
    programs,builds = compile_all(out)
    result = dict(schema="hepta.hia.tiled.e2.v1",self_hosted=False,prior=PRIOR,
                  source=E2,builds=builds,torch=str(torch.__version__),
                  generator=digest(ROOT/"e2_tile.py"),stages=[],timings=[])
    for seed,prev in zip(SEEDS,prior["seeds"],strict=True):
        row = {}
        for w,machine in programs.items():
            obs = stage(machine,seed,train,dev)
            same(obs,prev)
            row[w] = [dict(step=d["step"],digest=d["digest"],grad=d["autograd_norm"],
                           max_error=max(d["abs_max"])) for d in obs["stages"]]
        result["stages"].append(dict(seed=seed,match=row))
        with torch.no_grad():
            r = trial(seed,train,prev,programs)
        result["timings"].append(r)
        print(seed,r["folded"]["median_ns"],
              {k:[v[n]["median_ns"] for n in ("pool_total","checked_total")]
               for k,v in r["methods"].items()},flush=True)
    (out/"e2_tile.json").write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
