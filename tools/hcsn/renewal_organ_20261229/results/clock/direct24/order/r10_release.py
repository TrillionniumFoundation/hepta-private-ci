"""Verify the fourth update in the same 23-bit observer, preserving all earlier gates."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_grade import a,c,j,f,edge,original,live,m,need,sha,source,shift,LOCK,PANEL,ALL,lift,next_table,event
RATE=192
def propose():
    import r10_choose as q
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        out=[]
        for n in f.NAMES:
            data=q.p.profile(n)
            config=q.PARAMS[n]
            if n==128:config=config|dict(hazard=950,static55=210)
            out.append(q.propose(n,data,config))
        return out
def passes(v,cap,minimum=0):
    return v['net_floor']>minimum and v['old_floor']>cap*v['loss_ceiling']
def linear(k,base):
    i=f.SHORT.index(k)
    goal=[56650000,max(30000,RATE*1810),max(30000,RATE*1030),max(300000,RATE*1710)][i]
    reserve=RATE*[520,970,670,830][i]
    margin=base['old'][0]//100-base['damage'][1]
    need(margin>=reserve and base['net'][0]>=goal,'linear support')
    return dict(floor=goal,reserve=reserve,margin=margin)
def verify(changes,notify=False):
    prior=source()
    schedule={**prior['results'],**{q['law'][0]:q for q in shift()}}
    first=prior['picks']
    nxt=next_table(first,changes)
    outer=f.origin()[-1]
    before=live.install(outer,first)
    after=live.install(outer,nxt)
    need(prior['after']==sha(before),'lineage')
    edits=c.edits(before,after)
    need(c.apply(after,edits)==before and set(edits)<=set(live.FREE),'rollback')
    _,o,n=c.p.cases()[0]
    blocks=a.parts(o,n,16)
    results={}
    rejected=[];miss=[]
    for k,law in enumerate(ALL):
        name,t,*_=law
        D,A,B,(X,Y)=lift(law,blocks,[first,nxt])
        old=original(D,X)
        q=schedule[name]
        need(q['original'if k<16 else 'vs_original']['net']==old['net']
             and q['vs_r6']['net']==edge(D,A,X)['net'],'R9 baseline')
        calc=lambda z:event(z,law,RATE)
        base=calc(original(D,Y))
        prev=calc(edge(D,X,Y))
        total=calc(edge(D,A,Y))
        need(passes(prev,1000)and prev['net'][0]>0,'predecessor '+name)
        if k<16:
            need(prev['net'][0]>=1000 and total['net_floor']>0,'design '+name)
            if not passes(total,1000):miss.append(name)
        screen=None
        if k<6:
            threshold=50000000 if name in ('long','static')else 0
            if not passes(calc(old),100,threshold):rejected.append(name)
            need(passes(base,100,threshold)and passes(total,1000)and total['net'][0]>=1000,'master '+name)
            if k==0:need(original(D,Y)['absolute'][0]>=810000000,'nominal static')
            if k in f.SHORT:screen=linear(k,base)
        results[name]=dict(law=law,original=base,predecessor=prev,vs_r6=total,linear=screen)
        if notify:print(name,prev['net_floor'],prev['harm_limit'],total['harm_limit'],file=sys.stderr,flush=True)
    need(rejected and miss==['long_hazard'],'release boundary')
    return dict(root=LOCK,panel=PANEL,rate=RATE,before=sha(before),after=sha(after),trigger=rejected,
                 changed=changes,slots=list(map(len,nxt)),r6_retention_exception_design16=miss,
                 physical_flips=len(edits),results=results)
if __name__=='__main__':print(json.dumps(verify(propose(),True),indent=1,sort_keys=True))
