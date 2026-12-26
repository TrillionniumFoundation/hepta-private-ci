"""Mask read-only observations, execute three real device processes and seal actions before scoring."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import resource
import subprocess
import sys
from time import process_time_ns,perf_counter_ns

from . import cell,population as pop,observe,peer

check=cell.check
HERE=pop.HERE
ROLES=("gpt","claude","o4","mix0","mix1","mix2")
FILES=("PLAN.md","__init__.py","trained.json","population.py","observe.py","peer.py",
       "act.py","score.py","test_panel.py","../student_teacher_lines/gateway.py",
       "../student_teacher_fresh/sources.json","../../recheck/exposure.json")


def clock():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return process_time_ns(),perf_counter_ns(),round((r.ru_stime+r.ru_utime)*1e9)


def elapsed(tick):
    return [x-y for x,y in zip(clock(),tick,strict=True)]


def identities():
    train=json.loads((HERE/"trained.json").read_bytes())
    for k,v in train["files"].items():
        check(sha256((HERE/k).read_bytes()).hexdigest()==v)
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def setup(seed,repo):
    files=identities()
    exposure=pop.exclude(repo,seed)
    env=pop.u.environment(repo)
    train=json.loads((HERE/"trained.json").read_bytes())
    check(train["terms"]==list(cell.TERMS))
    heads=train["models"]
    return dict(files=files,exposure=exposure,trained=sha256((HERE/"trained.json").read_bytes()).hexdigest(),
                seed=sha256((seed+"\n").encode()).hexdigest()),heads,env


def observations(seed,start,n,env,idents):
    records=[[[[] for _ in range(n)] for _ in range(4)] for _ in pop.MODES]
    for i in range(n):
        for t in range(4):
            for who in range(3):
                for index in range(2):
                    req=pop.new(seed,start+i,t,who,bool(index),env)
                    features,ids=observe.observe(req,env)
                    for value in (req.owner,*ids):
                        check(value not in idents)
                        idents.add(value)
                    records[index][t][i].append(features)
                    if index==0:
                        # Replace only the cue. The identical roster and feature observation are reused.
                        records[2][t][i].append(bytes([peer.NO_CLUE,features[1]]))
    return records


def centralized(observation,past,all_past,arms):
    # Independent direct recomputation from all old and current observations, no worker calls.
    tag,props=observation
    def status(key):
        active=[bool(key&(8<<j)) for j in range(3) if key>>j&1]
        return (1 if active[0] else -1)*(16 if len(active)>1 else 1) if len(set(active))==1 else 0
    def evidence(history):
        v=list(map(status,history))
        exact={x for x in v if abs(x)==16}
        check(len(exact)<=1)
        return next(iter(exact)) if exact else sum(v)
    local,shared=evidence(past),evidence(all_past)
    votes=[arms[x]["signs"][tag] if tag<4 else 0 for x in ROLES]
    directions=([shared+v for v in votes]+[local+v for v in votes[3:]]+votes[3:]+
                [shared,local,0,shared if abs(shared)==16 else 0,{0:1,1:1,2:-1,3:-1,4:0}[tag]])
    options=[i for i in range(3) if props&(1<<i)]
    def choose(score):
        if len(options)==1 or status(props)!=0:
            return sum(1<<i for i in options)
        for i in options:
            if not score or (score>0)==bool(props&(8<<i)):
                return 1<<i
        raise ArithmeticError("no eligible line")
    return bytes(map(choose,directions)),status(props),shared


def execute(panel,workers,heads,out,checks,ledger):
    width=len(panel[0])
    local=[[[] for _ in workers] for _ in range(width)]
    all_seen=[[] for _ in range(width)]
    joint=[0]*width
    for t,block in enumerate(panel):
        for who,worker in enumerate(workers):
            frame=bytearray()
            for i,triple in enumerate(block):
                frame+=triple[who]
                if t:
                    frame.append(joint[i]+peer.BIAS)
            worker.stdin.write(frame)
            worker.stdin.flush()
            ledger["dispatch"]+=len(frame)
            checks["input"].update(frame)
        unit=len(peer.NAMES)+int(t<3)
        answers=[]
        for worker in workers:
            value=worker.stdout.read(width*unit)
            check(len(value)==width*unit)
            ledger["reply"]+=len(value)
            checks["outputs"].update(value)
            answers.append(value)
        for i,triple in enumerate(block):
            hints=[]
            for who,obs in enumerate(triple):
                result=answers[who][i*unit:(i+1)*unit]
                expected,signal,central=centralized(obs,local[i][who],all_seen[i],heads)
                check(central==joint[i] and result[:len(expected)]==expected)
                if t<3:
                    check(result[-1]==signal+peer.BIAS)
                    hints.append(result[-1]-peer.BIAS)
                out.extend(expected)
                local[i][who].append(obs[1])
                checks["observations"].update(obs)
            all_seen[i].extend(row[1] for row in triple)
            if t<3:
                joint[i]=peer.update((joint[i],*hints))


def sample(dry):
    seed=pop.DRY if dry else pop.u.parse((HERE/"seed.txt").read_bytes())
    return (seed,8,8) if dry else (seed,pop.N,64)


def run(dry,repo):
    tick=clock()
    seed,count,width=sample(dry)
    config,heads,env=setup(seed,repo)
    costs={"setup":elapsed(tick)}
    marker=clock()
    check(count%width==0)
    models=b"".join(bytes.fromhex(heads[name]["frame"]) for name in ROLES)
    header=b"TB"+bytes([width,count//width])+models
    check(len(header)==10)
    ledger=Counter()
    checks={k:sha256() for k in ("input","outputs","observations")}
    seen=set()
    out=bytearray()
    workers=[]
    try:
        for who in range(3):
            proc=subprocess.Popen([sys.executable,"-B","-m",__package__+".peer"],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            workers.append(proc)
            proc.stdin.write(header)
            proc.stdin.flush()
            checks["input"].update(header)
            ledger["header"]+=len(header)
        costs["launch_and_write"]=elapsed(marker)
        for start in range(0,count,width):
            marker=clock()
            batch=observations(seed,start,width,env,seen)
            for name,z in zip(("observe_cpu","observe_wall"),elapsed(marker)):
                costs[name]=costs.get(name,0)+z
            marker=clock()
            for panel in batch:
                execute(panel,workers,heads,out,checks,ledger)
            for name,z in zip(("execute_and_compare_cpu","execute_and_compare_wall"),elapsed(marker)):
                costs[name]=costs.get(name,0)+z
        for proc in workers:
            proc.stdin.close()
            check(not proc.stdout.read(1))
            proc.stdout.close()
            check(proc.wait()==0)
    finally:
        for proc in workers:
            if proc.poll() is None:
                proc.terminate()
                proc.wait()
    rows=count*12*3
    check(len(seen)==count*12*2*5 and len(out)==rows*len(peer.NAMES))
    check(ledger["header"]==30 and ledger["dispatch"]==rows*2+count*27)
    check(ledger["reply"]==len(out)+count*27)
    check(config["files"]==identities())
    config.update(groups=count,width=width,methods=peer.NAMES,modes=pop.MODES,peers=3,rounds=4,
        read_only_profiles=count*24,read_only_details=count*72,unique_identifiers=len(seen),
        logical_profiles=rows,logical_details=rows*3,actions=len(out),digest=sha256(out).hexdigest(),
        frames=dict(ledger),stream={k:v.hexdigest() for k,v in checks.items()},
        sync_per_group=18,projected_observation_bytes=2,standalone_model_bytes_to_3=3)
    costs["total"]=elapsed(tick)
    return config,bytes(out),costs


def inputs():
    check(len(sys.argv)==4 and sys.argv[1] in ("dry","formal"))
    return sys.argv[1]=="dry",Path(sys.argv[2]),Path(sys.argv[3])


def emit(path,result,times):
    with path.open("x") as dest:
        print(json.dumps(times,indent=2,sort_keys=True),file=dest)
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    dry,output,repo=inputs()
    lock,_,runtime=run(dry,repo)
    emit(output,lock,runtime)
