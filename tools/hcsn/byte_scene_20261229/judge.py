"""File and writing-system comparisons. Only the UDHR records can serve as this held panel."""
from pathlib import Path
import sys,json
import numpy as np
from ..byte_retention_20261229.judge import compare,group_rows
from .run import LAGS,pins,PINS,need
from .model import KEYS,CORE,MAIN,fingerprint


def dimension(tables,w):
    gain={}
    loss={}
    for k,t in tables.items():
        regular=t[:,0] if k!='whole' else t
        primary=regular[:,MAIN]
        loss[k]=dict(zip(KEYS,map(float,regular.mean(0))))
        d={name:regular[:,KEYS.index(name)]-primary for name in (*CORE,'fixed')}
        if k!='whole':
            d.update(wrong=t[:,1,MAIN]-primary,absent=t[:,2,MAIN]-primary)
        gain[k]={name:compare(x,w[k]) for name,x in d.items()}
    focus=[(k,v) for t in ('whole','128','256') for k,v in gain[t].items()]
    return dict(n=len(tables['whole']),loss=loss,gain=gain,
                passed=all(v['passed'] for k,v in focus if k!='fixed'),
                variable_passed=all(v['passed'] for k,v in focus if k=='fixed'))


def judge(folder):
    lock=pins()
    idx=json.loads((folder/'INDEX.json').read_bytes())
    mode=idx['mode']
    fresh=mode=='udhr'
    need(idx['pins']==PINS and tuple(idx['arms'])==KEYS and idx['independent']==fresh,'plan')
    files=idx['files']
    need(len(files)=={'dev':13,'held':16,'udhr':24}[mode],'size')
    data={k:[] for k in ('whole',*map(str,LAGS))}
    for i,r in enumerate(files):
        if fresh:
            name=f'{i:02d}.json'
            need(r['cases']==name,'order')
            buf=(folder/name).read_bytes()
            need(fingerprint(buf)==r['case_sha256'],'digest')
            v=json.loads(buf)
            z=lock['files'][i]
            need(r['key']==z['path'] and r['offsets']==z['starts'] and r['group']==z['group'] and
                 r['sha256']==z['sha256'] and r['n']==6144,'sample')
            need(tuple(v['arms'])==KEYS and all(r[k]==v[k] for k in
                 ('key','offsets','group','sha256','n','overlap')),'identity')
            data['whole'].append(v['whole'])
            for k in map(str,LAGS):
                x=np.asarray(v['lags'][k])
                need(x.shape==(16,3,len(KEYS)) and np.isfinite(x).all() and x.min()>=0,'window')
                if int(k)>=32:need(np.all(x[:,:,0]==x[:,:1,0]),'static drift')
                data[k].append(x.mean(0))
        else:
            need(r['old_delta']<2.e-13,'baseline reproduction')
            data['whole'].append(r['whole'])
            for k in map(str,LAGS):data[k].append(r['means'][k])
    m={k:np.asarray(v) for k,v in data.items()}
    for k,u in m.items():
        shape=(len(files),len(KEYS)) if k=='whole' else (len(files),3,len(KEYS))
        need(u.shape==shape and np.isfinite(u).all() and u.min()>=0,'document')
    w={k:[v['n'] if k=='whole' else len(v['offsets']) for v in files] for k in m}
    issued=sum(w['whole'])+960*sum(w['256'])
    need(issued==idx['traffic']['issued'],'targets')
    groups=np.asarray([v['group'] for v in files])
    g={k:group_rows(x,groups) for k,x in m.items()}
    file=dimension(m,w)
    group=dimension(g,{k:np.ones(len(v)) for k,v in g.items()})
    matches=sum(v['overlap'] for v in files)
    eligible=bool(fresh and not matches)
    ans=dict(mode=mode,eligible=eligible,matches=matches,issued=issued,
             whole_targets=sum(w['whole']),windows=sum(w['256']),arms=list(KEYS),file=file,group=group,
             main_passed=bool(eligible and file['passed'] and group['passed']),
             variable_passed=bool(eligible and file['variable_passed'] and group['variable_passed']))
    for label,keys,arrays in [('documents',[f['key'] for f in files],m),('groups',sorted(set(groups)),g)]:
        ans[label]={str(key):{k:v[i].tolist() for k,v in arrays.items()} for i,key in enumerate(keys)}
    return ans


if __name__=='__main__':
    print(json.dumps(judge(Path(sys.argv[1])),allow_nan=False,separators=(',',':')))
