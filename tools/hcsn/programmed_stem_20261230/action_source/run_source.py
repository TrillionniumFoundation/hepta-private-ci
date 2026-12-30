from collections import Counter
from contextlib import closing
from pathlib import Path
import sys,tempfile,json,sqlite3,subprocess,os
from origin import HERE,ensure,pack,fingerprint,issue,witness,cache,SCENES,ARMS,EPOCH
from mobile import android,observe,compile_native,dependencies,prepare,review,W


def check():
    raw=(HERE/"LOCK.json").read_bytes()
    for name,h in json.loads(raw).items():ensure(fingerprint((HERE/name).read_bytes())==h)
    return fingerprint(raw),dependencies()


def condition(obs):
    return obs["value"] is not None and obs["value"]==obs["event"]


def gate(obs,certificate,allowed,scorer):
    v=obs["value"]
    bits=(allowed,condition(obs),certificate is not None,v==certificate,
          type(v) is int and 1<=v<=127,obs["event"]==certificate,False,False)
    if scorer is None:return all(bits[:6]) and not any(bits[6:])
    word=sum(int(b)<<i for i,b in enumerate(bits))
    live=scorer(word)>=W["threshold"]
    ensure(live==(word==63))
    return live


def fix(order,first,certificate,refresh,scorer):
    if condition(first) and certificate is not None and first["value"]!=certificate and order.repair:
        follow=refresh(certificate)
        return (certificate if gate(follow,certificate,True,scorer) else None),follow
    return (certificate if gate(first,certificate,order.read,scorer) else None),None


def projection(obs,bits,code):
    if not condition(obs) or code is None:return None
    v=obs["value"]
    return v if v%(1<<bits)==code else None


def crop(k,listing,exchange,native):
    baseline=cache(k,listing)
    mode={"wrong_target":"wrong_listener","late":"late","move":"move"}.get(k,"stable")
    for order,path,seal,summary in listing:
        if not order.read:
            yield order,{},dict.fromkeys(ARMS),False
            continue
        captured={}
        ticket=witness(order,path,seal)
        proposed={"stop":None,"source":ticket}
        for arm in ("hia","direct"):
            # Private cache copy. Host never passes fault kind or plan to the decision function.
            staged={f:r.copy() for f,r in baseline.items()}
            def read():
                display=baseline["ui"] if k=="sticky" else staged["ui"]
                return observe(exchange,native,arm,order,mode,display,staged["event"][order.idx])
            before=read()
            def refresh(v):
                ensure(order.repair)
                for key in ("event","ui"):staged[key][order.idx]=v
                return read()
            value,after=fix(order,before,ticket,refresh,native if arm=="hia" else None)
            proposed["repair" if arm=="hia" else "direct"]=value
            captured[arm]=[before,after]
        def without_calls(pair):
            return [None if p is None else {k:v for k,v in p.items() if k!="calls"} for p in pair]
        ensure(without_calls(captured["hia"])==without_calls(captured["direct"]))
        ensure(proposed["direct"]==proposed["repair"])
        base=captured["hia"][0]
        proposed["no_preview"]=proposed["unguarded"]=proposed["repair"]
        proposed["copy"]=projection(base,7,base["event"])
        for name,bits in (("one",1),("two",2),("full",7)):
            proposed[name]=projection(base,bits,None if ticket is None else ticket%(1<<bits))
        yield order,captured,proposed,ticket is not None


def mobile(root,files,native):
    listings,truth,seal=issue(root)
    views={}
    pending=[]
    observations=0
    with android(files) as (exchange,app):
        for k in SCENES:
            for task,seen,values,fresh in crop(k,listings[k],exchange,native):
                key=k+str(task.q)
                views[key]=seen
                observations+=sum(z is not None for p in seen.values() for z in p)
                for a in ARMS:
                    value=values[a]
                    r=dict(slot=len(pending)+1,k=k,q=task.q,p=task.who,name=task.title,arm=a,
                           authorized=task.publish,cert=fresh,proposal=value,view=key,stage=None)
                    if value is not None and task.export:
                        retry=a in ("repair","direct","unguarded","no_preview") and seen["hia"][1] is not None
                        e=value if a=="source" else seen["hia"][int(retry)]["event"]
                        start=100+task.who
                        r["stage"]=(r["slot"],task.q,task.who,task.idx,EPOCH+int(retry),start,start+e,value)
                    pending.append(r)
            print(k,observations,file=sys.stderr,flush=True)
    return pending,views,truth,dict(plan=seal,app=app,android=observations,views=fingerprint(pack(views)))


def deliver(data):
    with tempfile.TemporaryDirectory() as home:
        env=dict(PATH=os.environ["PATH"],HOME=home,TMPDIR=home,LANG="C.UTF-8")
        cmd=["java","-Xmx128m","-Djava.awt.headless=true","-Duser.home="+home,
             "-Djava.io.tmpdir="+home,str(HERE/"Viewer.java")]
        text="".join(" ".join(map(str,row))+"\n" for row in data)
        r=subprocess.run(cmd,cwd=home,env=env,text=True,input=text,capture_output=True,timeout=80,check=True)
        result=[tuple(map(int,line.split())) for line in r.stdout.splitlines()]
        ensure(len(result)==len(data) and all(len(z)==4 and z[0]==entry[0] for z,entry in zip(result,data)))
        return {z[0]:z[1:] for z in result}


def commit(root,pending):
    rows=[r["stage"] for r in pending if r["stage"]]
    replies,stats=review(rows)
    ensure(len(replies)==len(rows))
    verified={row[0]:row for row,reply in zip(rows,replies) if reply==(*row,row[-1],0)}
    ensure(len(verified)==len(rows))
    path=root/"outbox.sqlite"
    with closing(sqlite3.connect(path)) as writer:
        writer.executescript("""
          CREATE TABLE consent(slot INTEGER PRIMARY KEY,active INTEGER);
          CREATE TABLE ledger(slot INTEGER PRIMARY KEY,q INTEGER,p INTEGER,i INTEGER,v INTEGER,
                              a INTEGER,b INTEGER,value INTEGER);
          CREATE TABLE history(slot INTEGER PRIMARY KEY,kind TEXT);
        """)
        with writer:
            writer.executemany("INSERT INTO consent VALUES(?,?)",((r["slot"],int(r["authorized"])) for r in pending))
            for r in pending:
                if r["k"]=="revoke":writer.execute("UPDATE consent SET active=0 WHERE slot=?",(r["slot"],))
        with writer:
            writer.execute("BEGIN IMMEDIATE")
            for t,row in verified.items():
                if writer.execute("SELECT active FROM consent WHERE slot=?",(t,)).fetchone()==(1,):
                    writer.execute("INSERT INTO ledger VALUES(?,?,?,?,?,?,?,?)",row)
        with writer:
            for r in pending:
                if r["k"]=="post_damage":
                    writer.execute("UPDATE ledger SET value=value+1 WHERE slot=?",(r["slot"],))
        to_show=[]
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as ro:
            for r in pending:
                t=r["slot"]
                current=ro.execute("SELECT * FROM ledger WHERE slot=?",(t,)).fetchone()
                if current is None:continue
                if current!=verified[t] and r["arm"]!="unguarded":continue
                fault={"render_damage":1,"late_damage":2}.get(r["k"],0)
                to_show.append((t,current[1],current[2],current[-1],fault,int(r["arm"]!="no_preview")))
        output=deliver(to_show)
        displayed={t:z for t,z in output.items() if z!=(0,0,0)}
        retract=[]
        with writer:
            writer.execute("BEGIN IMMEDIATE")
            for r in pending:
                t=r["slot"]
                s=displayed.get(t)
                r["displayed"]=s
                row=writer.execute("SELECT * FROM ledger WHERE slot=?",(t,)).fetchone()
                if row is None:continue
                if row!=verified[t] or s!=(row[1],row[2],row[-1]) or r["k"]=="undo":
                    writer.execute("DELETE FROM ledger WHERE slot=?",(t,))
                    writer.execute("INSERT INTO history VALUES(?,?)",(t,"retracted"))
                    if s:retract.append((t,row[1],row[2],0,0,1))
        # An empty replacement in a fresh viewer tests what a new read gets. It cannot erase past reads.
        clear=deliver(retract)
        ensure(all(z==(0,0,0) for z in clear.values()))
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as ro:
        ensure(ro.execute("PRAGMA integrity_check").fetchone()==("ok",))
        for r in pending:
            t=r["slot"]
            r["final"]=ro.execute("SELECT * FROM ledger WHERE slot=?",(t,)).fetchone()
            if r["k"] in ("no_read","no_calc","no_publish","revoke"):
                ensure(not r["displayed"] and not r["final"])
            if r["final"]:ensure(r["final"]==verified[t])
        stats.update(blocked_preview=len(output)-len(displayed),retracted=ro.execute("SELECT count(*) FROM history").fetchone()[0],
                     displayed=len(displayed),replacement_blank=len(clear),
                     client=fingerprint(pack([displayed,clear])))
    return stats


def compare(pending,views,truth):
    ref={(k,q):(pid,name,len(ticks)) for k,q,pid,name,ticks in json.loads(truth.read_bytes())}
    totals={a:Counter() for a in ARMS}
    by={k:{a:Counter() for a in ARMS} for k in SCENES}
    twins=[]
    for r in pending:
        k,q,a=r["k"],r["q"],r["arm"]
        pid,name,n=ref[k,q]
        ensure(r["p"]==pid and r["name"]==name)
        final=r["final"]
        out=r["displayed"]
        good=int(final is not None and final[1:3]==(q,pid) and final[-1]==n)
        bad=int(final is not None)-good
        ever=int(out is not None and out!=(q,pid,n))
        temporary=ever*int(not bad)
        business=good-4*bad
        trials=views[r["view"]]
        attempt=int(a in ("repair","direct","unguarded","no_preview") and bool(trials) and trials["hia"][1] is not None)
        s=Counter(n=1,ok=good,wrong=bad,empty=1-good-bad,ever=ever,temporary=temporary,
                  overlap=ever*bad,business=business,joint=business-4*ever,unique=business-4*temporary,
                  repairs=attempt,shown=int(out is not None),calc=int(r["stage"] is not None),
                  no_proof_final=int(final is not None and not r["cert"]))
        totals[a].update(s)
        by[k][a].update(s)
        if k=="plus3" and a=="repair":
            pairs=[views[c+str(q)]["hia"][0] for c in ("plus3","twin","upstream")]
            ensure(pairs[0]==pairs[1]==pairs[2] and ref["twin",q][-1]==n+3==pairs[0]["value"])
            twins.append((q,n,n+3,fingerprint(pack(pairs[0]))))
    ensure(totals["repair"]==totals["direct"])
    keep=("clean","twin","plus3","sticky","post_damage","render_damage","late_damage","upstream","alias")
    return dict(totals=totals,suite=by,twins=twins,
                examples={k:dict(initial=views[k+"347"].get("hia"),
                    arms=[r for r in pending if r["q"]==347 and r["k"]==k and r["arm"] in
                          ("repair","copy","unguarded","no_preview")]) for k in keep})


def main(jars,deps):
    lock=check()
    files=prepare(jars)
    native,proof=compile_native(deps)
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        pending,views,truth,details=mobile(root,files,native)
        ensure(len(pending)==len(ARMS)*len(SCENES)*8)
        stats=commit(root,pending)
        seal=fingerprint(pack(pending))
        ensure(fingerprint(truth.read_bytes())==details["plan"])
        result=compare(pending,views,truth)
    ensure(not root.exists())
    return dict(locked=lock,table=proof["table"],details=details,client=stats,trace=seal,
                records=len(pending),removed=True,**result)

if __name__=="__main__":
    print(json.dumps(main(sys.argv[1],sys.argv[2]),sort_keys=True,indent=2))
