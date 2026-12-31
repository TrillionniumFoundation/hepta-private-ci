"""Private SQA training-input exercise. No key or benchmark answer metrics."""
import argparse,hashlib,json,os,platform,sys,subprocess,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import sheet_calc as calc
INPUT='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
DISALLOWED='ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28'
def need(x,n):
    if not x:raise ValueError(n)
def read_lf(b):
    need(b.endswith(b'\n')and not b'\r' in b,'expected LF')
    try:return [json.loads(l)for l in b[:-1].split(b'\n')]
    except ValueError:raise ValueError('invalid JSON')from None
def parse_input(path,limit,predictions,digest):
    b=Path(path).read_bytes()
    need(hashlib.sha256(b).hexdigest()==INPUT,'training input only')
    data=read_lf(b)
    need(type(limit)is int and 0<=limit<=len(data),'limit')
    need((predictions is None)==(digest is None),'prediction seal')
    if predictions is None:
        arms=None
        need(limit>0,'use bounded control')
    else:
        p=Path(predictions)
        need(p.name!='key.jsonl'and digest!=DISALLOWED,'predictions only')
        raw=p.read_bytes()
        need(hashlib.sha256(raw).hexdigest()==digest,'unsealed arm')
        arms=read_lf(raw)
        need(len(arms)==len(data),'arm dialogues')
        for (t,q),ys in zip(data,arms):
            need(type(ys)is list and len(ys)==len(q),'arm turns')
            for ans in ys:
                need(type(ans)is list,'answer')
                for pair in ans:
                    need(type(pair)is list and len(pair)==2 and all(type(i)is int for i in pair),'coordinate')
                    need(0<=pair[0]<len(t)-1 and 0<=pair[1]<len(t[0]),'bounds')
    kept=[i for i,(t,q)in enumerate(data)if not limit or (len(q)>=3 and len(t)>=4 and len(t[0])>=3)]
    if limit:
        need(limit<=len(kept),'not enough eligible')
        kept=kept[:limit]
    return [(data[i][0],data[i][1],None if arms is None else arms[i])for i in kept]

class Worker:
    def __init__(self,root):
        self.db=root/'state.sqlite'
        self.count=0
    def __call__(self,verb,req,rc=0):
        self.count+=1
        p=subprocess.run([sys.executable,'-I','-B',str(ROOT/'sheet_store.py'),str(self.db),verb],
            input=json.dumps(req,ensure_ascii=False,separators=(',',':')).encode(),capture_output=True,timeout=120)
        need(p.returncode==rc,'unexpected database result '+verb)
        return json.loads(p.stdout)if not rc else None
def hazard():
    # Inert source and prompt strings to test preservation after recalc.
    grid=[['=1+2','Name','Extra'],['=1+2','+2','-2'],['0012','@x','1/2'],
          ['https://example.invalid','甲\n乙','  spaced  '],['','\\n','00:00']]
    return grid,['=1+2','@x','+3'],None
def expect(payload,tables,current):
    # Independent display oracle, no database calls or question labels.
    out=[]
    for i,(v,t,mode,q,selection)in enumerate(current):
        prefix=[str(i),str(v),str(t),mode,q]
        if not selection:out.append(prefix+['','','',''])
        for r,c in sorted(selection):
            out.append(prefix+[str(r),str(c),tables[i][0][c],tables[i][r+1][c]])
    need(payload==out,'selected cells disagree')
def execute(rows,tmp,control,public_count):
    tables=[x[0]for x in rows]
    w=Worker(tmp);n=len(rows)
    need(w('create',tables)==n,'initialization')
    current=[(0,0,'NEW','',set())for _ in rows]
    max_round=3 if control else max(len(x[1])for x in rows)
    total_actions=total_cells=total_blanks=duplicates=steps=cleared=0
    prior_row_carry=prior_row_context=0
    records=[]
    for phase in range(max_round+1 if control else max_round+2):
        ops=[];old=current.copy()
        for i,(tab,questions,model) in enumerate(rows):
            v,t,_,q,prior=old[i]
            if control:
                if phase==0:
                    op,cmd,s='SEED',[],set((i,0)for i in range(min(4,len(tab)-1)))
                elif phase==1:
                    op,cmd,s='PROJECT',[],{(j,1)for j in range(0,min(4,len(tab)-1),2)}
                elif phase==2:op,cmd,s='BLANK',[],set()
                else:op,cmd,s='UNDO',[],set()
                prompt=questions[phase]if phase<3 else ''
            else:
                if phase<max_round:
                    if phase>=len(questions):continue
                    cmd=model[phase];s=set(map(tuple,cmd))
                    duplicates+=len(cmd)-len(s)
                    op='APPLY' if s else 'BLANK'
                    prompt=questions[phase]
                    total_actions+=1;total_cells+=len(s);total_blanks+=not s
                    if prior:
                        prior_row_context+=1
                        prior_row_carry+=bool({a for a,_ in prior}&{a for a,_ in s})
                elif phase==max_round:op,cmd,s,prompt='BLANK',[],set(),''
                else:op,cmd,s,prompt='UNDO',[],set(),''
            ops.append([i,v,op,cmd,prompt])
            if op=='UNDO':
                _,origin,_,orig_prompt,s=remembered[i]
                current[i]=(v+1,origin,op,orig_prompt,s.copy())
            else:current[i]=(v+1,t+1,op,prompt,s)
        if (control and phase==2)or(not control and phase==max_round):
            remembered=old.copy()
        if phase==0:
            # Interrupt a genuine SQLite transaction. No viewer may see it after reopening.
            w('break',ops[:1],73)
            need(all(x[1]==0 and x[5]=='[]' for x in w('current',[])),'crash')
            w('steps',[ops[0],ops[0]],65)
            w('steps',[[0,0,'APPLY',[[-1,0]],'']],65)
            w('steps',[[0,0,'APPLY',[[0,True]],'']],65)
            w('steps',[[0,0,'APPLY',[[len(tables[0])-1,0]],'']],65)
            w('steps',[[0,0,'APPLY',[[0,len(tables[0][0])]],'']],65)
        removed,added,count,drop=w('steps',ops)
        steps+=len(ops)
        cleared+=drop
        if phase==0:
            w('steps',[[0,1,'BLANK',[],'']],65)
            w('ack',[],65)
        live=w('current',[])
        need(len(live)==n,'session count')
        selected,record=calc.consume(tmp/('pass'+str(phase)),tables,live)
        expect(selected,tables,current)
        if phase==0:
            wrong=[r[:]for r in selected];wrong[0][-1]+='!'
            w('ack',wrong,65)
        need(w('ack',selected)==len(ops),'consumer acknowledgement')
        need(w('review',selected)==n,'query after reopening')
        w('steps',ops[:1],65)
        w('ack',selected,65)
        if ops[0][2]=='UNDO':
            need(all(a[1]==b[1] and a[3:]==b[3:] for a,b in zip(current,remembered)),'restore')
            w('steps',[[0,current[0][0],'UNDO',[],'']],65)
        blanks=sum(r[3]=='BLANK'for r in selected)
        need(all(not any(r[5:])for r in selected if r[3]=='BLANK'),'stale answer after abstention')
        record.update(actions=len(ops),selected=count,blank_displays=blanks,active_to_blank=drop,
            removed=removed,added=added,read_only_db_match=True,stale_and_double_ack_refused=True)
        records.append(record)
    return dict(mode='controlled selection'if control else 'frozen coordinates',public_dialogs=public_count,
        synthetic_dialogs=n-public_count,total_actions=steps,active_to_blank=cleared,sqlite_processes=w.count,
        database_interrupted_mid_transaction=True,altered_value_refused=True,blocked_until_ack=True,
        versioned_undo=True,undo_restored=n,phase_receipts=records,
        prediction_turns=total_actions,predicted_unique_cells=total_cells,predicted_blank_turns=total_blanks,
        duplicates_ignored=duplicates,previous_nonempty=prior_row_context,shared_previous_rows=prior_row_carry,
        answer_accuracy_evaluated=False)
def run(input_path,predictions_path=None,prediction_sha256=None,limit=32):
    start=time.monotonic()
    rows=parse_input(input_path,limit,predictions_path,prediction_sha256)
    control=predictions_path is None
    n=len(rows)
    if control:rows.append(hazard())
    with tempfile.TemporaryDirectory(prefix='sqa-private-')as temp:
        receipt=execute(rows,Path(temp).resolve(),control,n)
    receipt.update(training_input_sha256=INPUT,arm_sha256=prediction_sha256,
        private_workspace_removed=not Path(temp).exists(),
        seconds=round(time.monotonic()-start,3),python=platform.python_version(),
        calc=subprocess.check_output(['soffice','--version'],timeout=30).decode().strip(),
        openpyxl=calc.openpyxl.__version__,xlsxwriter=calc.xlsxwriter.__version__)
    return receipt
if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('input_path')
    p.add_argument('--arm',default=None)
    p.add_argument('--sha256',default=None)
    p.add_argument('--limit',type=int,default=32)
    a=p.parse_args()
    print(json.dumps(run(a.input_path,a.arm,a.sha256,a.limit),ensure_ascii=True,separators=(',',':'),sort_keys=True))
