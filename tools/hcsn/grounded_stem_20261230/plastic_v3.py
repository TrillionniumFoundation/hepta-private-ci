"""Recovered HIA adapter for fresh measurements. No reconstructed V2 records."""
import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import sysconfig
from time import monotonic_ns as clock
import tracemalloc
import numpy as np
from tools.hcsn.grounded_stem_20261230 import plastic_port as old
from tools.hcsn.grounded_stem_20261230 import plastic_fast as f, plastic_fast_eval as prep
if __package__:
    from . import plastic_v3_pair as pair, plastic_v3_verify as audit
else:
    import plastic_v3_pair as pair, plastic_v3_verify as audit

need, digest = f.require, old.digest
HERE = Path(__file__).resolve().parent


def load_meter(work):
    need(not tracemalloc.is_tracing(), "untraced run required")
    need(len(list(Path("/proc/self/task").iterdir()))==1, "meter requires one thread")
    path = work/"_plastic_v3_meter.so"
    subprocess.run(["cc","-std=c11","-pthread","-O3","-shared","-fPIC",
                    "-I"+sysconfig.get_paths()["include"],"-I"+np.get_include(),
                    HERE/"plastic_v3_meter.c","-o",path],cwd=work,check=True)
    spec = importlib.util.spec_from_file_location("_plastic_v3_meter",path)
    ext = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ext)
    ext.install()
    ext.begin()
    a, b = bytearray(1_000_000), np.empty(2_000_000,dtype="u1")
    same = ext.end()
    del a,b
    ext.begin()
    a = bytearray(1_000_000)
    del a
    b = np.empty(2_000_000,dtype="u1")
    split = ext.end()
    del b
    need(3_000_000<=same["peak"]<3_100_000 and 2_000_000<=split["peak"]<2_100_000
         and min(same["numpy_peak"],split["numpy_peak"])>=2_000_000, "meter sanity")
    return ext,[same,split],audit.checksum(path)


def request(m, parent, table, seal, native, mode, meter):
    start = clock()
    meter.begin()
    data = json.loads(native["observation"])
    old_table = np.asarray(data["table"],dtype="<i8")
    need(np.array_equal(table,old_table),"parent")
    proposal = old.proposed(old_table,data["case"])
    before = m.check(parent,old_table)
    need(before==seal,"stale")
    child,after = pair.build(m,proposal)
    rollback,restored = pair.build(m,old_table)
    need(before==restored!=after,"rollback")
    if mode=="paired":
        h1,h0 = pair.pair(child,rollback)
    else:
        h1,h0 = pair.separate(child),pair.separate(rollback)
    q,err1,fp1 = pair.decode(child,h1)
    t,err0,fp0 = pair.decode(rollback,h0)
    need(np.array_equal(t,old_table) and np.array_equal(q,proposal),"readback")
    slot = old.o.decision(q[data["case"]["context"]].tolist())
    pulse = [old.Q*int(j==slot) for j in range(9)]
    need(m.check(child,q)==after and m.check(rollback,t)==before,"changed during pass")
    frame = dict(case=data["index"],table=q.tolist(),slot=slot,before=before,after=after,
                 restored=restored,table_sha256=sha256(child.table.copy()).hexdigest(),
                 changed=int((q!=t).sum()))
    usage = meter.end()
    elapsed = (clock()-start)//1000
    need(usage["peak"]>=8<<20 and usage["numpy_peak"]>0, "missing allocation evidence")
    rss = int(Path("/proc/self/status").read_text().split("VmRSS:",1)[1].split()[0])*1024
    artifact = dict(request=native["request"],frame=frame,hidden=[fp1,fp0],
                    error=[err1,err0],rss=rss,usage=usage)
    reply = dict(drive=pulse,prediction=pulse,artifact=digest(artifact),
                 request=native["request"],rss=rss,transient=usage["peak"])
    return q,artifact,reply,elapsed,(h1,h0)


def run(proc, m, h, parent, t, seal, d, meter):
    old.send(proc,d["spec"])
    rows = []
    trials = []
    prior = d["warm_hidden"]
    for i in range(14,46):
        raw = old.wire(dict(index=i,case=h[i],table=t.tolist())).decode()
        start = clock()
        old.send(proc,raw)
        native = old.read(proc)
        need(native["observation"]==raw,"request mismatch")
        q,a,reply,elapsed,hidden = request(m,parent,t,seal,native,d["mode"],meter)
        need(a["hidden"][1]==prior, "previous hidden")
        old.send(proc,reply)
        record = old.read(proc)
        end = clock()
        frame = a["frame"]
        slot = frame["slot"]
        need(record["request"]==a["request"] and record["slot"]==slot
             and record["ppm"]==[1_000_000*int(k==slot) for k in range(9)]
             and record["rss"]==a["rss"] and record["transient"]==a["usage"]["peak"],
             "Rust observation")
        # The confirmations and all flat model hashes belong to the postcommit phase.
        replay,again = pair.build(m,q)
        need(again==frame["after"] and m.check(parent,t)==seal,"postcommit block")
        full = []
        for state,ref in zip((replay,parent),hidden,strict=True):
            fresh = pair.separate(state)
            need(pair.exact(fresh,ref),"full vector mismatch")
            full.append(pair.decode(state,fresh)[2])
        need(full==a["hidden"],"full bytes mismatch")
        independent = clock()
        hashes = [m.flat(parent),m.flat(replay)]
        done = clock()
        cost = {k:record[k] for k in ("latency","queue","rss","transient","state")}
        cost.update(python_us=elapsed,commit_us=(end-start)//1000,
                    independent_us=(independent-end)//1000,flat_both_us=(done-independent)//1000,
                    total_us=(done-start)//1000)
        rows.append(dict(artifact=a,sent=reply["artifact"],subject=record["subject"],
                         replayed=again,full=full,flat=hashes,cost=cost))
        trials.append(dict(ordinal=i-14,request=record["request"],proposed=q.tolist(),
                           before=seal,after=frame["after"],restored=frame["restored"],
                           replayed=again))
        parent,t,seal,prior = replay,q,again,full[0]
        if (i-13)%8==0:
            print(d["mode"],i-13,"/32",file=sys.stderr,flush=True)
    # Rust only sees the complete history after its last commitment.
    old.send(proc,old.wire(h).decode())
    previous,_ = old.warm(h)
    for i,(trial,row) in enumerate(zip(trials,rows,strict=True),14):
        old.send(proc,old.wire(trial).decode())
        receipt = old.read(proc)
        q = old.make(previous,h[i])
        v,extras = old.values(previous,q,h[:i+1],h[i+1])
        need(receipt["metric_values"]==v and trial["proposed"]==q.tolist(),"native metrics")
        row.update(receipt=receipt,metric=dict(case=i,choice=row["artifact"]["frame"]["slot"],
                   before=row["flat"][0],after=row["flat"][1],metric=v,**extras))
        previous = q
    native = old.read(proc)
    need(proc.wait()==0 and not proc.stdout.read() and native["authority"]=="DENY_ALL"
         and native["structural_checks"]==native["committed"]==native["cold_replayed"]==32,
         "native audit")
    clear = np.zeros_like(t)
    empty,root,back,_ = m.transact(parent,t,seal,clear)
    need(np.array_equal(clear,back) and root==m.empty,"zero recovery")
    d.update(rows=rows,native=native,reset=m.flat(empty),limits=audit.limits([r["cost"] for r in rows]))


def main(args):
    start = clock()
    need(all(os.environ.get(k)=="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS")),
         "single threaded BLAS")
    work = args.work.resolve()
    work.mkdir(parents=True,exist_ok=False)
    code = audit.pins()
    origin = prep.pins(args.vm)
    h = old.historical()
    t,cal = old.warm(h)
    begin = clock()
    binary = old.compile_native(args.source.resolve(),work/"build")
    compiled = clock()
    control,_ = old.order_eval.init(args.weights,args.patch)
    base = control.digest
    model = f.Mother(control)
    del control
    parent,t,_ = model.commit(t)
    seal = model.check(parent,t)
    initial = model.flat(parent)
    negative = f.rejection_cases(model,parent,t,seal)
    h0 = pair.decode(parent,pair.separate(parent))[2]
    controls = pair.controls(model,parent,old.proposed(t,h[14])) if args.mode=="paired" else None
    meter,test,extension = load_meter(work)
    spec = dict(model=digest([code,origin,audit.LEDGER,args.mode,base]),
                head=audit.checksum(old.HERE/"order_editor.py"), weights=base,
                runtime=digest([audit.checksum(binary),extension,old.port.FILES["hia-vm-sources.sha256"],
                                sys.version,np.__version__]),
                host=digest([platform.system(),platform.machine(),platform.release(),os.cpu_count()]),
                baseline=digest(["preserve previous table",base]),observations=digest(h),**cal)
    d = dict(format=audit.FORMAT,mode=args.mode,source=old.port.PIN,code=code,pins=origin,
             ledger=audit.LEDGER,base=base,warm14=initial,warm_hidden=h0,spec=spec,
             negative=negative,controls=controls,meter_test=test,admission=False,
             independent_observer=False,device_actions=0,tracemalloc=False,
             runtime=dict(python=sys.version,numpy=np.__version__,binary=audit.checksum(binary),
                          extension=extension,hia=old.port.FILES["hia-vm-sources.sha256"]))
    ready = clock()
    with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=work) as proc:
        try:
            run(proc,model,h,parent,t,seal,d,meter)
        except BaseException:
            proc.kill()
            raise
    done = clock()
    d.update(journals={f:audit.checksum(work/f) for f in ("learning.journal","learning.witness")},
             peak_python_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
             stages_us=dict(inputs=(begin-start)//1000,compile=(compiled-begin)//1000,
                            setup=(ready-compiled)//1000,execution=(done-ready)//1000))
    need(origin==prep.pins(args.vm) and code==audit.pins() and not tracemalloc.is_tracing(),"drift")
    # Persist the actual run locally even when a later comparison rejects it.
    with (work/"unverified.json").open("xb") as out:
        out.write(f.wire(d)+b"\n")
    audit.verify(d)
    print(f.wire(d).decode())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("sequential","paired"))
    for k in ("source","vm","weights","patch","work"):
        parser.add_argument(k,type=Path)
    main(parser.parse_args())
