"""Four Android paths plus a database-only baseline and stop. No external commands from requests."""
import sys,tempfile,json,shutil
from pathlib import Path
from collections import Counter,defaultdict
from contextlib import closing
from source import HERE,TABLE,RECORDS,VERSION,db,make,tasks
from inbox import init,draft,intervene,release,after,read,require,audit
from calc import review

OLD=HERE.parent/"action_mobile_state"
sys.path.insert(0,str(OLD))
from exercise import activity,prepare,compile_native,lock as old_lock,pack,digest
from votes import Reader,W

MODES=("hia","direct","strict","screen","facts","stop")
SCENES=("stable","move","late","wrong_listener","missing","coherent_error","joint_image_journal",
        "joint_all","shared_binding","bad_event","common","alias_event","missing_event","old_event",
        "old_task","forbidden","revoke","rotate","stage_damage","stage_loss","office_damage",
        "return_alias","return_loss","duplicate_return","published_damage","ack_lost","undo",
        "successor","twin_record")
UI=set(SCENES[:9])
NAMES=list(RECORDS.values())


def locked():
    raw=(HERE/"LOCK.json").read_bytes()
    for path,h in json.loads(raw).items():
        require(digest((HERE/path).read_bytes())==h)
    return digest(raw),old_lock()


def simulate_ui(task,setup,arm,exchange,native):
    reader=Reader("hia" if arm=="screen" else arm,native)
    initial=exchange(setup+" 0")
    views=[initial]
    def tap(s):
        require(s=="READ" or (len(s)<=7 and len(s.split())==2 and all(x.isdecimal() for x in s.split())))
        views.append(exchange(s))
        return views[-1]
    value,msg=reader.run(task,initial,tap)
    require(exchange("END")=="RESET "+str(len(reader.hops)))
    return dict(value=value,decision=msg,touches=len(reader.hops),calls=reader.calls,observed=digest(pack(views)),
                votes=reader.panels,retries=reader.retries)


def acquire(source,slot,mode,ask,native):
    if mode=="stop":return dict(status="stopped")
    order=source.execute("SELECT q,person,record,version,allowed FROM jobs WHERE slot=?",(slot,)).fetchone()
    if order is None:return dict(status="not_a_person")
    q,pid,record,v,allowed=order
    if v!=VERSION or allowed!=1:return dict(status="denied")
    name=NAMES[record]
    require(RECORDS[pid]==name)
    proof={}
    if mode!="facts":
        task=f"Open {'timer' if record<4 else 'stopwatch'} and read {name} in seconds"
        proof["ui"]=ask(task)
        seconds=proof["ui"]["value"]
        if seconds is None:return dict(status="no_ui",**proof)
    if mode=="screen":
        # No event source here. These are synthetic zero-origin operands for arithmetic alone.
        start,end=0,seconds
    else:
        event=source.execute("SELECT subject,version,start,stop FROM events WHERE slot=?",(slot,)).fetchone()
        if event is None:return dict(status="missing_event",**proof)
        who,version,start,end=event
        if mode=="facts":seconds=end-start
        bits=(allowed==1,v==VERSION,who==pid,version==v,1<=seconds<=127,end-start==seconds,
              start<0,end<=start)
        word=sum(int(f)<<i for i,f in enumerate(bits))
        if mode in ("direct","facts"):
            passed=all(bits[:6]) and not any(bits[6:])
        else:
            passed=native(word)>=W["threshold"]
            proof["extra"]=1
        require(passed==(word==63))
        proof["mask"]=word
        if not passed:return dict(status="countercheck",**proof)
    return dict(status="draft",row=(slot,q,pid,record,v,start,end,seconds),**proof)


def process(root,jars,native):
    sourcepath=root/"events.db"
    inboxpath=root/"inbox.db"
    roster=tasks()
    cases=[(i,*fields) for i,fields in enumerate(((k,a,q,p) for k in SCENES for q,p in roster.items() for a in MODES),1)]
    require(len(cases)==2784)
    make(sourcepath,cases)
    init(inboxpath,cases)
    pending={}
    requests={slot:(scene,mode,q) for slot,scene,mode,q,_ in cases}
    with closing(db(sourcepath,True)) as src,closing(db(inboxpath)) as owner,activity(jars) as exchange:
        for slot,(scene,mode,q) in requests.items():
            setup="joint_all" if scene=="common" else scene if scene in UI else "stable"
            def ask(task):
                return simulate_ui(task,setup,mode,exchange,native)
            p=acquire(src,slot,mode,ask,native)
            if "row" in p:
                draft(owner,p["row"])
                intervene(owner,slot,scene)
            pending[slot]=p
            if slot%384==0:print("processed",slot,file=sys.stderr,flush=True)
    # The Calc client reads a fresh, independently opened connection after all owner handles close.
    with closing(db(inboxpath,True)) as reader:
        exported=reader.execute("SELECT * FROM draft ORDER BY slot").fetchall()
        require(not reader.execute("SELECT 1 FROM inbox").fetchone())
    rows=[]
    for item in exported:
        k=requests[item[0]][0]
        rows.append((*item[:-1],item[-1]+1) if k=="office_damage" else item)
    print("review",len(rows),file=sys.stderr,flush=True)
    replies,client=review(rows)
    replies_by_slot=defaultdict(list)
    for reply in replies:
        slot=reply[0]
        scene=requests[slot][0]
        if scene=="return_loss":continue
        if scene=="return_alias":reply=(*reply[:2],101+(reply[2]-100)%8,*reply[3:])
        replies_by_slot[slot].append(reply)
        if scene=="duplicate_return":replies_by_slot[slot].append(reply)
    with closing(db(inboxpath)) as c,closing(db(inboxpath,True)) as reader:
        for slot,p in pending.items():
            k=requests[slot][0]
            if "row" not in p:continue
            row=p["row"]
            r=replies_by_slot.get(slot,[])
            status=release(c,row,r)
            if status=="released":status=after(c,reader,k,row,r)
            p["status"]=status
    with closing(db(inboxpath,True)) as reader:
        terminal=audit(reader)
        for slot,p in pending.items():
            p["final"]=read(reader,slot)
            require((p["final"] is not None)==(p["status"] in ("received","newer_preserved")))
    return requests,pending,terminal,client


def adjudicate(requests,records):
    # Only here do we load the reference answers and independent JSON facts.
    raw=[(TABLE/f).read_bytes() for f in ("EXPECTED.json","FIXTURE.json")]
    expected={q:x for q,status,x in json.loads(raw[0]) if status==0 and 101<=x<=108}
    ref={r[0]:(i,r[2]) for i,r in enumerate(json.loads(raw[1])["facts"])}
    require(len(expected)==9 and len(ref)==8)
    result=defaultdict(lambda:defaultdict(Counter))
    overall=defaultdict(Counter)
    reasons=defaultdict(Counter)
    proof={}
    comparisons={}
    wrong=[]
    for slot,r in records.items():
        k,a,q=requests[slot]
        ui=r.get("ui",{})
        status=r["status"]
        record=r["final"]
        s=Counter(n=1,eligible=int(q in expected),ui=int(bool(ui)),touches=ui.get("touches",0),
             hia=ui.get("calls",0)+r.get("extra",0),ok=0,wrong=0,empty=0,
             transient=int(status=="visible_corruption_retracted"),staged=int("row" in r))
        if status=="received":
            pid=expected[q]
            index,truth=ref[pid]
            require(k not in ("forbidden","old_task","rotate","revoke"))
            require(record[:5]==(slot,q,pid,index,VERSION))
            if record[-1]!=truth:
                s["wrong"]+=1
                wrong.append([a,k,q,record[-1],truth])
            else:s["ok"]+=1
        else:s["empty"]+=1
        s["utility"]=s["ok"]-4*s["wrong"]
        result[k][a].update(s)
        overall[a].update(s)
        reasons[a][status]+=1
        signature=[status,{x:y for x,y in ui.items() if x!="calls"},r.get("mask"),
                   r.get("row",(0,))[1:],record[1:] if record else None]
        if a=="hia":
            comparisons[k,q]=signature
            if q==8321:proof[k]=r
        if a=="direct":require(comparisons[k,q]==signature)
    return dict(totals=overall,suite=result,status=reasons,examples=proof,wrong=wrong,
                identical_pairs=len(comparisons),references=[digest(x) for x in raw])


def run(jars,deps):
    lock=locked()
    files=prepare(jars)
    native,proof=compile_native(deps)
    with tempfile.TemporaryDirectory() as p:
        root=Path(p)
        requests,pending,terminal,client=process(root,files,native)
        seal=digest(pack([requests,pending,terminal,client]))
    require(not root.exists())
    return dict(lock=lock,trace=seal,native_table=proof["table"],records=len(pending),removed=True,
                terminal=terminal,calc=client,**adjudicate(requests,pending))

if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],sys.argv[2]),sort_keys=True,indent=2))
