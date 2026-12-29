"""Score the locked arms. Group means average the document means within each group."""
import sys,json,math
from pathlib import Path
import numpy as np
from .field import ARMS,TREAT,PRIMARY,fingerprint
from .run import LAGS,PRIOR,pins,PINS,need,compare_prior


def compare(x,weights):
    need(len(x)>2 and np.isfinite(x).all(),'set')
    n=len(x)
    cut=math.ceil(.1*n)
    win=int(np.sum(x>0))
    return dict(mean=float(np.mean(x)),weighted=float(np.average(x,weights=weights)),
                median=float(np.median(x)),trim_top=float(np.mean(np.sort(x)[:-cut])),
                positive=win,negative=int(np.sum(x<0)),tie=int(np.sum(x==0)),
                passed=bool(np.mean(x)>0 and win*2>n))


def group_rows(v,names):
    return np.stack([v[names==a].mean(axis=0) for a in sorted(set(names))])


def dimension(means,weights):
    compare_set={}
    sheet={}
    for k,v in means.items():
        regular=v if k=='whole' else v[:,0]
        field=regular[:,TREAT]
        sheet[k]=dict(zip(ARMS,map(float,regular.mean(0))))
        ux={name:regular[:,ARMS.index(name)]-field for name in PRIMARY}
        if k!='whole':
            ux.update(wrong=v[:,1,TREAT]-field,absent=v[:,2,TREAT]-field)
        compare_set[k]={c:compare(arr,weights[k]) for c,arr in ux.items()}
    passed=all(b['passed'] for k in ('whole','128','256') for b in compare_set[k].values())
    return dict(n=len(means['whole']),passed=passed,loss=sheet,gain=compare_set)


def judge(folder):
    lock=pins()
    idx=json.loads((folder/'INDEX.json').read_bytes())
    base=json.loads((PRIOR/'RECORDS.json').read_bytes())
    need(idx['pins']==PINS and tuple(idx['arms'])==ARMS and idx['mode'] in ('held','dev'),'protocol')
    held=idx['mode']=='held'
    files=idx['files']
    need(len(files)==(16 if held else 13),'sample')
    metrics={key:[] for key in ['whole',*map(str,LAGS)]}
    overlap=0
    docs=[]
    for i,r in enumerate(files):
        name=f'{i:02d}.json'
        need(name==r['cases'],'order')
        raw=(folder/name).read_bytes()
        need(fingerprint(raw)==r['sha256'],'digest')
        v=json.loads(raw)
        need(all(v[k]==r[k] for k in ('key','group','identity','offsets','overlap','n'))
             and tuple(v['arms'])==ARMS,'metadata')
        need(len(v['whole'])==len(ARMS) and np.isfinite(v['whole']).all() and
             (np.array(v['whole'])>=0).all(),'whole')
        if held:
            z=lock['books'][i]
            need(v['identity']==z['sha256'] and v['key']==z['path'] and v['group']==z['group'] and
                v['offsets']==z['event'] and len(v['offsets'])==48 and v['n']==384*48,'locked plan')
        else:
            key=list(base['files'])[i]
            old=base['files'][key]
            need(v['identity']==old['digest'] and v['key']==key and v['group']==Path(key).stem and
                v['offsets']==list(range(0,old['n']-383,385)) and old['match']==v['overlap'],'panel')
            compare_prior(v,old)
        overlap+=v['overlap']
        m=len(v['offsets'])
        scores={'whole':v['whole']}
        metrics['whole'].append(v['whole'])
        for lag in map(str,LAGS):
            a=np.asarray(v['cases'][lag],dtype=np.float64)
            need(a.shape==(m,3,len(ARMS)) and np.isfinite(a).all() and (a>=0).all(),'scores')
            if int(lag)>=32:need(np.all(a[:,0:1,0]==a[:,:,0]),'static drift')
            t=a.mean(axis=0)
            metrics[lag].append(t)
            scores[lag]=t.tolist()
        docs.append(dict(key=v['key'],scores=scores))
    x={k:np.asarray(y) for k,y in metrics.items()}
    w={k:[f['n'] if k=='whole' else len(f['offsets']) for f in files] for k in metrics}
    n_all=sum(w['whole'])
    nw=sum(w['256'])
    need(idx['issued']==n_all+nw*960 and idx['mass_calls']==idx['queries'] and
         idx['clocks_sha256']==base['q24_sha'],'volume')
    doc=dimension(x,w)
    groups=np.array([v['group'] for v in files])
    y={k:group_rows(v,groups) for k,v in x.items()}
    grp=dimension(y,{k:np.ones(len(y[k])) for k in y})
    summary=dict(mode=idx['mode'],whole_targets=n_all,windows=nw,overlap=overlap,issued=idx['issued'],
         document=doc,eligible=held and not overlap,
         both_passed=bool(held and not overlap and doc['passed'] and grp['passed']),
         arms=list(ARMS),files=docs)
    if held:
        summary['group']=grp
        summary['group_details']=[dict(name=g,scores={k:t[i].tolist() for k,t in y.items()})
                                  for i,g in enumerate(sorted(set(groups)))]
    return summary


if __name__=='__main__':
    print(json.dumps(judge(Path(sys.argv[1])),indent=2,allow_nan=False))
