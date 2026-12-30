"""Sequential B estimation, C selection and F evaluation. Release one panel per invocation."""
from labels import released,readback_check
from evaluate import *
from argparse import ArgumentParser
import time
FILES=['protocol.json','source.py','labels.py','models.py','evaluate.py','stage.py']
def pre():
    units=plan()
    state={k:dict(hours=x.hr,n=x.n,first=x.mark.min(),last=x.mark.max(),active_dates=len(np.unique(x.day)),planned_dates=len(x.days),
       preview_features=x.features,spread_max=x.cost.max())for k,x in units.items()}
    rec=dict(code={n:sha(D/n)for n in FILES},inputs=PINS,panels=state,forecast=CONFIG,additional_controls=CONTROL)
    js('preregistered.json',rec);print('registered',sha(O/'preregistered.json'))
def check():
    q=get('preregistered.json')
    assert all(sha(D/n)==v for n,v in q['code'].items())and q['inputs']==PINS
    assert q['forecast']==CONFIG and q['additional_controls']==CONTROL
def dump(model,arm,params):
    base=arm+'__'
    params[base+'mu'],params[base+'sigma']=model.normal
    for name,q in model.heads.items():
        for key,v in vars(q).items():
            if isinstance(v,np.ndarray):params[base+name+'__'+key]=v
def reload_model(arm,params):
    cfg=CONFIG[arm];method=cfg.get('method','direct');base=arm+'__'
    heads={}
    for n in ('outcome','liquidity','trend','q0','q1','q2','q3'):
        pre=base+n+'__';heads[n]=B(method=method,**{k[len(pre):]:params[k]for k in params if k.startswith(pre)})
    return B(heads=heads,normal=(params[base+'mu'],params[base+'sigma']),mirror=cfg.get('mirror',True),drop=cfg.get('drop',''))
def bfit(y,units):
    x=units['B'];limit=float(np.quantile(x.cost,.95))
    params={};pred={};logs=[]
    for arm,cfg in CONFIG.items():
        t=time.perf_counter();model=fitting(x,y,**cfg);elapsed=time.perf_counter()-t
        dump(model,arm,params)
        for n,h in model.heads.items():
            logs.append(dict(arm=arm,head=n,steps=h.steps,fit_seconds=elapsed,loss=getattr(h,'loss',None),check=h.check))
        for k,u in units.items():
            p=predict(model,u)
            for n,v in p.items():pred[k+'__'+arm+'__'+n]=v
    np.savez_compressed(O/'weights.npz',**params)
    # Reload after serialization; equality is also checked on future inputs before any future payouts.
    with np.load(O/'weights.npz',allow_pickle=False)as z:
        for arm in CONFIG:
            net=reload_model(arm,z)
            for k,u in units.items():
                for n,v in predict(net,u).items():assert np.array_equal(v,pred[k+'__'+arm+'__'+n])
    for k,u in units.items():
        for arm in list(CONFIG)+CONTROL:
            base=arm if arm in CONFIG else 'direct_full'
            p={n:pred[k+'__'+base+'__'+n]for n in y.data};tab=decision(u,p,limit,arm)
            pred[k+'__'+arm+'__table']=tab;pred[k+'__'+arm+'__actions']=execute(u,tab)
    np.savez_compressed(O/'predictions.npz',**pred);save('optimizer.csv',logs)
    return limit
def selection(forecast,control):
    scores={v['arm']:v['loss']for v in forecast}
    prediction=min(scores,key=lambda k:(scores[k],k))
    candidates=[q for q in control if q['active_dates']>=3 and q['strict_margin']is not None and q['strict_margin']>1.e-12]
    chosen=min(candidates,key=lambda r:(-r['strict_margin'],scores.get(r['arm'],scores['direct_full']),r['arm']))['arm']if candidates else 'wait'
    return dict(forecast=prediction,controller=chosen,eligible=len(candidates),primary='direct_full')
def locked():
    q=get('seal_B.json');assert q['pre']==sha(O/'preregistered.json') and q['weights']==sha(O/'weights.npz')
    assert q['predictions']==sha(O/'predictions.npz')
    return q
def stage(k,file):
    check();units=plan();x=units[k]
    if k!='B':q=locked()
    if k=='F':
        select=get('seal_C.json')
        assert select['parent']==sha(O/'seal_B.json')
    # Only the single panel explicitly released to this process is opened.
    y=released(x,file);test=readback_check(x,y)
    if k=='B':
        limit=bfit(y,units)
        js('seal_B.json',dict(pre=sha(O/'preregistered.json'),source=sha(file),readback=test,
                predictions=sha(O/'predictions.npz'),weights=sha(O/'weights.npz'),cost_limit=limit))
        q=locked()
    with np.load(O/'predictions.npz',allow_pickle=False)as doc:
        f,c=run(x,y,doc,q['cost_limit'])
    if k=='C':
        pick=selection(f,c)
        js('seal_C.json',dict(parent=sha(O/'seal_B.json'),source=sha(file),readback=test,selected=pick))
        print('C selection',pick)
    if k=='F':
        js('seal_F.json',dict(parent=sha(O/'seal_C.json'),source=sha(file),readback=test,selected=select['selected']))
    print(k,sha(O/('seal_'+k+'.json')),test)
if __name__=='__main__':
    arg=ArgumentParser();arg.add_argument('panel',choices=['plan','B','C','F']);arg.add_argument('file',type=Path,nargs='?')
    q=arg.parse_args()
    if q.panel=='plan':pre()
    else:
        if q.file is None:raise ValueError('pass only the authorized panel file')
        stage(q.panel,q.file)
