"""Offline Android UI runner. Scoring starts only after sealing the traces."""
import os,sys,tempfile,subprocess,json
from collections import Counter,defaultdict
from contextlib import contextmanager
from pathlib import Path
from votes import Reader,check
HERE=Path(__file__).resolve().parent
PREV=HERE.parent/"action_mobile_read"
sys.path.insert(0,str(PREV))
from run import prepare,compile_native,pack,digest,locked,oracle,CASES,BAD
CONDITIONS=("stable","move","late","missing","duplicate","disabled","wrong_listener","discord",
            "coherent_error","image_error","image_damage","image_alias","journal_error","journal_alias",
            "journal_absent","joint_text_image","joint_text_journal","joint_image_journal","joint_all",
            "different_errors","shared_binding")
ARMS=("hia","direct","strict","legacy","pair","no_id","stop")


@contextmanager
def activity(files):
    with tempfile.TemporaryDirectory() as temp:
        home=Path(temp)
        (home/"classes").mkdir()
        env=dict(PATH=os.environ["PATH"],HOME=temp,TMPDIR=temp,LANG="C.UTF-8")
        cp=os.pathsep.join(str(x) for x in files)
        java=["java","-Xmx1400m","-Djava.awt.headless=true","-Duser.home="+temp,"-Djava.io.tmpdir="+temp]
        build=java+[str(PREV/"Compile.java"),"-proc:none","-classpath",cp,"-d",str(home/"classes"),
                    str(HERE/"StateActivity.java"),str(HERE/"StateTest.java")]
        subprocess.run(build,check=True,cwd=home,env=env,timeout=120)
        cmd=java+["-Drobolectric.offline=true","-Drobolectric.dependency.dir="+str(files[0].parent),
                  "-cp",str(home/"classes")+os.pathsep+cp,"org.junit.runner.JUnitCore","lab.crosscheck.StateTest"]
        with subprocess.Popen(cmd,cwd=home,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              text=True,encoding="utf8") as p:
            def exchange(command):
                if command is not None:
                    p.stdin.write(command+"\n")
                    p.stdin.flush()
                messages=[]
                while True:
                    msg=p.stdout.readline()
                    if not msg:raise RuntimeError("activity stopped: "+" ".join(messages)[:700])
                    if "@VIEW " in msg:return msg.split("@VIEW ",1)[1].strip()
                    messages.append(msg.strip())
            try:
                check(exchange(None)=="READY","Android UI")
                yield exchange
                tail,_=p.communicate("EXIT\n",timeout=30)
                check(p.returncode==0 and "OK (1 test)" in tail,"JUnit")
            finally:
                if p.poll() is None:p.kill()


def lock():
    raw=(HERE/"LOCK.json").read_bytes()
    for k,v in json.loads(raw).items():
        check(digest((HERE/k).read_bytes())==v,"changed source "+k)
    for k,v in json.loads((PREV/"LOCK.json").read_bytes()).items():
        check(digest((PREV/k).read_bytes())==v,"changed dependency "+k)
    return digest(raw),locked()


def trials():
    for cond in CONDITIONS:
        for batch in range(3):
            for i,q in enumerate(CASES):
                yield cond,batch,i,q
    for i,q in enumerate(BAD):
        yield "outside",0,i,q


def issue(command,c):
    scene,batch,i,q=c
    setup="stable" if scene=="outside" else scene
    raw=command(setup+" "+str(batch))
    visible=[raw]
    def act(s):
        check(s=="READ" or (len(s)<=7 and len(s.split())==2 and all(v.isdecimal() for v in s.split())),"coordinates only")
        visible.append(command(s))
        return visible[-1]
    return raw,visible,act


def one(c,arm,command,native):
    scene,batch,i,query=c
    raw,views,send=issue(command,c)
    model=Reader(arm,native)
    value,why=model.run(query,raw,send)
    check(command("END")=="RESET "+str(len(model.hops)),"click count and actual recovery")
    return dict(condition=scene,i=i,batch=batch,arm=arm,result=value,why=why,events=model.hops,
                retries=model.retries,moves=model.moves,calls=model.calls,products=model.products,
                views=views,channel_values=model.panels)


def truth(row,base):
    if row["condition"]=="outside":return None
    i=row["i"]
    return base[i]+(0,3,1+((13*i+7)%17))[row["batch"]]


def observe(row):
    return {k:v for k,v in row.items() if k not in ("condition","batch","arm","calls")}


def summarize(rows,base):
    summary=defaultdict(lambda:defaultdict(Counter))
    totals=defaultdict(Counter)
    examples={}
    paired={}
    diff=[]
    equal=[]
    by_batch=defaultdict(lambda:defaultdict(Counter))
    for r in rows:
        k,a,i,b=r["condition"],r["arm"],r["i"],r["batch"]
        gold=truth(r,base)
        flag="refused" if r["result"] is None else "correct" if r["result"]==gold else "wrong"
        z=Counter(n=1,back=1,touches=len(r["events"]),observations=len(r["views"]),
                  retries=r["retries"],moves=r["moves"],hia_calls=r["calls"],correct=0,wrong=0,refused=0,
                  journals=sum(x[0]=="Journal" for x in r["events"]))
        z[flag]+=1
        z["utility"]=z["correct"]-4*z["wrong"]
        totals[a].update(z)
        summary[k][a].update(z)
        by_batch[str(b)][a][flag]+=1
        if a=="hia":
            primary=observe(r)
            if i==0 and b==0 and k in ("coherent_error","image_alias","joint_image_journal","shared_binding"):
                examples[k]=r
        if a=="direct" and observe(r)!=primary:diff.append([k,i,b])
        if (k,b) in (("stable",1),("joint_all",0)):
            if k=="stable":paired[a,i]=(observe(r),gold)
            else:
                left,target=paired[a,i]
                if target!=gold and left==observe(r):
                    equal.append([a,i,target,gold,digest(pack(left))])
                if i==0 and a=="strict":examples["twin_strict"]=r
    return dict(suite=summary,totals=totals,by_batch=by_batch,examples=examples,differences=diff,
                indistinguishable=equal)


def run(jars,deps):
    seal,old=lock()
    files=prepare(jars)
    native,proof=compile_native(deps)
    rows=[]
    with activity(files) as exchange:
        for c in trials():
            for arm in ARMS:
                rows.append(one(c,arm,exchange,native))
            if len(rows)%168==0:print(len(rows),file=sys.stderr,flush=True)
    check(len(rows)==3556,"denominator")
    trace=digest(pack(rows))
    base=oracle()
    return dict(records=len(rows),trace=trace,lock=seal,head=old,native_table=proof["table"],
                runtime=dict(framework="Android 15",api=35,host="JVM Robolectric 4.14.1",jars=len(files)),
                **summarize(rows,base))

if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],sys.argv[2]),sort_keys=True,indent=2))
