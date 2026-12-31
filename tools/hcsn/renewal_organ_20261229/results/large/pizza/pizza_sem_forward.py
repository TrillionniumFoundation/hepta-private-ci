"""HIA proposal replay on visible strings. Test keys are not imported."""
from pathlib import Path
import sys,base64,json
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_sem_train import ROOT,read,write,sha,data,INPUT,PLAN
import pizza_sem_guard as guard
import pizza_panel_control as c
FIT='d3e4d4c4284bac5db32bcb9e9451a5ebde3299974b79faf1a5890f6a9046ba25'
METHODS=('raw','fixed','nearest','basic','robust','A_only','swapped','both','missing','MIX','10','25','50','75')
def choose(method,books,domain,item):
    w=guard.witness
    if method=='raw':return -1
    if method in ('fixed','nearest','basic','robust'):return w(books[domain],item,method)
    if method=='missing':return 0
    if method=='A_only':return w(books['A'],item)
    if method=='swapped':return w(books['B'if domain=='A'else'A'],item)
    if method=='MIX':return w(books['MIX'],item)
    if method=='both':
        a=w(books['A'],item)
        return a if a==w(books['B'],item)else 0
    return w(books[method+domain],item)

def variants():
    old=c.ports()
    out={'parent':old['parent'],'undo':old['undo'],'edited':old['edited'],'wrong':old['wrong']}
    lex=old['edited'][1]
    masks=lex.selector.blob()
    new={k:c.s.route(lex.rows[v])for k,v in lex.ids.items()}
    for step in range(1,9):
        masks=c.redirect(masks)
        new={k:c.ROTATE[v]for k,v in new.items()}
        words=sorted(new)
        raw=c.np.asarray([c.a.bits(new[x])for x in words],dtype='<f4').tobytes()
        fp=sha(data(words)+raw+masks)
        if step==1:
            if fp!=out['wrong'][0]:raise ValueError('wrong arm mismatch')
        else:out['r'+str(step)]=(fp,c.Port(lex.lex,words,raw,masks))
    return out
def main(d,deps):
    manifest=read(ROOT/'pizza_sem_plan.json',PLAN)
    for f,pin in manifest['engine'].items():
        if sha((ROOT/f).read_bytes())!=pin:raise ValueError('changed dependency')
    meta=read(d/'pizza_sem_input.json',INPUT);keys=read(d/'pizza_sem_books.json',FIT)
    items=read(d/'blind/utterance.json',meta['messages'])
    source=read(d/'blind/origin.json',meta['source'])
    books=read(d/'output/books.json',keys['pinned'])
    if len(items)!=meta['size']or len(source)!=len(items):raise ValueError('rows')
    masks={m:[choose(m,books,src,item)for src,item in zip(source,items)]for m in METHODS}
    engine=c.h.Engine(deps)
    W=c.s.weights()
    if sha(W.tobytes())!=c.BASE:raise ValueError('controller')
    proposal={};identities={}
    def accepted(t):
        try:c.validate(t);return True
        except ValueError:return False
    valid=[accepted(t)for t in items]
    for name,(pin,lx)in variants().items():
        rows=[lx.encode(t['text'])if ok else None for t,ok in zip(items,valid)]
        top=c.h.batch(engine,rows,W)
        if top!=c.s.streams(rows,lambda ids:W[ids]):raise ValueError('HIA')
        out=[]
        for i,(t,row,tree)in enumerate(zip(items,rows,top)):
            p=c.read_signal(t,c.trace(row,W),tree)if row else None
            if p is not None and p[1]!=t['focus'].upper():raise ValueError('literal')
            k=guard.SYMBOL[p[0]]if p else 0
            allowed=guard.guard_by_source(books,source[i],t,p)
            if bool(allowed)!=bool(guard.vote(masks['robust'][i],k)):raise ValueError('authority')
            if guard.guard_by_source(books,'',t,p)or guard.gate(books['A'],t,['PACK','!']):raise ValueError('missing provenance')
            out.append(k)
        proposal[name]=out
        identities[name]=pin
    if proposal['parent']!=proposal['undo']:raise ValueError('rollback')
    results={}
    for name in ('parent','undo','edited','wrong'):
        results[name]={method:[k if method=='raw'else guard.vote(w,k)for k,w in zip(proposal[name],v)]for method,v in masks.items()}
    pool=['edited','wrong']+['r'+str(i)for i in range(2,9)]
    options=[sorted(set(proposal[n][i]for n in pool)-{0})for i in range(len(items))]
    def repair(allow,opts):
        matches=[j for j in opts if guard.vote(allow,j)]
        return matches[0]if len(matches)==1 else 0
    results['bank']={m:[repair(w,z)for z,w in zip(options,v)]for m,v in masks.items()if m!='raw'}
    output=dict(results=results,proposals=proposal,bank=options,witness=masks)
    rec=dict(plan=PLAN,fit=FIT,inputs=INPUT,driver=sha(Path(__file__).read_bytes()),controller=c.BASE,arms=identities,invalid_input=valid.count(False),
        tie='no selection unless exactly one distinct role matches',rows=len(items),HIA=engine.details(),
        forecasts=write(d/'output/forecast.json',output))
    print(write(d/'pizza_sem_seal.json',rec),rec['HIA'])
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2])
