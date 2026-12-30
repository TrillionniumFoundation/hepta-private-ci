"""Authority-free, retrospective Q24 Learning/Plasticity adapter for a physical HCSN editor."""
from pathlib import Path
import json,os,sys,tracemalloc,subprocess,platform,time,argparse
import numpy as np
from . import order_editor as o,order_eval,verify_order
from .scale_replay import require
from . import decision_port as port
from .hia_cell_bridge import digest,wire,Q

BASE=HERE=Path(__file__).resolve().parent

def compile_native(root,work):
    for path,data in port.checked(root,"decision_port_sources.sha256"):
        out=work/Path(path).relative_to("codex-rs")
        out.parent.mkdir(exist_ok=True,parents=True)
        out.write_bytes(data)
    (work/"probe/src").mkdir(parents=True)
    (work/"Cargo.toml").write_text(port.WORKSPACE)
    (work/"Cargo.lock").write_bytes((BASE/"decision_port.lock").read_bytes().replace(b"hia-decision",b"hia-plasticity"))
    (work/"probe/Cargo.toml").write_text(port.PROBE.replace("hia-decision","hia-plasticity"))
    (work/"probe/src/main.rs").write_bytes((HERE/"plastic_port.rs").read_bytes())
    subprocess.run(["cargo","build","--locked","-p","hia-plasticity","--target-dir",str(work/"target")],
                   cwd=work,check=True)
    return work/"target/debug/hia-plasticity"


def historical():
    raw=json.loads((BASE/"order_results.json").read_bytes())
    verify_order.verify(raw)
    return [dict(context=r["context"],loss=[v[0] for v in r["replay"][:8]],seal=r["seal"])
            for r in raw["rows"]]


def make(t,row):
    return o.update(t,row["context"],row["loss"])


def proposed(t,row):
    loss=row["loss"]
    require(len(loss)==8 and all(type(x)==int and 0<=x<=320 for x in loss),"input costs")
    x=[v-min(loss) for v in loss]
    rows=[]
    for i in range(4):
        features=[[int(v),u] for v,u in zip(t[i],x,strict=True)]
        _,out=o.hia_action.choose(features,[1,1+3*int(i==row["context"])],0,0)
        rows.append(out)
    result=np.array(rows,dtype=np.int64)
    require(np.array_equal(result,make(t,row)),"VM proposal")
    return result


def diff(t,q,row):
    k=row["context"]
    return int(row["loss"][t[k].argmin()]-row["loss"][q[k].argmin()])


def values(t,q,past,future):
    lost=sum(diff(t,q,row)<0 for row in past)
    forget=lost*1_000_000//len(past)
    delta=diff(t,q,future)
    changed=int((t!=q).sum())*4
    return [1_000_000*int(delta>0),1_000_000-forget,forget,1_000_000,changed<<32],dict(
            next_gain=delta,past=len(past),lost=lost,bytes=changed)


def warm(history):
    table=np.zeros((4,8),dtype=np.int64)
    effects=[]
    for i in range(14):
        child=make(table,history[i])
        effects.append(diff(table,child,history[i+1]))
        table=child
    # Diagnostic event = strict improvement on next case, always-propose forecast = 1.
    negative=sum(v<=0 for v in effects)
    require(negative>0,"missing negative denominator")
    return table,dict(calibration=digest([history[:15],effects]),rejection=digest([v<=0 for v in effects]),
               ece=negative*1_000_000//14,far=negative*1_000_000//negative)


def send(proc,value):
    proc.stdin.write(wire(value)+b"\n")
    proc.stdin.flush()


def read(proc):
    raw=proc.stdout.readline()
    require(raw,"native exit")
    return json.loads(raw)


def run(proc,c,history,spec):
    send(proc,spec)
    t,_=warm(history)
    c.apply(t,np.zeros_like(t))
    initial=c.m.digest()
    log=[]
    rows=[]
    performance=[]
    tracemalloc.start()
    for i in range(14,46):
        case=history[i]
        raw=wire(dict(index=i,case=case,table=t.tolist())).decode()
        send(proc,raw)
        request=read(proc)
        require(request["observation"]==raw,"changed input")
        start=time.monotonic_ns()
        tracemalloc.reset_peak()
        current=tracemalloc.get_traced_memory()[0]
        # Compute the proposal via the HIA VM. Do not send any future row to the encoder.
        row=json.loads(request["observation"])
        old=np.asarray(row["table"],dtype=np.int64)
        q=proposed(old,row["case"])
        before=c.m.digest()
        forward,rec=c.apply(q,old)
        slot=o.decision(forward[row["case"]["context"]].tolist())
        after=c.m.digest()
        c.apply(old,q)
        restored=c.m.digest()
        require(before==restored and after!=before,"failed reversion")
        rss=int(Path("/proc/self/status").read_text().split("VmRSS:",1)[1].split()[0])*1024
        peak=tracemalloc.get_traced_memory()[1]-current
        artifact=digest([request,forward.tolist(),rec,before,restored,after])
        pulse=[Q*int(j==slot) for j in range(9)]
        send(proc,dict(drive=pulse,prediction=pulse,artifact=artifact,request=request["request"],rss=rss,transient=peak))
        record=read(proc)
        require(record["request"]==request["request"] and record["slot"]==slot and
                record["ppm"]==[1_000_000*int(j==slot) for j in range(9)],"native slot")
        # Only an isolated research array is changed. No service receives weights.
        rep,recheck=c.apply(q,old)
        replayed=c.m.digest()
        require(after==replayed and recheck==rec and np.array_equal(rep,q),"restore replay")
        performance.append(dict(elapsed_us=(time.monotonic_ns()-start)//1000,
                   **{k:record[k] for k in ("queue","latency","rss","transient","state","confidence")}))
        trial=dict(ordinal=i-14,request=record["request"],proposed=q.tolist(),before=before,
                   after=after,replayed=replayed,restored=restored)
        log.append((trial,slot))
        t=q
    tracemalloc.stop()
    # Grant the evaluator all 47 historical costs only after all proposals are committed.
    send(proc,wire(history).decode())
    t,_=warm(history)
    evidence=[]
    for i,(trial,slot) in enumerate(log,14):
        q=make(t,history[i])
        v,extra=values(t,q,history[:i+1],history[i+1])
        send(proc,wire(trial).decode())
        check=read(proc)
        require(check["metric_values"]==v,"native metric check")
        evidence.append(check)
        rows.append(dict(case=i,choice=slot,before=trial["before"],after=trial["after"],metric=v,**extra))
        t=q
    checks=read(proc)
    require(proc.wait()==0 and proc.stdout.read()==b"" and checks["authority"]=="DENY_ALL" and
            checks["metric_sums"]==np.array([x["metric"] for x in rows]).sum(0).tolist() and
            checks["structural_checks"]==checks["committed"]==checks["cold_replayed"]==32,"native audit")
    c.apply(np.zeros_like(t),t)
    require(c.m.digest()==c.digest,"final model")
    return dict(base=c.digest,warm14=initial,native=checks,rows=rows,
                run_specific=dict(evidence=digest(evidence),observations=performance))


def verify(report):
    history=historical()
    need=report["native"]
    require(need["authority"]=="DENY_ALL" and report["admission"] is False and
            need["committed"]==need["cold_replayed"]==need["structural_checks"]==len(report["rows"])==32,
            "counts")
    t,_=warm(history)
    prev=report["warm14"]
    for i,r in enumerate(report["rows"],14):
        q=make(t,history[i])
        v,extra=values(t,q,history[:i+1],history[i+1])
        require(r["before"]==prev!=r["after"] and r["case"]==i and
                r["choice"]==int(q[history[i]["context"]].argmin()) and
                r["metric"]==v and all(r[k]==x for k,x in extra.items()),"measurements")
        prev=r["after"]
        t=q


def experiment(args):
    root=args.work.resolve()
    root.mkdir(parents=True,exist_ok=False)
    port.verify_inputs(args.vm.resolve())
    history=historical()
    _,cal=warm(history)
    binary=compile_native(args.source.resolve(),root/"build")
    c,_=order_eval.init(args.weights,args.patch)
    spec=dict(model=digest([port.hashed(HERE/"plastic_port.py"),port.hashed(HERE/"plastic_port.rs"),
                           order_eval.lock(),c.digest]),head=port.hashed(HERE/"order_editor.py"),weights=c.digest,
              runtime=digest([port.hashed(binary),port.FILES["hia-vm-sources.sha256"],sys.version]),
              host=digest([platform.system(),platform.machine(),platform.release(),os.cpu_count()]),
              baseline=digest(["preserve previous table",c.digest]),observations=digest(history),**cal)
    with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=root) as proc:
        try:
            report=run(proc,c,history,spec)
        except BaseException:
            proc.kill()
            raise
    report.update(admission=False,device_actions=0,source=port.PIN,history=digest(history),
                  historical_calibration=cal,editor=spec["model"],independent_observer=False)
    verify(report)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for k in ("source","vm","weights","patch","work"):
        parser.add_argument(k,type=Path)
    print(json.dumps(experiment(parser.parse_args()),indent=2,sort_keys=True,allow_nan=False))

