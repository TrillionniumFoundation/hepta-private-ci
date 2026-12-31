"""Recover R8 inputs from locks; re-evaluate nominal gains and perturbation tests exactly."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r9_live as live
import r9_joint as j
import r8_moment as m
from r8_long import original,edge
from r9_joint import f,c,a,need
from r7_core import sha
PPM=150
ROOT=f.receipt.LOCK
def bitcodes():
    from r9_pick import propose,TARGET,p
    import contextlib,io
    with contextlib.redirect_stdout(io.StringIO()):
        return [propose(n,p.data(n)[0],TARGET)for n in f.NAMES]
def record(z,law,cap):
    q=m.evaluate(z,law,PPM)
    net=q['net']
    rate=q['conditional']
    threshold=0
    if cap==100 and law[0]in ('long','static'):threshold=50000000
    if cap==1000:need(z['net'][0]>=1000 and net>0,'predecessor gain')
    if cap:
        need(net>threshold and q['old']>cap*q['damage'],'net and conditional')
        if law[0]=='static'and cap==100:need(z['absolute'][0]>=810000000,'absolute')
    return dict(net=z['net'],old=z['old'],repair=z['repair'],damage=z['damage'],conditional=z['conditional'],
           perturbed=dict(net_lower=net,loss_ceiling=rate,old_floor=q['old'],damage_ceiling=q['damage'],
           repair_floor=q['repair'],orders=q['orders']))
def linear(i,D,C):
    # R8 first eight linear screens after projecting the new output into raw trajectories.
    Y,u,N,_=D
    old=sum(x+t for x,y,z,t in Y)
    good=sum(z if b else y for b,(x,y,z,t)in zip(C,Y))
    lost=sum(t if b else x for b,(x,y,z,t)in zip(C,Y))
    goal=[56650000,max(30000,1810*PPM),max(30000,1030*PPM),max(300000,1710*PPM)]
    reserve=[520,970,670,830]
    x=(good-lost-u)*m.S//N
    y=(old-100*(lost+u))*m.S//(100*N)
    need(x>=goal[i]and y>=reserve[i]*PPM,'linear screen')
    return dict(net_ppb=x,goal=goal[i],reserve_ppb=y,required_reserve=reserve[i]*PPM)
def verify(picks,notify=False):
    inputs=f.origin()
    plan=f.receipt.source()
    previous=plan['events'][3]['check']
    need(plan['events'][-1]['status']=='separated'and plan['events'][-1]['ppm']==PPM,'R8 request')
    current=inputs[-1];candidate=live.install(current,picks)
    idx=c.edits(current,candidate)
    need(c.apply(candidate,idx)==current,'undo')
    _,o,n=c.p.cases()[0]
    blocks=a.parts(o,n,16)
    report={}
    parent_rejects=[]
    for k,law in enumerate(f.TRIALS):
        D,A,B,C,keys=j.refine(law,blocks,picks[f.NAMES.index(law[1])])
        name=law[0]
        base=original(D,B)
        old=edge(D,A,B)
        if k<6:
            need(base['net']==previous['original'][k]['net']and
                 old['net']==previous['cumulative'][k]['net'],'R8 stable')
            if not m.evaluate(base,law,PPM)['passed']:parent_rejects.append(name)
        else:
            external=json.loads((HERE/'r8_transfer.json').read_bytes())['results'][k-6]
            need(base['net']==external['original'] and old['net']==external['vs_r6'],'R8 transfer')
        orig=record(original(D,C),law,100 if k<6 else 0)
        rel=record(edge(D,B,C),law,1000)
        total=record(edge(D,A,C),law,1000 if k<6 else 0)
        need(total['perturbed']['net_lower']>0,'cumulative transfer')
        cert=linear(f.SHORT.index(k),D,C)if k in f.SHORT else None
        report[name]=dict(law=law,r8_vs_r6=old['net'],original=orig,predecessor=rel,vs_r6=total,linear=cert)
        if notify:print(name,rel['net'][0],rel['perturbed']['net_lower'],total['perturbed']['net_lower'],file=sys.stderr,flush=True)
    need(parent_rejects,'not triggered')
    return dict(base_lock=ROOT,ppm=PPM,trigger=parent_rejects,picks=picks,overlay_bits=len(idx),
            previous=sha(current),after=sha(candidate),spare=len(live.FREE),bits=live.BITS,
            capacity=live.CAPACITY,cursor_end=live.END,addresses=f.COUNT,results=report)
if __name__=='__main__':
    x=verify(bitcodes(),True)
    print(json.dumps(x,indent=1,sort_keys=True))
