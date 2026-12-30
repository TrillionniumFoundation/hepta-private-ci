"""Thirteen real V9 worker lifetimes. Private scratch DB must be in a new directory."""
import json
import sqlite3
from pathlib import Path
from time import monotonic_ns
import subprocess
import sys
from contextlib import closing
from hashlib import sha256
if __package__:
    from . import hia_generation_controls as c, hia_generation_schedule as scenarios
    from . import hia_generation_storage as db
else:
    import hia_generation_controls as c, hia_generation_schedule as scenarios
    import hia_generation_storage as db

g,l=c.g,c.l
HERE=Path(__file__).resolve().parent


def run_worker(vm,folder,path):
    command=json.load(sys.stdin)
    pins,plan,parent,program,core=c.compile_core(vm,folder)
    cid=g.f.identity(core)
    def run(method,live,request):
        return g.transition(core,method,live,request)
    def read(opened):
        out,stats=g.e.sweep(core,opened[1:])
        expected=g.e.b.b.tensor(parent,opened[1:])
        l.need(g.e.np.array_equal(out,expected),"logical table")
        return dict(stats=stats,table=g.e.fp(out))
    db.session(path,cid,plan,command["anchor"],command["pending"],command["stage"],run,read)


def run(vm,folder,job):
    job.mkdir()
    path=job.resolve()/"journal.db"
    pins,plan,parent,program,reference=c.compile_core(vm,folder)
    cid=g.f.identity(reference)
    anchor=l.origin(cid,plan)
    pending=None
    evidence=[]
    start=monotonic_ns()
    for index,(phase,commands) in enumerate(scenarios.STAGES):
        args=[sys.executable,"-B","-W","error",str(Path(__file__).resolve()),"worker",vm,folder,path]
        payload=l.canon(dict(stage=index,anchor=anchor,pending=pending))
        result=subprocess.run(args,input=payload,text=True,stdout=subprocess.PIPE)
        code={"before":73,"after":74,"close":0}[phase]
        l.need(result.returncode==code,"unexpected process outcome")
        note=json.loads(result.stdout)
        l.need(note["stage"]==index and note["phase"]==phase and note["core"]==cid,"worker identity")
        if code==0:
            anchor=note["candidate_head"]
            pending=None
        else:
            l.need(len(commands)==1,"single outstanding request")
            pending=commands[0]
        evidence.append(dict(exit_code=code,**note))
        print("worker",index,code,note["opened"],note["recovery"],file=sys.stderr,flush=True)
    elapsed=monotonic_ns()-start
    with closing(db.connect(path)) as con:
        con.execute("BEGIN IMMEDIATE")
        head,history,seen,mode=db.recover(con,cid,plan,anchor,None)
        entries=[json.loads(body) for body, in con.execute("SELECT body FROM events ORDER BY seq")]
        con.execute("COMMIT")
    l.need(head==anchor and pending is None and mode=="at_anchor","closed loop")
    tests,expected=scenarios.simulate(plan,cid)
    l.need(entries==expected and len(entries)==len(seen)==11,"durable records")
    for ix,(obs,ref) in enumerate(zip(evidence,tests,strict=True)):
        l.need(obs["phase"]==ref["phase"] and
               [{k:v for k,v in row.items() if k!="ticks"} for row in obs["rows"]]==ref["rows"],"trace")
        before=tests[ix-1]["final"] if ix else l.ZERO
        l.need(obs["opened"]==before and obs["recovery"]==("exact_pending" if ix==2 else "at_anchor"),
               "reopened state")
    faults=db.bad_databases(path,cid,plan,anchor)
    code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in
          ("hia_generation.py","hia_generation_schedule.py","hia_generation_storage.py",
           "hia_generation_eval.py","hia_generation_logic.py","hia_generation_controls.py")}
    return dict(schema="hia.generation.replay.v1",source=pins,code=code,core=cid,root=l.origin(cid,plan),
                history=history,tip=head,records=l.fp(entries),journal_bytes=path.stat().st_size,
                sqlite=sqlite3.sqlite_version,workers=evidence,elapsed_ns=elapsed,storage_faults=faults,
                physical_trunk_rerun=False,production=False,device_actions=0)


if __name__=="__main__":
    if sys.argv[1]=="worker":
        run_worker(*map(Path,sys.argv[2:]))
    else:
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
