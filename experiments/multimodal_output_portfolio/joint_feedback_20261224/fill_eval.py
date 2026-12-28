"""Value observable partial completion, proper early delivery and the transferred continuous model."""
import json
import time
import numpy as np
import torch
from fill_opt import Fill,tasks,C,require,account,RATES,STYLES,VIEWS
from stop_price import digest,write
from resource_opt import aggregate
from downside import Driver,weight,verify_native
from endo_eval import MAIN,Controller,sample


def recurse(task,y,log):
    # The reference filtration is held fixed for all policies within one view.
    # P moves only with the observable context groups, never the settlement shock.
    def combine(values,p,lam):
        return Driver(p/p.sum()).solve(np.array(values),lam,log)[0]
    def go(ix,depth,p):
        lam=weight(p,'forward')
        if depth>=4 or (depth==3 and not task.charge[ix[0]]):
            return combine(y[ix],task.w[ix],lam)
        key=[task.first,task.confirm,task.charge,task.last][depth][ix]
        values=[]
        probs=[]
        for label in np.unique(key):
            take=ix[key==label]
            probs.append(task.w[take].sum())
            new=p
            if task.view!='shock4':
                if depth in (0,3):
                    new=(p+label%2)/2
            elif depth==3:
                new=(p+(label+.5)/4)/2
            values.append(go(take,depth+1,new))
        return combine(values,np.array(probs),lam)
    return float(go(np.arange(task.n),0,.5))


def contrast(task,p,x,y):
    ids=np.tile(p,len(task.events))
    require(len(ids)==len(x)==len(y),'events')
    def value(take):
        w=task.w[take]
        w=w/w.sum()
        return float(aggregate(x[take],w,1.)[0]-aggregate(y[take],w,1.)[0])
    alone=np.array([value(ids==k) for k in np.unique(ids)])
    drop=[value(ids!=k) for k in np.unique(ids)]
    return dict(delta=value(np.ones(len(ids),bool)),win=int((alone>1.e-12).sum()),
                loss=int((alone< -1.e-12).sum()),delete_one=[min(drop),max(drop)])


@torch.no_grad()
def transfer(task,net,obs,ref):
    x,geometry,shock=obs
    h,request=net.begin(x)
    a,b=[],[]
    for _,frac,cont,_ in task.events:
        confirmed=frac*request
        a.append(confirmed.numpy())
        b.append(net.finish(h,confirmed,geometry,shock,True)[0].numpy()
                 if cont else np.zeros_like(a[-1]))
    first=np.concatenate(a)
    late=np.concatenate(b)
    base=ref[:4]*task.frac[:,None]
    wait=ref[4:]*task.charge[:,None]
    return dict(neural=account(task,first,late),shared=account(task,base,wait))


def evaluate(args,src,source,baseline,old,root,cache,trained,weights,exe,build,
             inputs,models,freeze,out):
    start=time.perf_counter()
    ctx,bundle,ref,p,obs,target=sample(args,src,source,baseline,root,old,cache,False)
    training=json.loads(freeze.read_bytes())
    record=json.loads(trained.read_bytes())
    path=weights/f'{MAIN}_32.pt'
    require(digest(path)==record['models'][MAIN]['history']['32']['file'] and
          record['inputs']==training['source']==digest(inputs) and digest(old)==record['anchor']
          and digest(build)==record['build'],'weights')
    net=Controller(bundle,ref,'phase')
    net.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    tables,utilities,comp,transfer_values={},{},{},{}
    log=[]
    with np.load(cache,allow_pickle=False) as d:
        for name,(view,eta,risk,mode) in tasks():
            path=models/(name+'.npy')
            require(digest(path)==training['models'][name]['file'],'controls')
            x=np.load(path,allow_pickle=False)
            t=Fill(d['q'],d['w'],d[view],view,eta,risk,mode)
            a,b=t.extract(x)
            row,y=account(t,a,b)
            require(abs(y-t.assess(x)[-1]).max()<1.e-11,'valuation')
            tables[name]=dict(**row,downside=recurse(t,y,log),wrong=t.wrong_fill(x))
            utilities[name]=y
            if view=='phase' and risk=='fixed' and mode=='full':
                i=RATES.index(eta)
                controls=transfer(t,net,obs,ref)
                transfer_values[i]={}
                for k,(v,u) in controls.items():
                    transfer_values[i][k]=dict(**v,downside=recurse(t,u,log),
                                               vs_full=contrast(t,p,u,y))
                transfer_values[i]['paired']=contrast(t,p,controls['neural'][1],controls['shared'][1])
        for name,(view,eta,risk,mode) in tasks():
            if mode!='full':
                continue
            t=Fill(d['q'],d['w'],d[view],view,eta,risk,mode)
            prefix=name[:-5]
            i=RATES.index(eta)
            pairs={m:prefix+'_'+m for m in STYLES[:-1]}
            pairs.update(neutral=f'{view}_{i}_neutral_full',plain=f'plain_{i}_{risk}_full')
            comp[prefix]={k:contrast(t,p,utilities[name],utilities[z]) for k,z in pairs.items()}
    ctx.check()
    native=verify_native(exe,build,log)
    write(out,dict(freeze=digest(freeze),trained=digest(trained),panel=digest(baseline),
                 native=native,models=tables,comparisons=comp,transfer=transfer_values,
                 elapsed=time.perf_counter()-start))
