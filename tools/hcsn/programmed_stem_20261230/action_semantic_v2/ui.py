"""Only synthetic panels in a headless JVM. No task or screen text leaves this process."""
import json,subprocess,sys
from collections import Counter
from data import HERE,Input,Object,check,pack,digest
from native import compile_native
from head import evaluate
from evaluate import locked

QUESTIONS=("Set a timer for 10 minutes","Start stopwatch","Edit my reminder",
           "Set a timer","Set a timer","Do not start a timer","Show reminders",
           "Delete an item","Delete the item")
TARGETS=("Timer","Stopwatch","Edit")
MODES=("stable","moved_cached","moved_reread","hidden_remap")
def frame(question,line):
    nodes=[]
    for value in line.strip().split('|'):
        label,*coords=value.split(',')
        box=tuple(map(int,coords))
        check(len(box)==4 and 0<=box[0]<box[2]<480 and 0<=box[1]<box[3]<400,"geometry")
        nodes.append(Object(box,True,"button",(label,)))
    return Input(question,(0,0,480,400),tuple(nodes))

def run(deps):
    lock=locked()
    fn,_=compile_native(deps)
    rec=[]
    groups={k:Counter() for k in MODES}
    changed=0
    with subprocess.Popen(["java","-Djava.awt.headless=true",str(HERE/"UIBench.java")],stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,text=True,encoding="ascii") as p:
        for i,q in enumerate(QUESTIONS):
            for shift in range(3):
                for mode in MODES:
                    first=frame(q,p.stdout.readline())
                    second=frame(q,p.stdout.readline())
                    a=evaluate(first,fn)[0]
                    b=evaluate(second,fn)[0]
                    choice=(b if mode=="moved_reread" else a)["navigation"]
                    check(i<3 or choice<0,"non-navigation outside replay")
                    if choice>=0:
                        box=first.nodes[choice].box
                        check(((box[0]+box[2])//2,(box[1]+box[3])//2)==(237,44+74*choice),"center")
                    p.stdin.write(str(choice)+"\n")
                    p.stdin.flush()
                    actual,reset=p.stdout.readline().strip().split(",")
                    check(reset=="home","reset")
                    c=groups[mode]
                    if i<3:
                        c["requested"]+=1
                        c["hit" if TARGETS[i]==actual else "wrong"]+=1
                        c["reset"]+=int(reset=="home" and choice>=0)
                    else:
                        c["refused"]+=int(choice<0 and actual=="home")
                        c["stopped_by_scope"]+=int(a["hia"]>=0)
                    if i<3 and mode=="moved_reread":
                        changed+=int(a["navigation"]!=choice)
                    rec.append([i,shift,mode,choice,actual,reset])
        check(p.wait(timeout=15)==0,"JVM")
    return dict(main_lock=lock,scope="closed Swing buttons only",rows=len(rec),moved_decision_changes=changed,
                cases=groups,trace_sha256=digest(pack(rec)),sources={k:digest((HERE/k).read_bytes()) for k in ('ui.py','UIBench.java')})

if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=2))
