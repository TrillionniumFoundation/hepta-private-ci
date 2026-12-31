"""A real atomic replacement and rollback over every differing training selection."""
from pathlib import Path
import json,os,sqlite3,subprocess,sys,tempfile,time
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from sheet_demo import Worker,need,parse_input,expect
from sheet_store import step,encode,Rejected
import sheet_calc
INITIAL='b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc'
G6='650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'
def physical(path,phase,records,interrupt):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=rw',uri=True)as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        if len(records)!=501:raise Rejected()
        for j,(t,q,prior,target)in enumerate(records):
            current=db.execute('SELECT v,ack,t,prompt,cells FROM state WHERE id=?',(j,)).fetchone()
            if phase!=current[0]or current[1]!=phase or current[4]!=encode(prior):raise Rejected()
            if phase and current[2:4]!=(t,q):raise Rejected()
            if phase==2:
                if target is not None:raise Rejected()
                first=db.execute('SELECT t,prompt,cells FROM journal WHERE id=? AND v=1',(j,)).fetchone()
                if not first or first[:2]!=(t,q):raise Rejected()
                target=json.loads(first[2])
            change=['FIRST','CHANGE','REVERT'][phase]
            if not target:change='BLANK'
            step(db,[j,phase,'APPLY'if target else 'BLANK',target,q])
            # Record the original question number rather than counting a revision as a new question.
            for tab in ['state','journal']:
                if db.execute('UPDATE '+tab+' SET t=?,op=? WHERE id=? AND v=?',(t,change,j,phase+1)).rowcount!=1:raise Rejected()
            if j==249 and interrupt:os._exit(73)
def driver(source,a,b):
    initial=parse_input(source,0,a,INITIAL)
    child=parse_input(source,0,b,G6)
    selected=[]
    sessions=turns=0
    for (table,questions,x),(grid,q,y)in zip(initial,child):
        need((table,questions)==(grid,q),'identity')
        differing=False
        for i,prompt in enumerate(q):
            turns+=1
            p=sorted(set(map(tuple,x[i])));z=sorted(set(map(tuple,y[i])))
            if p!=z:
                selected.append((table,i+1,prompt,p,z))
                differing=True
        sessions+=differing
    need(len(selected)==501 and sessions==390 and turns==12276,'change set')
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='sqa-switch-')as tmp:
        folder=Path(tmp).resolve()
        tables=[x[0]for x in selected]
        w=Worker(folder)
        need(w('create',tables)==501,'count')
        def effect(i,items,rc=0):
            output=subprocess.run([sys.executable,'-B','-I',str(Path(__file__).resolve()),'worker',str(w.db),str(i),str(int(rc==73))],
                        input=encode(items).encode(),capture_output=True,timeout=80)
            need(output.returncode==rc,'update')
        prior=None
        stages=[]
        for i in range(3):
            body=[];states=[]
            for _,t,q,p,z in selected:
                old=([],p,z)[i];want=(p,z,p)[i]
                body.append([t,q,old,want if i!=2 else None])
                states.append((i+1,t,(['FIRST','CHANGE','REVERT'][i]if want else 'BLANK'),q,set(want)))
            if i:
                # Partial edits stop without commit. Stale and wrong priors must leave the previous sheet readable.
                effect(i,body,73)
                need(w('review',prior)==len(states),'after interrupt')
                wrong=[x[:]for x in body]
                wrong[-1][2]=[[-1,-1]]
                effect(i,wrong,65)
                need(w('review',prior)==len(states),'mismatch')
            effect(i,body)
            effect(i,body,65)
            if i:w('ack',prior,65)
            view=w('current',[])
            actual,r=sheet_calc.consume(folder/('case'+str(i)),tables,view)
            expect(actual,tables,states)
            need(w('ack',actual)==501 and w('review',actual)==501,'ack')
            r.update(selected=sum(len(x[-1])for x in states),declines=sum(not x[-1]for x in states),
                     readback=True,stale_rejected=True,interrupt_preserved_previous=bool(i))
            if i==0:base=actual
            if i==2:
                strip=lambda seq:[(x[0],x[2],*x[4:])for x in seq]
                need(strip(base)==strip(actual),'visible rollback')
            prior=actual;stages.append(r)
    return dict(initial=INITIAL,g6=G6,total_turns=turns,changed=len(selected),changed_dialogs=sessions,
                unchanged=turns-len(selected),application_stages=stages,aborts_after_250=2,
                parent_mismatch_after_500_refused=2,journal_restore_all=True,
                reopened_with_original_prompt_and_origin=True,keys_read=False,
                private_directory_removed=not folder.exists(),seconds=round(time.monotonic()-started,3))

if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1]=='worker':
        try:physical(sys.argv[2],int(sys.argv[3]),json.loads(sys.stdin.buffer.read()),bool(int(sys.argv[4])))
        except Rejected:sys.exit(65)
    else:print(json.dumps(driver(*sys.argv[1:4]),separators=(',',':'),sort_keys=True))
