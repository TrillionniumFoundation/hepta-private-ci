"""Recompute decisions without calling the pairing/issue routine. Score before and after GUI."""
from pathlib import Path
import json,sys,re,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from organ import load,check,sha,np,Cell
from contract import tasks
from devices import batches
from pairing import encode,save

def recover(dest):
    seed=4200000000000000+int('df6ac8',16)
    order=np.random.default_rng(seed+1000000).permutation(480)
    y=[]
    primary=[];control=[];alternate=[]
    for j,s in enumerate(tasks.HELDOUT_SCENARIOS):
        histories=[]
        for k in range(80):
            obs,labels=tasks.episode(s,seed+j*100000+k//2,(-1)**k)
            histories.append(obs[:,0].tolist())
            y.append(int(labels[-1]))
        b=np.asarray(histories,dtype=np.int8)
        x=dest.decide(b)
        primary.extend(x['hcsn'])
        alternate.extend(x['ewma'])
        control.extend(dest.base.status(b)['hcsn'])
    vals=[np.where(np.asarray(z)[order]>0,1,-1).astype('i1') for z in [primary,control,alternate]]
    return order,np.asarray(y)[order],vals

def verify(work,epc,out,dense=False,office=False):
    if dense:
        u=Cell(*[(out/('0_'+str(t)+'.dense')).read_bytes() for t in [34,37]],'both')
    else:u=load(epc,out)
    source=json.loads((out/'ISSUED.json').read_bytes())
    check(source==json.loads((D/'ISSUED.json').read_bytes()))
    order,y,(s,p,e)=recover(u)
    check(sha(order.astype('<u4').tobytes())==source['order'])
    check(sha(s.tobytes())==source['signs'] and sha(p.tobytes())==source['previous'])
    raw=[(work/'joint_listen'/'held'/('u%03d.bin'%i)).read_bytes() for i in range(480)]
    check(sha(''.join(map(sha,raw)).encode('ascii'))=='8b94393d6cd6bc6cfc09ce973dd9ad6715ca140d67e145a6623363fd83e35761')
    d=[]
    for b in raw:
        r=u.hear(b)
        check(r['external_actions']==0 and r['authority']=='DENY_ALL')
        d.append(-1 if r['digit'] is None else r['digit'])
    d=np.asarray(d,'<i2')
    ix=np.flatnonzero(d>=0)
    check(sha(d.tobytes())==source['audio'] and len(ix)==source['accepted'])
    ref=np.arange(480)%10
    start=40+(13*np.arange(480)+7)%50
    target=start+y*ref
    proposed=start+s*d
    packet=(out/'REQUEST.json').read_bytes()
    check(sha(packet)==source['forecast'])
    obj=json.loads(packet)
    check(ix.tolist()==obj['indices'] and obj['answers']==proposed[ix].tolist())
    for i,cmd in zip(ix,obj['proposals'],strict=True):
        a,word,b=re.fullmatch(r'([0-9]{2}) \| (增加|扣除) ([0-9])',cmd).groups()
        check(int(a)==start[i] and int(b)==d[i] and (word=='增加')==(s[i]==1))
    groups=batches(out)
    follow='def41d1db01e2480dc7b884c0d68cf145be5c49c'
    selected={}
    for i in sorted(ix.tolist(),key=lambda i:(hashlib.sha256(f'{follow}/{i}'.encode()).digest(),i)):
        selected.setdefault(i//10,i)
    check(list(selected.values())[:16]==groups[1]['chosen'])
    check(sum([b['chosen'] for b in groups[2:]],[])==ix.tolist())
    check(source['positions']==groups[0]['chosen'])
    def summary(ids):
        ans=dict(n=len(ids),speakers=len(set(int(i)//10 for i in ids)),zero=int(np.sum(ref[ids]==0)))
        matches={}
        for name,v in [('current',s),('pst2',p),('ewma',e)]:
            h=d[ids]==ref[ids]
            a=v[ids]==y[ids]
            arithmetic=(start+v*d)[ids]==target[ids]
            matches[name]=a&h
            ans[name]={k:int(np.sum(x)) for k,x in [('audio',h),('signal',a),('both',a&h),('answer',arithmetic),
                    ('hidden',arithmetic&~(h&a)),('wrong_both',~a&~h)]}
        now=matches['current']
        for name in ['pst2','ewma']:
            before=matches[name]
            ans[name+'_to_current']={'gain':int((~before&now).sum()),'loss':int((before&~now).sum())}
        return ans
    record={'all':summary(ix),'abstain':480-len(ix),'probe':[summary(r['chosen']) for r in groups[:2]],
            'sign_only':{k:int((v==y).sum()) for k,v in [('current',s),('pst2',p),('ewma',e)]}}
    measured=json.loads((D/'MEASURED.json').read_bytes())
    for key,rep in measured.items():
        check(record['sign_only'][key]==rep['all_signs'])
        for a,b in [('accepted',record['all']),('fixture',record['probe'][0])]:
            for k,n in rep[a].items():check(n==(b['n'] if k=='n' else b[key][k]))
    if office:
        record['batches']=[]
        for j,group in enumerate(groups):
            rec=json.loads((out/('GUI%d.json'%j)).read_bytes())
            ui=rec['report']
            ids=group['chosen']
            check(rec['chosen']==ids and ui['ok'] and ui['private_display'] and ui['cleanup'])
            check(ui['calc_results']==ui['xedit_results']==list(map(str,proposed[ids])))
            check(ui['calc_matches']==ui['xedit_matches']==len(rec['rendered'])==len(ids))
            for z,w in zip(proposed[ids],rec['rendered'],strict=True):
                b=u.base.voice.render([10]+list(map(int,str(z))))
                check(len(b)==w['samples'] and sha(b.tobytes())==w['sha256'])
            record['batches'].append(dict(summary=summary(ids),samples=sum(w['samples'] for w in rec['rendered'])))
    return record
if __name__=='__main__':
    out=Path(sys.argv[3])
    data=verify(Path(sys.argv[1]),Path(sys.argv[2]),out,'--dense' in sys.argv,'--office' in sys.argv)
    save(out/('AUDIT.json' if '--office' in sys.argv else 'INTENT.json'),encode(data))
    print(json.dumps({k:v for k,v in data.items() if k!='batches'},sort_keys=True))
