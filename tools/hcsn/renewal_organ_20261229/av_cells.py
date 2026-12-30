"""Compare the actual 18 learned children with native Cell decisions across a process boundary.
The Cell's authority remains DENY_ALL. Qt replay is independently authorized by the synthetic fixture.
"""
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256
import json,sys,subprocess,os,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_rust as native
w=native.world
b=w.b
check=b.require
Q=1<<24
F=1<<37


def process(binary,directory,generation,permutation,events,need_ok=True):
    request=dict(generation=generation,permutation=permutation,events=events)
    env=dict(os.environ,TMPDIR=str(Path(directory).parent))
    r=subprocess.run([str(binary)],cwd=directory,env=env,input=json.dumps(request).encode(),
                     timeout=180,capture_output=True)
    d=json.loads(r.stdout)
    check(r.returncode==(0 if need_ok else 2) and d['ok']==need_ok,d.get("error") or "exit mismatch")
    return d


def replay(binary,root,generation,perm,pitches,counts,trace):
    d=Path(root)/str(generation)
    d.mkdir(mode=0o700)
    events=[dict(id=i+1,pitch=t) for i,t in enumerate(pitches)]
    cut=len(events)//2
    def call(seq):
        return process(binary,d,generation,perm,seq)
    left=call(events[:cut])
    # A second process replays the last operation and processes the remainder.
    right=call(events[cut-1:])
    end=call([])
    check(left['final']==right['initial'] and right['final']==end['initial']==end['final'],"cold snapshot")
    check(left['calls']==cut and right['calls']==len(events)-cut and end["calls"]==0,"new work")
    check(left['head_digest']==right['head_digest']==end['head_digest'],"weights")
    prior=left['rows'][-1]
    duplicate=right['rows'][0]
    check(duplicate["replayed"] and not prior["replayed"] and
        all(prior[k]==duplicate[k] for k in ('id','after','before','icon','model_output_digest')),"replay")
    counts["restart_boundaries"]+=2
    counts["duplicates_without_inference"]+=1
    tau=left['tau_us']
    prev=None
    last=0
    chain='0'*64
    for j,(ev,row) in enumerate(zip(events,left['rows']+right['rows'][1:],strict=True)):
        direct=perm[ev["pitch"]]
        drive=[Q*int(i==direct) for i in range(1,9)]
        expected_prediction=[v//F for v in prev] if prev is not None else [0]*8
        tick=row["at_micros"]
        dt=tick-last
        check(dt==4_000_000 and tau==1_500_000,"time")
        check(row["before"]==chain and not row["replayed"] and not row['deadline_exceeded'],"transition")
        check(row["drive_q24"]==drive and row['prediction_q24']==expected_prediction,"readout")
        check(row["authority"]=="DENY_ALL" and row["id"]==row["revision"]==ev["id"],"authority")
        check(row["pitch"]==ev["pitch"] and row["direct_icon"]==direct,"address")
        prev=[x*F for x in drive] if prev is None else [
             (tau*y+dt*x*F)//(tau+dt) for x,y in zip(drive,prev,strict=True)]
        q=[v//F for v in prev]
        check(q.index(max(q))+1==direct and q.count(max(q))==1,"unique argmax")
        check(row['icon']==direct and row['matched'],"cell decision")
        if j+1 in (cut,len(events)):
            target=left['final'] if j+1==cut else right["final"]
            check(target['trace_q24']==q and list(map(int,target['trace_q61']))==prev and
                  row['after']==target['checkpoint'],"precision")
            counts["q61_elements"]+=len(q)
        last=tick
        chain=row["after"]
        counts["decisions"]+=1
        trace.update(bytes([generation,row['pitch'],direct])+b''.join(x.to_bytes(8,'big') for x in prev))
    counts["journal_bytes"]+=sum(f.stat().st_size for f in d.iterdir())


def run(kit,projector,binary):
    logs=Counter()
    history=sha256()
    groups=defaultdict(list)
    columns={}
    old=w.process
    def inspect(path,frames):
        answer=old(path,frames)
        for row in answer['out']:
            v=w.p.unframe(row)
            k=v[1]+1
            check(columns.setdefault(k,v[2:9])==v[2:9],"inconsistent rows")
            sounds=b.tones.unpack(v[9])
            for pos in v[25:35]:
                if pos:
                    groups[k].append(sounds[pos-1][0])
        return answer
    try:
        w.process=inspect
        report=native.verify(kit,projector)
    finally:
        w.process=old
    check(report==json.loads((ROOT/'results/av_rust.json').read_bytes()),"frozen task")
    check(sorted(groups)==list(range(1,19)),"children")
    with tempfile.TemporaryDirectory(dir='/dev/shm') as scratch:
        for k in sorted(groups):
            replay(binary,scratch,k,columns[k],groups[k],logs,history)
            logs['children']+=1
    check(logs["decisions"]==report["metrics"]["actual_clicks"],"length")
    return dict(metrics=logs,decision_state_digest=history.hexdigest(),journal="tmpfs",
                cell_authority="DENY_ALL",external_service_actions=0,
                rust_source=sha256((ROOT/'av_cell.rs').read_bytes()).hexdigest())


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as td:
        os.environ["XDG_RUNTIME_DIR"]=td
        print(json.dumps(run(*(Path(x).resolve() for x in sys.argv[1:])),sort_keys=True,indent=2))
