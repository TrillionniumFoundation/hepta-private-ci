"""Sealed native Decision proposals, exhaustive independent arms and a fresh chosen-arm replay."""
from collections import Counter
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tracemalloc

from decision_cf_browser import BASE, HERE, CASES, STOP, TASKS, FROZEN, validate
sys.path.insert(0,str(BASE))
import decision_port as port
from hia_cell_bridge import observe, need, wire, digest, Q

KINDS=("DecisionRegret","DecisionPropensity","DecisionCoverage","DecisionAbstention","DecisionTaskSuccess")
BROWSER=HERE/"decision_cf_browser.py"


def compile_native(root,work):
    for path,data in port.checked(root,"decision_port_sources.sha256"):
        out=work/Path(path).relative_to("codex-rs")
        out.parent.mkdir(exist_ok=True,parents=True)
        out.write_bytes(data)
    (work/"probe/src").mkdir(parents=True)
    (work/"Cargo.toml").write_text(port.WORKSPACE)
    (work/"Cargo.lock").write_bytes((BASE/"decision_port.lock").read_bytes())
    (work/"probe/Cargo.toml").write_text(port.PROBE)
    (work/"probe/src/main.rs").write_bytes((HERE/"decision_cf.rs").read_bytes())
    subprocess.run(["cargo","build","--locked","-p","hia-decision","--target-dir",str(work/"target")],
                   cwd=work,check=True)
    return work/"target/debug/hia-decision"


def worker(obs,kernel):
    need(set(obs)=={"q","p","nodes"} and len(obs["nodes"])<=STOP,"input shape")
    action,packet=observe(obs,kernel)
    need(action is None or action.text is None,"non-click proposal")
    if packet["kind"]=="pre_vm_abstain":
        slot=STOP
        drive=prediction=[0]*(STOP+1)
    else:
        need(packet["kind"]=="hia","unknown execution")
        d,p=packet["drive_q24"],packet["prediction_q24"]
        need(len(d)==len(p)==len(obs["nodes"])>0,"score count")
        slot=STOP if packet["index"]<0 else packet["index"]
        best=max(d)
        stop=best+Q//2048 if best>=100*(Q//2048) and d.count(best)>1 else 0
        need(stop<=8*Q,"out of range")
        drive=d+[0]*(STOP-len(d))+[stop]
        prediction=p+[0]*(STOP+1-len(p))
    need((action is None)==(slot==STOP),"unexpected abstention")
    return dict(drive=drive,prediction=prediction,artifact=digest([obs,packet])),slot,packet["kind"]=="hia"


def send(proc,obj):
    proc.stdin.write(wire(obj)+b"\n")
    proc.stdin.flush()


def read(proc):
    line=proc.stdout.readline()
    need(bool(line),"native port terminated early")
    return json.loads(line)


def predict(proc,inputs,kernel,spec):
    send(proc,spec)
    records=[]
    tracemalloc.start()
    try:
        for obs in inputs:
            raw=wire(obs).decode()
            need(len(raw.encode())<=1536,"byte capacity")
            send(proc,raw)
            request=read(proc)
            need(request["observation"]==raw,"Q24 mismatch")
            tracemalloc.reset_peak()
            before=tracemalloc.get_traced_memory()[0]
            reply,slot,vm=worker(json.loads(request["observation"]),kernel)
            transient=tracemalloc.get_traced_memory()[1]-before
            rss=int(Path("/proc/self/status").read_text().split("VmRSS:",1)[1].split()[0])*1024
            send(proc,dict(reply,request=request["request"],rss=rss,transient=transient))
            record=read(proc)
            need(record["request"]==request["request"] and record["slot"]==slot,"native selection")
            need(record["ppm"]==[1_000_000*int(i==slot) for i in range(STOP+1)],"native propensity")
            records.append(dict(record,artifact=reply["artifact"],vm=vm))
    finally:
        tracemalloc.stop()
    return records


def metric_row(row):
    """Independent recomputation from original browser terminals and selected native slot."""
    n=row["nodes"]
    need(type(n) is int and 0<=n<=STOP,"node count")
    arms=row["first"]
    need([a["slot"] for a in arms]==[*range(n),STOP],"missing or duplicated arm")
    need(wire(arms)==wire(row["second"]),"nonrepeatable reward")
    for a in arms:
        need(set(a)=={"slot","obs","raw","done","timeout"} and type(a["slot"]) is int and
             a["obs"]==row["observation"] and a["done"] is True and type(a["raw"]) is int and
             a["raw"] in (-1,1) and type(a["timeout"]) is bool,"missing terminal")
        need(not a["timeout"] or a["raw"]==-1,"timeout value")
        need(a["slot"]!=STOP or a["timeout"],"no-click must wait")
    selected=row["slot"]
    need(type(selected) is int and selected in [a["slot"] for a in arms],"illegal selection")
    actual=row["actual"]
    need(wire(actual)==wire(arms[-1 if selected==STOP else selected]),"chosen arm differs")
    need(row["policy"]==[1_000_000*int(i==selected) for i in range(STOP+1)],"policy mismatch")
    values=[(max(a["raw"] for a in arms)-actual["raw"])*(1<<32),row["policy"][selected],
            int(selected!=STOP)*1_000_000,int(selected==STOP)*1_000_000,int(actual["raw"]==1)*1_000_000]
    return values


def summarize(rows):
    need([(r["task"],r["seed"]) for r in rows]==list(CASES),"case denominator or ordering")
    def group(items):
        vals=[metric_row(r) for r in items]
        need(all(wire(v)==wire(r["values"]) for v,r in zip(vals,items,strict=True)),"metric mismatch")
        return dict(n=len(items),metric_sums=dict(zip(KINDS,map(sum,zip(*vals)),strict=True)),
                    successes=sum(r["actual"]["raw"]==1 for r in items),
                    first_visible_successes=sum(r["first"][0]["raw"]==1 for r in items),
                    abstain_successes=sum(r["first"][-1]["raw"]==1 for r in items),
                    attainable_successes=sum(any(a["raw"]==1 for a in r["first"]) for r in items),
                    each_pass_arms=sum(len(r["first"]) for r in items),
                    each_pass_timeouts=sum(a["timeout"] for r in items for a in r["first"]),
                    vm_calls=sum(r["vm"] for r in items))
    return dict(total=group(rows),tasks={t:group([r for r in rows if r["task"]==t]) for t in TASKS})


def join(proc,observations,records,first,second,chosen):
    rows=[]
    receipts=[]
    for i,((task,seed),obs,r,a,b,c) in enumerate(zip(CASES,observations,records,first,second,chosen,strict=True)):
        need(len(c)==1,"chosen count")
        row=dict(task=task,seed=seed,observation=digest(obs),nodes=len(obs["nodes"]),
                 slot=r["slot"],policy=r["ppm"],vm=r["vm"],artifact=r["artifact"],
                 first=a,second=b,actual=c[0])
        values=metric_row(row)
        # Rust parses and independently verifies the entire triangle for this exact request.
        trial=dict(first=a,second=b,actual=c[0],request=r["request"],ordinal=i)
        send(proc,wire(trial).decode())
        reply=read(proc)
        need(values==reply["metric_values"],"native and host measurements disagree")
        rows.append(dict(row,values=values))
        receipts.append(reply)
    final=read(proc)
    need(proc.wait()==0 and proc.stdout.read()==b"","native termination")
    need(len({r["record"] for r in receipts})==len(CASES),"duplicate subject")
    return rows,final,digest(receipts)


def verify(rows,report):
    stats=summarize(rows)
    native=report["native"]
    need(wire(report["statistics"])==wire(stats) and report["rows"]==digest(rows),"report mismatch")
    need(report["formal_admission"] is False and native["authority"]=="DENY_ALL","authority mismatch")
    need(all(native[k]==len(CASES) for k in ("calls","committed","cold_replayed","structural_checks",
        "cross_case_rejections","vm_only_rejections","stale_evidence_rejections")),"native count")
    need(native["missing_metric_rejections"]==5*len(CASES),"deletion controls")
    need(native["metric_sums"]==list(stats["total"]["metric_sums"].values()),"sums mismatch")
    need(all(native[k] is True for k in ("wrong_family_rejected","wrong_journal_frontier_rejected",
        "ece_fixture_rejected","far_fixture_rejected")),"negative controls")
    need(report["protocol"]==FROZEN and report["commit"]==port.PIN,"version mismatch")
    expected=[("snapshot",len(CASES)),("exhaustive",stats["total"]["each_pass_arms"]),
              ("exhaustive",stats["total"]["each_pass_arms"]),("selected",len(CASES))]
    need([(v["kind"],v["calls"]) for v in report["browser"]]==expected,"browser totals")
    for b,data in zip(report["browser"][1:],[[r["first"] for r in rows],[r["second"] for r in rows],
                                             [[r["actual"]] for r in rows]],strict=True):
        need(b["digest"]==digest(data),"browser output mismatch")


def run(args):
    work=args.work.resolve()
    work.mkdir(exist_ok=False,parents=True)
    pages=args.html.resolve()
    validate(pages)
    kernel,vm_files=port.verify_inputs(args.vm.resolve())
    binary=compile_native(args.source.resolve(),work/"build")
    instruments={k:port.hashed(HERE/k) for k in ("decision_cf.py","decision_cf_browser.py","decision_cf.rs")}
    model=digest([port.probe.FROZEN,port.STEM,FROZEN,instruments])
    old=json.loads((BASE/"decision_port_results.json").read_bytes())["results"]["in_sample"]
    calls=[]
    def browser(kind,name):
        out=work/(name+".json")
        cmd=[sys.executable,"-B",str(BROWSER),kind,str(pages),str(out)]
        if kind!="snapshot":
            cmd+=["--observations",str(work/"observations.json")]
        if kind=="selected":
            cmd+=["--slots",str(work/"slots.json")]
        meta=json.loads(subprocess.check_output(cmd))
        calls.append(meta)
        print(kind,meta["count"],meta["calls"],flush=True)
        value=json.loads(out.read_bytes())
        need(meta["digest"]==digest(value) and len(value)==len(CASES),"browser output integrity")
        return value
    observations=browser("snapshot","observations")
    need(all(set(o)=={"q","p","nodes"} and len(o["nodes"])<=STOP for o in observations),
         "incomplete snapshots or candidate overflow; keep all 50 cases and block complete scoring")
    spec=dict(model=model,head=port.probe.FROZEN["policy.py"],weights=port.probe.FROZEN["weights.json"],
              runtime=digest([port.hashed(binary),port.FILES["hia-vm-sources.sha256"],sys.version]),
              host=digest([platform.system(),platform.machine(),platform.release(),os.cpu_count()]),
              baseline=digest(port.probe.FROZEN),observations=digest(observations),**old)
    with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=work) as proc:
        try:
            records=predict(proc,observations,kernel,spec)
            slots=[r["slot"] for r in records]
            (work/"slots.json").write_bytes(wire(slots))
            seal=digest([spec["observations"],slots,[r["artifact"] for r in records]])
            (work/"sealed.sha256").write_text(seal+"\n")
            print("Native decisions sealed",len(slots),seal,flush=True)
            # No arm is run before all native decisions have committed.
            first=browser("exhaustive","first")
            second=browser("exhaustive","second")
            chosen=browser("selected","selected")
            need((work/"slots.json").read_bytes()==wire(slots),"changed slots")
            rows,final,root=join(proc,observations,records,first,second,chosen)
        except BaseException:
            proc.kill()
            raise
    report=dict(schema="research.decision.exhaustive.v1",commit=port.PIN,protocol=FROZEN,instruments=instruments,
                vm_files=vm_files,model=model,calibration=old,browser=calls,rows=digest(rows),
                selection_seal=seal,native=final,role_receipts_run_specific=root,statistics=summarize(rows),
                formal_admission=False)
    verify(rows,report)
    (work/"decision_cf_rows.jsonl").write_bytes(b"".join(wire(row)+b"\n" for row in rows))
    (work/"decision_cf_results.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report["statistics"]["total"],sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--vm",type=Path)
    parser.add_argument("--html",type=Path)
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    if args.verify:
        data=[json.loads(line) for line in (args.work/"decision_cf_rows.jsonl").read_bytes().splitlines()]
        verify(data,json.loads((args.work/"decision_cf_results.json").read_bytes()))
        print("Verified all 50 observation rows against the recorded local summary.")
    else:
        run(args)
