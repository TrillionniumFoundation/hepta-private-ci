"""A second feedback stream, new hand-written initial grammar. Requires no SVAMP rewards."""
from pathlib import Path
import sys,json,subprocess,base64
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import feedback_live as live
from feedback_live import digest,enc,bank,a,c,r,need,compile_gate,SOURCE
FORM='78a5fd0f5f5ea21cde87ca83e7eff75f8a70284650abd579c6f0f065ea899e9c'
FIT='67ee8f38778c50c14bacb8d33e6b01a2ac683f68ed8cbb84c82351a2237fa894'

def ask(questions,W,**extra):
    msg=enc(dict(questions=questions,table=W,**extra))
    out=subprocess.run(['node',HERE/'feedback_sv.cjs'],input=msg,check=True,
                       capture_output=True,timeout=60).stdout
    return json.loads(out)

def run(path,tr,qfile,trial):
    raw=tr.read_bytes()
    need(digest(raw)=='17f347dc51477c50d4efb83959dbb7c56297aba886e5544ee2aaed3024813465','training')
    lines=raw.splitlines()
    spec=(HERE/'sv_form.json').read_bytes()
    need(digest(spec)==FORM,'grammar')
    start=json.loads(spec)['init']
    q=json.loads(qfile.read_bytes())
    need(len(q)==1000 and digest(enc(q))=='8e5b253ea5d789be7440fe897ac547aa00f54b4d06d4f9564b36e18dbfffac05','test input')
    base,act=r.bind(path)
    mother,pages,groups,b=a.prepare(base)
    bounds=bank.check_rows(mother,groups,b)
    protected=c.digest(base,groups)
    m,n0,err=bank.install(mother,bank.pack(np.zeros((64,48),int),start,0))
    parent=m.digest()
    need(a.read(m)[0]==pages and c.digest(m,groups)==protected and m.actions()==act,'parent')
    gate,receipt=compile_gate()
    batches,changes,stack=[],[],[]
    forecasts=[]
    def predict(m):
        decoded=bank.read(m)[0]
        _,W,epoch=bank.unpack(decoded)
        need(epoch==len(forecasts),'epoch')
        forecasts.append(ask(q[:500],W)['answers']+ask(q[500:],W)['answers'])
    predict(m)
    # This single-purpose isolated process replaces the language adapter, keeping the gate constant.
    old_front=live.ask
    try:
        live.ask=ask
        for t,lo in enumerate(range(0,len(lines),512)):
            m,log,journal,undo=live.advance(m,gate,start,lines[lo:lo+512],t)
            need(a.read(m)[0]==pages and m.actions()==act,'pages')
            if t in (1,7,14):
                need(c.digest(m,groups)==protected,'interference')
            batches.append(log)
            changes.extend(journal)
            stack.append(undo)
            predict(m)
    finally:
        live.ask=old_front
    child=m.digest()
    field,err1=bank.read(m)
    counts,W,t=bank.unpack(field)
    patch=base64.b64encode(field.astype('<u2').tobytes()).decode('ascii')
    # All 16 forecasts and the weights are complete before any historical journal access.
    prediction=digest(enc(forecasts))
    raw_trial=trial.read_bytes()
    need(digest(raw_trial)=='dc0e01d251427ede3c36975cd172162a2d30420a79b1f27db503d2c32ed538b3','old commitment')
    items=json.loads(raw_trial)['items']
    for p,k in ((forecasts[0],2),(forecasts[-1],4)):
        need(p==[item['out'][k] for item in items],'forecast')
    saved=(HERE/'sv_fit.json').read_bytes()
    need(digest(saved)==FIT,'old journal')
    oracle=json.loads(saved)
    need(t==15 and W==oracle['stream'] and changes==oracle['changes'],'journal')
    for x,y in zip(batches,oracle['batches'],strict=True):
        need(all(x[k]==y[k] for k in ['post','fixed','hit','patterns']) and x['edited']==y['modified'],'batch')
    for old,new in reversed(stack):
        m,_,_=bank.install(m,old,new)
    need(m.digest()==parent and c.digest(m,groups)==protected and base.digest()==r.PIN,'reverse')
    SOURCE.check()
    return dict(base=r.PIN,mother=mother.digest(),parent=parent,child=child,inverse=m.digest(),
        vm=receipt,bounds=bounds,initial_floats=n0,requests=sum(map(len,groups)),
        protected=protected,checks_after_batches=[2,8,15],changes=len(changes),
        digest_changes=digest(enc(changes)),forecasts=prediction,
        output_changes=[sum(x!=y for x,y in zip(forecasts[0],v)) for v in forecasts],
        max_count=int(counts.max()),active_counters=int(np.count_nonzero(counts)),
        peak_error=max([err,err1]+[v['read_error'] for v in batches]),batches=batches,
        totals={k:sum(t[k] for t in batches) for k in ('n','covered','patterns','hit','fixed','floats')},
        candidate_u16_le=patch,device_actions=0)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
