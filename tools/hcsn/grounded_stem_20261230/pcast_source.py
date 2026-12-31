"""Offline K-row reconstruction. Produce a receipt of a local reversible allocation."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from meta_source import SourceSet,need
import kroute_sqlite as db
import kroute_hia as hia

PROGRAM="6ceb4e600ce0332e87dccf8f0cd374fbc69f8ebda1d760b833416ce914e4e424"
PACKET="947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f"


def replay(root,folder):
    raw=(HERE/"kroute_packet.json").read_bytes()
    need(sha256(raw).hexdigest()==PACKET,"physical packet")
    obj,old,patch,_=db.parse(raw)
    source=SourceSet(root)
    vm=source.bind()
    from hepta.hia_program_runtime import HIAProgramTrap
    graph=vm.verify_program(hia.canonical(hia.graph()))
    need(graph.sha256==PROGRAM,"decoder")
    path=folder/"origin.sqlite"
    with closing(db.connect(path)) as con:
        db.setup(con,obj,old)
        _,initial=db.snapshot(con,0)
        need(initial["rows"]==23,"initial coverage")
        con.execute("BEGIN IMMEDIATE")
        db.transition(con,0,patch)
        con.commit()
    log=dict(program=graph.sha256,corrected=0,calls=0,steps=0,traps=0)
    trace=sha256()
    book={i:(kind,s) for i,kind,s in obj["lex"]}
    facts={}
    with closing(db.connect(path)) as con:
        weight,applied=db.snapshot(con,1)
        def read(i):
            digits=db.digits(db.row(con,i))
            words=[sum(d*u for d,u in zip(digits[j:j+3],(1,11,121),strict=True))
                   for j in range(0,24,3)]
            wire=hia.wire(i,words[1:])
            need(wire[:27]==digits,"legacy parity")
            # The extra two symbols cover this transfer only.
            j=log["calls"]%24
            wire[j]=(wire[j]+1)%11
            args=[i,*wire]
            r=vm.execute_program(graph,"repair",args,max_steps=hia.LIMIT)
            need(r["status"]=="returned" and r["values"]==[j+1,10,*words[1:]],"single corruption")
            need(r["program_sha256"]==PROGRAM and r["steps"]==420 and r["word_bits"]==64 and
                 r["claims"]["finite_core_execution"] is True and r["function"]=="repair","VM witness")
            trace.update(hia.canonical([args,r["values"]])+b"\n")
            log["calls"]+=1
            log["steps"]+=r["steps"]
            log["corrected"]+=1
            if log["calls"]==1:
                wire[1]=(wire[1]+1)%11
                try:
                    vm.execute_program(graph,"repair",[i,*wire],max_steps=hia.LIMIT)
                except HIAProgramTrap as e:
                    need(e.code=="bounds" and e.report["steps"]==282 and e.report["program_sha256"]==PROGRAM,
                         "wrong trap")
                    log["trap_steps"]=e.report["steps"]
                    log["traps"]+=1
                else:
                    raise ValueError("unsafe double corruption")
            return r["values"][2:]
        for address,_ in obj["queries"]:
            owner=read(address)[1]
            need(book[owner][0]=="country","country")
            region=read(owner)[2]
            kind,code=book[region]
            need(kind=="region","region")
            facts[code]=facts.get(code,0)+1
        labels=sorted(facts)
        counts=[facts[k] for k in labels]
        need(len(counts)==6 and sum(counts)==26 and counts==applied["counts"],"SQL disagreement")
        con.execute("BEGIN IMMEDIATE")
        con.execute("CREATE TABLE balances(k TEXT PRIMARY KEY,n INTEGER NOT NULL,prior INTEGER)")
        con.executemany("INSERT INTO balances VALUES (?,100,NULL)",[(k,) for k in labels])
        con.commit()
    history=[]
    for step in range(3):
        with closing(db.connect(path)) as con:
            balances=con.execute("SELECT k,n,prior FROM balances ORDER BY k").fetchall()
            need([r[0] for r in balances]==labels,"row identity")
            history.append([r[1] for r in balances])
            if step==0:
                con.execute("BEGIN IMMEDIATE")
                for k in labels:
                    n=con.execute("UPDATE balances SET prior=n,n=n+? WHERE k=? AND prior IS NULL",
                                  (10*facts[k],k)).rowcount
                    need(n==1,"application")
                con.commit()
            elif step==1:
                con.execute("BEGIN IMMEDIATE")
                need(con.execute("UPDATE balances SET n=prior,prior=NULL WHERE prior IS NOT NULL").rowcount==6,
                     "inverse")
                db.transition(con,1,patch)
                con.commit()
            else:
                undo,last=db.snapshot(con,2)
                need(undo==db.OLD and last==initial and
                     history[2]==history[0] and all(r[2] is None for r in balances),"reversion")
    data=dict(regions=labels,counts=counts,before=history[0],saved=history[1],restored=history[2],
              plan=applied["plan"])
    need(db.sha(db.compact(list(zip(labels,*history[:2],strict=True))))==data["plan"],"readback")
    log["rows"]=[initial["rows"],applied["rows"],last["rows"]]
    log.update(loaded=len(source.check()),trace=trace.hexdigest(),weight=weight,inverse=undo,packet=PACKET)
    return dict(data=data,source=log)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as private:
        result=replay(Path(sys.argv[1]),Path(private))
    print(json.dumps(result,sort_keys=True))
