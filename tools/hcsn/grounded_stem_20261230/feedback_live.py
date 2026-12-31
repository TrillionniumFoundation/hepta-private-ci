"""Fifteen predict/reward/write cycles on the public GSM8K train stream."""
from pathlib import Path
from hashlib import sha256
import sys,json,subprocess,re
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import feedback_bank as bank
from feedback_bank import a,c,r,need
from feedback_vm import compile_gate,SOURCE

def digest(s):
    return sha256(s).hexdigest()

def enc(obj):
    return json.dumps(obj,separators=(',',':'),ensure_ascii=False).encode()

def ask(questions,W,**extra):
    msg=enc(dict(questions=questions,table=W,**extra))
    out=subprocess.run(['node',HERE/'feedback_front.cjs'],input=msg,check=True,
                       capture_output=True,timeout=60).stdout
    return json.loads(out)

def advance(m,gate,start,lines,batch):
    # The prediction process gets questions and the pre-feedback readout, without responses.
    old,err0=bank.read(m)
    counts,W,t=bank.unpack(old)
    need(t==batch and W[:4]==start[:4],'epoch')
    Q=[json.loads(s)['question'] for s in lines]
    response=ask(Q,W)
    proof=response['seal']
    need(proof==digest(enc([W,Q,response['answers']])),'sealed')
    labels=[int(re.search(r'####\s*(-?[\d,]+)\s*$',json.loads(s)['answer'])[1].replace(',','')) for s in lines]
    v=ask(Q,W,proof=proof,feedback=labels)
    need(v['seal']==proof and v['hit']==sum(x==y for x,y in zip(response['answers'],labels)),'reward')
    cells=v.pop('cells')
    journal=[]
    need(len(cells)==64,'cells')
    for n,stats in enumerate(cells):
        row,s=4+n//16,n%16
        i=W[row][s]
        x=gate([int(t>0),start[row][s],i]+counts[n].tolist()+stats)
        counts[n]=x[:48]
        k,best,delta,prev,now,witnesses=x[48:]
        if k!=i:
            need(t and k==best and delta>=2 and min(prev,now)>=0 and prev+now>0 and witnesses>=2,'gate')
            journal.append(dict(batch=t,row=row,col=s,**{'from':i},to=k,all=delta,
                                prev=prev,now=now,witnesses=witnesses))
            W[row][s]=k
    new=bank.pack(counts,W,t+1)
    child,nwrites,err=bank.install(m,new,old)
    need(nwrites==np.count_nonzero(new!=old),'physical edits')
    log=dict(**v,batch=t,n=len(Q),post=digest(enc(W)),edited=len(journal),floats=nwrites,
        max_count=int(counts.max()),read_error=max(err0,err),field=digest(child.w[c.KEY][bank.FIELD].tobytes()))
    return child,log,journal,(old,new)

def run(path,tr,blind,trial):
    raw=tr.read_bytes()
    need(digest(raw)=='17f347dc51477c50d4efb83959dbb7c56297aba886e5544ee2aaed3024813465','training')
    lines=raw.splitlines()
    spec=(HERE/'gsm_weights.json').read_bytes()
    need(digest(spec)=='590ca0a8817c94eed42880b133567641e7c108956867e25ed2f5aa05f89037ad','initial')
    start=json.loads(spec)['init']
    base,act=r.bind(path)
    mother,pages,groups,b=a.prepare(base)
    bounds=bank.check_rows(mother,groups,b)
    protected=c.digest(base,groups)
    m,first,err=bank.install(mother,bank.pack(np.zeros((64,48),int),start,0))
    parent=m.digest()
    need(a.read(m)[0]==pages and c.digest(m,groups)==protected and m.actions()==act,'parent')
    gate,receipt=compile_gate()
    batches,changes,stack=[],[],[]
    for t,lo in enumerate(range(0,len(lines),512)):
        m,log,journal,undo=advance(m,gate,start,lines[lo:lo+512],t)
        need(a.read(m)[0]==pages and c.digest(m,groups)==protected and m.actions()==act,'interference')
        batches.append(log)
        changes.extend(journal)
        stack.append(undo)
    final=m.digest()
    field,err1=bank.read(m)
    counts,W,epoch=bank.unpack(field)
    need(epoch==15 and final!=parent,'epoch')
    data=blind.read_bytes()
    need(digest(data)=='f229f8f752fa5fef32a1c8f5cc335a715e1cec6cf3ee1010c06aa543dafffe17','question set')
    out={k:ask(q,W)['answers'] for k,q in json.loads(data).items()}
    prediction=digest(enc(out))
    # Existing commitments are used exclusively AFTER completing edits and predictions.
    earlier=trial.read_bytes()
    need(digest(earlier)=='25d2ba1068f41d23e5fcdc824602103126f03c537622d5c95b408e6ec141593e','old trial')
    need(out=={k:[item['out'][4] for item in json.loads(earlier)[k]] for k in ('en','zh')},'disagree')
    saved=(HERE/'gsm_fit.json').read_bytes()
    need(digest(saved)=='08083dc9a64aab6ea415ca3578b6ea550179dac52825fbde7f1cc345a1779f41','reference')
    oracle=json.loads(saved)
    need(oracle['stream']==W and changes==oracle['changes'],'journal unequal')
    for x,ref in zip(batches,oracle['batches'],strict=True):
        need(all(x[k]==ref[k] for k in ['post','hit','fixed','patterns']) and
             x['covered']==ref['n'] and x['edited']==ref['modified'],'batch unequal')
    for old,new in reversed(stack):
        m,n,err2=bank.install(m,old,new)
    need(m.digest()==parent and c.digest(m,groups)==protected and base.digest()==r.PIN,'reverse')
    SOURCE.check()
    return dict(base=r.PIN,mother=mother.digest(),bounds=bounds,parent=parent,first=first,
        child=final,inverse=m.digest(),journal_sha256=digest(enc(changes)),changes=len(changes),
        requests=sum(map(len,groups)),protected=protected,vm=receipt,prediction=prediction,
        answers=sum(map(len,out.values())),batches=batches,peak=int(counts.max()),
        active_counters=int(np.count_nonzero(counts)),read_error=max(err,err1),
        totals={k:sum(x[k] for x in batches) for k in ('n','hit','fixed','covered','patterns','floats')},
        devices=0)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
