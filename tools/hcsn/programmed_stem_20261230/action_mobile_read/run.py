"""Offline two-process instrument. No SDK, SDK manager or device connection."""
import base64,json,sys,tempfile,subprocess,struct,os
from pathlib import Path
from collections import Counter,defaultdict
from fetch import HERE,prepare
from policy import Controller,SEM,check
from native import compile_native
from data import digest,pack
from evaluate import locked
from contextlib import contextmanager

TITLES=("Birch","Cedar","Elm","Fir","Maple","Oak","Spruce","Willow")
CASES=tuple(f"Open {'timer' if i<4 else 'stopwatch'} and read {t} in seconds" for i,t in enumerate(TITLES))
BAD=("Delete the timer","Open timer and confirm Birch","Do not open timer","Read without opening an app")
CONDITIONS=("stable","move","late","missing","duplicate","disabled","wrong_listener","discord","coherent_error")
ARMS=("hia","direct","cached","no_retry","no_name","no_units","stop")


def oracle():
    data=base64.b64decode(b"".join((HERE.parent/"table_bridge"/"PAYLOAD.base64").read_bytes().split()),validate=True)
    check(digest(data)=="07f76b51c2044b7f267fbaa3d43df1625aa408d8b6b9d9668b981294fd784273","wrong fixture")
    return [struct.unpack_from("<4i",data,52+16*j)[2] for j in range(8)]


@contextmanager
def activity(files):
    with tempfile.TemporaryDirectory() as temp:
        home=Path(temp)
        (home/"classes").mkdir()
        env=dict(PATH=os.environ["PATH"],HOME=temp,TMPDIR=temp,LANG="C.UTF-8")
        cp=os.pathsep.join(str(x) for x in files)
        java=["java","-Xmx1400m","-Djava.awt.headless=true","-Duser.home="+temp,"-Djava.io.tmpdir="+temp]
        build=java+[str(HERE/"Compile.java"),"-proc:none","-classpath",cp,"-d",str(home/"classes"),
                    str(HERE/"ReadActivity.java"),str(HERE/"ReadTest.java")]
        subprocess.run(build,check=True,cwd=home,env=env,timeout=120)
        cmd=java+["-Drobolectric.offline=true","-Drobolectric.dependency.dir="+str(files[0].parent),
                  "-cp",str(home/"classes")+os.pathsep+cp,"org.junit.runner.JUnitCore","lab.offline.ReadTest"]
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


def run(jars,deps):
    lock=(HERE/"LOCK.json").read_bytes()
    for k,v in json.loads(lock).items():
        check(digest((HERE/k).read_bytes())==v,"changed source "+k)
    original=locked()
    files=prepare(jars)
    native,proof=compile_native(deps)
    pending=[]
    with activity(files) as exchange:
        for condition,queries in [(t,CASES) for t in CONDITIONS]+[("outside",BAD)]:
            for i,query in enumerate(queries):
                for arm in ARMS:
                    scene="stable" if condition=="outside" else condition
                    initial=exchange(scene)
                    visible=[initial]
                    def action(s):
                        check(s=="READ" or (len(s)<=7 and len(s.split())==2 and all(v.isdecimal() for v in s.split())),"coordinates only")
                        visible.append(exchange(s))
                        return visible[-1]
                    c=Controller(arm,native)
                    result,why=c.run(query,initial,action)
                    check(exchange("END")=="RESET "+str(len(c.hops)),"click count and actual recovery")
                    pending.append(dict(condition=condition,i=i,arm=arm,result=result,why=why,events=c.hops,
                                        retries=c.retries,moves=c.moves,calls=c.calls,products=c.products,views=visible))
    seal=digest(pack(pending))
    gold=oracle()
    report=defaultdict(lambda:defaultdict(Counter))
    examples={}
    mismatch=[]
    for r in pending:
        k,a,i=r["condition"],r["arm"],r["i"]
        target=gold[i] if k!="outside" else None
        c=report[k][a]
        c.update(n=1,back_to_home=1,touches=len(r["events"]),observations=len(r["views"]),
                 retries=r["retries"],rebindings=r["moves"],hia_calls=r["calls"])
        if r["result"] is None:
            c["refused"]+=1
        elif r["result"]==target:
            c["correct"]+=1
        else:
            c["wrong"]+=1
        if a=="hia":
            if i==0:examples[k]=r
            ref=r
        if a=="direct":
            if any(r[j]!=ref[j] for j in r if j not in ("arm","calls")):
                mismatch.append([k,i])
    check(len(pending)==(9*8+4)*len(ARMS),"full denominator")
    return dict(records=len(pending),suite=report,first_examples=examples,trace=seal,lock=digest(lock),
                same_input_differences=mismatch,head=original,native_table=proof["table"],
                runtime=dict(framework="Android 15",api=35,host="JVM Robolectric 4.14.1",jars=len(files)))


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],sys.argv[2]),sort_keys=True,indent=2))
