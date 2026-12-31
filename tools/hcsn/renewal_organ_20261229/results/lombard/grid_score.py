"""Grade the two immutable prediction sets only after both predictions are committed."""
from pathlib import Path
from fractions import Fraction
from math import comb
from collections import Counter
import numpy as np
import json,sys
from grid_model import NAMES,VIDEO,sha
from grid_seal import WEIGHTS,OUTPUTS,ARCHIVES,fingerprint,pinned,verified
from grid_catalog import Catalog,standard
def exact_sign(pos,neg):
    n=pos+neg
    return min(Fraction(1),Fraction(2*sum(comb(n,k) for k in range(min(pos,neg)+1)),1<<n))
def load_parts(src,private,receipt,emission):
    if receipt['weights']!=WEIGHTS or receipt['emission']!=OUTPUTS or receipt['archives']!=ARCHIVES:raise ValueError('freeze mismatch')
    for k in ('alignment','json','audio'):verified(src,k)
    products=json.loads(pinned(emission,OUTPUTS))['emitted']
    groups=[]
    for part in ('hold0','hold1'):
        info=receipt['partitions'][part]
        with np.load(private/(part+'.npz'),allow_pickle=False)as data:pack=dict(data)
        if fingerprint(pack)!=info['predictions']:raise ValueError('prediction mismatch')
        if pack['emitted'].tolist()!=products:raise ValueError('emission mismatch')
        table=Catalog(src,part,False)
        rows=[]
        try:
            for who,r in table.rows:
                u=r['UTTERANCE'] if r['STATUS']=='CORRECT'else r['TRANSCRIPTION']
                target='bgrw'.index(u[1])if standard(u)else -1
                rows.append([who,int(r['COND']=='l'),target])
        finally:table.close()
        meta=np.array(rows,dtype='<i4')
        if info['order']!=sha(meta[:,:2].tobytes()):raise ValueError('ordering mismatch')
        pack['meta']=meta
        groups.append(pack)
    return tuple(groups)
def validate(b,i):
    who,mode,y=b['meta'].T;n=len(y);v=b['valid'];p=b['pred'];perm=b['permutation'];out=b['emitted']
    if not np.all(who%5==i)or not np.isin(mode,[0,1]).all()or not np.isin(y,[-1,0,1,2,3]).all():raise ValueError('metadata')
    if b['names'].tolist()!=list(NAMES)or p.shape!=(n,len(NAMES))or v.shape!=(n,2)or v.dtype!=bool:raise ValueError('schema')
    if p.dtype!=np.int8 or out.shape!=(4,6)or out.dtype!=np.int8:raise ValueError('type')
    if min(p.min(),out.min())< -1 or max(p.max(),out.max())>3:raise ValueError('range')
    if np.any(v[:,1]&~v[:,0])or np.any(v[:,0]&(y<0)):raise ValueError('coverage')
    for k,name in enumerate(NAMES):
        if np.any(p[~v[:,int(name in VIDEO)],k]!=-1):raise ValueError('abstention')
    if np.any(p[:,NAMES.index('seed')]!=p[:,NAMES.index('restored')]):raise ValueError('rollback')
    idx=np.flatnonzero(v[:,1]);q=np.arange(n)
    q[idx]=np.roll(idx,len(idx)//2)
    if not np.array_equal(q,perm)or len(idx)<2:raise ValueError('permutation')
    return dict(rows=n,subjects=len(set(who.tolist())),audio_valid=int(v[:,0].sum()),video_valid=len(idx),
        truth_missing=int((y<0).sum()),conditions_per_person_50=all(Counter(zip(who,mode))[a,c]==50 for a in set(who)for c in [0,1]))
def rate(x,who):
    return sum((Fraction(int(x[who==i].sum()),int((who==i).sum()))for i in set(who)),Fraction(0))/len(set(who))
def pair(z,u,who):
    delta=z.astype(int)-u.astype(int)
    a=[int(delta[who==i].sum())for i in sorted(set(who))]
    pos=sum(t>0 for t in a);neg=sum(t<0 for t in a)
    p=exact_sign(pos,neg)
    return dict(wins=int((delta>0).sum()),losses=int((delta<0).sum()),ties=int((delta==0).sum()),
        both_wrong=int((~z&~u).sum()),net=int(delta.sum()),speaker_mean_net=str(rate(z,who)-rate(u,who)),
        speakers=[pos,neg,len(a)-pos-neg],sign_fraction=str(p),sign=float(p))
def packet_scores(pred,y,readers):
    live=pred>=0;idx=np.clip(pred,0,3)
    ok=live&(y>=0)&(pred==y)
    def evalset(c):
        faithful=live&(c==pred[:,None]).all(1)
        return dict(recovered=int(faithful.sum()),joint=int((ok&faithful).sum()),
            faithful_wrong=int((faithful&~ok).sum()),per_reader=(live[:,None]&(c==pred[:,None])).sum(0).tolist())
    return dict(issued=int(live.sum()),recognition=int(ok.sum()),unique_issued=len(set(pred[live].tolist())),
        observed=evalset(readers[idx]),constant=evalset(readers[0:1].repeat(len(idx),axis=0)),wrong=evalset(readers[(idx+1)%4]))
def summary(meta,pred,readers):
    who,mode,y=meta.T
    rows={}
    correct=(pred==y[:,None])&(y[:,None]>=0)
    for k,name in enumerate(NAMES):
        t=correct[:,k]
        rows[name]=dict(correct=int(t.sum()),abstentions=int((pred[:,k]<0).sum()),speaker_mean=str(rate(t,who)),
                        speaker_accuracy=float(rate(t,who)))
    j=NAMES.index('edited')
    changes={n:pair(correct[:,j],correct[:,k],who)for k,n in enumerate(NAMES)if k!=j}
    return dict(n=len(who),arms=rows,edited_vs=changes,outputs=packet_scores(pred[:,j],y,readers))
def score(a,b):
    rec={};verdict=True
    for i,r in enumerate((a,b)):rec['hold%d'%i]=dict(validation=validate(r,i))
    if len(a['meta'])+len(b['meta'])!=2100 or not np.array_equal(a['emitted'],b['emitted']):raise ValueError('population')
    for key,cases in [('hold0',[a]),('hold1',[b]),('combined',[a,b])]:
        meta=np.vstack([t['meta']for t in cases]);pred=np.vstack([t['pred']for t in cases])
        s=rec.setdefault(key,{})
        for label,g in [('all',np.ones(len(pred),dtype=bool)),('p',meta[:,1]==0),('l',meta[:,1]==1)]:
            s[label]=summary(meta[g],pred[g],a['emitted'])
        test=s['all']['edited_vs']['audio']
        if key!='combined':
            verdict&=test['net']>0 and Fraction(test['speaker_mean_net'])>0
        else:verdict&=Fraction(test['sign_fraction'])<Fraction(1,20)
    rec['primary_pass']=bool(verdict)
    return rec
def run(src,private,receipt,digest,emission,dest):
    refs=json.loads(pinned(receipt,digest))
    a,b=load_parts(src,private,refs,emission)
    r=score(a,b);r['seal_digest']=digest
    out=json.dumps(r,sort_keys=True,indent=1)+'\n'
    dest.open('xb').write(out.encode())
    print(dest.name,sha(out.encode()),flush=True)
    return a,b,r
if __name__=='__main__':
    a,b,r=run(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5]),Path(sys.argv[6]))
    for key in ('hold0','hold1','combined'):print(key,r[key]['all']['edited_vs']['audio'])
    print('primary_pass',r['primary_pass'])
