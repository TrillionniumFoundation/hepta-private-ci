"""Equal-language and equal-script decisions on the complete published arrays."""
import json,sys,math
from pathlib import Path
from ..byte_retention_20261229.judge import compare,group_rows
from .run import pins,PINS,LAGS
from .model import need,ARMS,TREAT,np,fingerprint


def evaluate(data):
    scores={}
    gains={}
    for k,arr in data.items():
        a=arr if k=='whole' else arr[:,0]
        scores[k]=dict(zip(ARMS,map(float,a.mean(0))))
        m=a[:,TREAT]
        columns={key:a[:,j]-m for j,key in enumerate(ARMS[:TREAT])}
        if k!='whole':columns.update(wrong=arr[:,1,TREAT]-m,absent=arr[:,2,TREAT]-m)
        gains[k]={name:compare(v,np.ones(len(m))) for name,v in columns.items()}
    failed={k:[name for name,x in gains[k].items() if not x['passed']] for k in ('whole','128','256')}
    return dict(passed=not any(failed.values()),failed=failed,loss=scores,gain=gains)


def judge(folder):
    old,new=pins()
    idx=json.loads((folder/'INDEX.json').read_bytes())
    fresh=idx['mode']=='new'
    target=new if fresh else old
    need(idx['mode'] in ('dev','new') and idx['pins']==PINS and tuple(idx['arms'])==ARMS and
         idx['source']==target['sha256'],'panel')
    rows={k:[] for k in ('whole',*map(str,LAGS))}
    flags=[]
    files=target['files']
    need([f['source'] for f in idx['files']]==files,'selection')
    for i,r in enumerate(idx['files']):
        name=f'{i:02d}.json'
        need(name==r['cases'],'order')
        b=(folder/name).read_bytes()
        need(fingerprint(b)==r['sha256'],'digest')
        data=json.loads(b)
        need(data['source']==files[i] and data['n']==6144 and tuple(data['arms'])==ARMS and
             data['overlap']==r['overlap'] and 0<=r['overlap']<=16,'metadata')
        flags.append(r['overlap'])
        rows['whole'].append(data['whole'])
        for k in map(str,LAGS):
            a=np.asarray(data['lags'][k])
            need(a.shape==(16,3,len(ARMS)) and np.isfinite(a).all() and a.min()>=0 and
                 np.max(abs(a[:,:,0]-math.log(256)))<1.e-12,'lag')
            rows[k].append(a.mean(axis=0))
    d={k:np.asarray(x) for k,x in rows.items()}
    need(d['whole'].shape==(len(files),len(ARMS)) and (d['whole']>=0).all() and
         np.isfinite(d['whole']).all() and
         np.max(abs(d['whole'][:,0]-math.log(256)))<1.e-12,'whole')
    scripts=np.array([v['group'] for v in files])
    grouped={k:group_rows(x,scripts) for k,x in d.items()}
    language=evaluate(d)
    script=evaluate(grouped)
    ok=bool(fresh and not any(flags))
    n=len(files)
    need(idx['traffic']['reads']==21504*n and idx['traffic']['spikes']==23552*n,'target count')
    res=dict(mode=idx['mode'],eligible=ok,overlap=sum(flags),arms=list(ARMS),windows=16*n,
             whole_targets=6144*n,issued=21504*n,language=language,script=script,
             passed=bool(ok and language['passed'] and script['passed']))
    for k,names,means in [('documents',[f['language'] for f in files],d),
                          ('groups',sorted(set(scripts)),grouped)]:
        res[k]={str(z):{j:u[i].tolist() for j,u in means.items()} for i,z in enumerate(names)}
    return res


if __name__=='__main__':
    print(json.dumps(judge(Path(sys.argv[1])),separators=(',',':'),allow_nan=False))
