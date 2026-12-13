"""Independent per-hour action/return replay and descriptive paired date comparisons."""
from source import *
from argparse import ArgumentParser
def records(k,name):
    with (O/(k+'_'+name+'.csv')).open()as f:return list(csv.DictReader(f))
def action(x,arrays,arm,limit):
    base=arm if arm in get('preregistered.json')['forecast']else 'direct_full'
    u=arrays[x.k+'__'+base+'__liquidity'][:,0]
    V=[arrays[x.k+'__'+base+'__q'+str(j)].reshape(-1,len(patterns(j)),3)*4 for j in range(4)]
    counts=np.zeros(4,int);table=np.zeros((x.n,2),'i1')
    for i,pos in enumerate(x.ix):
        j=pos%4;idx=counts[j];counts[j]+=1
        if arm=='wait' or (arm!='no_gate' and u[i]<.9) or (arm!='no_cost' and x.cost[i]>limit):continue
        for r in (1,2):
            scores={0:-np.inf,1:-np.inf,-1:-np.inf}
            for a,seq in enumerate(patterns(j)):
                if np.count_nonzero(seq)>r:continue
                if arm=='immediate' and np.count_nonzero(seq[1:]):continue
                value=V[j][idx,a];v=value[1]if arm=='nominal'else min(value)
                scores[seq[0]]=max(scores[seq[0]],v)
            if max(scores[1],scores[-1])>scores[0]+.05:table[i,r-1]=1 if scores[1]>=scores[-1]else -1
    assert np.array_equal(table,arrays[x.k+'__'+arm+'__table'])
    tape=np.zeros(len(x.t),'i1');pad=np.zeros((len(x.t),2),'i1');pad[x.ix]=table
    for h in range(x.hr):
        r=2
        for j in range(4):
            a=pad[4*h+j,r-1]if r else 0;tape[4*h+j]=a
            if a:r-=1
    assert np.array_equal(tape,arrays[x.k+'__'+arm+'__actions'])
    return tape
def hour(p,a,fee):
    known=miss=0
    def recur(i):
        nonlocal known,miss
        if i==4:return 0.,0.
        lo,hi=recur(i+1)
        if not a[i]:return 15*lo/16,15*hi/16
        gross,cost=p[i]
        if np.isnan(gross):miss+=1;return -4.,4.
        reward=a[i]*gross-cost-fee;known+=reward
        clip=lambda v:min(4.,max(-4.,v))
        return clip(reward+15*lo/16),clip(reward+15*hi/16)
    lo,hi=recur(0)
    return known,lo,hi,miss
def paired(k):
    # Comparisons made after the lock. Sign flips are diagnostics under an artificial
    # exchangeability null, not confidence or ex ante selection statements.
    rows=records(k,'dates');names=list(get('preregistered.json')['forecast'])
    references=['direct_full']
    if k=='F':references=list(dict.fromkeys(references+[get('seal_C.json')['selected']['forecast']]))
    data={(r['arm'],int(r['utc'])):float(r['loss'])for r in rows if r['group']=='all'}
    days=sorted(set(q for n,q in data));out=[]
    groups=['all']+(['later_UTC','december']if k=='F'else [])
    for tag in groups:
        d=[i for i in days if tag=='all'or i>(20776 if tag=='later_UTC'else 20787)]
        reverse=np.array(list(product([-1.,1.],repeat=len(d))))
        keep=np.array([~np.isin(d,b)for n in range(3)for b in combinations(d,n)])
        for ref in references:
            for name in names:
                if name==ref:continue
                diff=np.array([data[name,q]-data[ref,q]for q in d])
                means=(keep@diff)/keep.sum(1);observed=abs(diff.sum())
                frac=float((abs(reverse@diff)>=observed-1.e-12).mean())
                out.append(dict(panel=k,group=tag,reference=ref,alternative=name,dates=len(d),advantage=diff.mean(),
                    positive_dates=int((diff>1.e-12).sum()),floor=means.min(),ceiling=means.max(),sign_sensitivity=frac))
    save(k+'_paired.csv',out)
def audit(k,file):
    q=get('seal_'+k+'.json');assert q['source']==sha(file)
    assert get('seal_B.json')['predictions']==sha(O/'predictions.npz')
    x=load(k);p=np.load(file,allow_pickle=False)[k+'_pay'];arrays=np.load(O/'predictions.npz',allow_pickle=False)
    log=records(k,'stress');spec=get('preregistered.json')
    cells={(r['arm'],int(r['lag']),float(r['fee'])):r for r in log if r['group']=='all'}
    errs=[];count=0;nt=0;daily=[]
    for n in list(spec['forecast'])+spec['additional_controls']:
        tape=action(x,arrays,n,get('seal_B.json')['cost_limit']);nt+=len(tape)
        for l,lag in enumerate(LAGS):
            for f in FEES:
                label=cells[n,lag,f]
                v=np.array([hour(p[4*h:4*h+4,l],tape[4*h:4*h+4],f)for h in range(x.hr)])
                sums=v.sum(0);assert np.isfinite(v).all()
                for i,col in enumerate(('known_cash','lower','upper','holes')):errs.append(abs(sums[i]-float(label[col])))
                a0=b0=np.inf
                for m in range(3):
                    for removed in combinations(x.days,m):
                        r=v[~np.isin(x.h,removed)].mean(0)
                        a0=min(a0,r[0]);b0=min(b0,r[1])
                errs.extend([abs(a0-float(label['cash_floor'])),abs(b0-float(label['ndu_floor']))])
                assert int(label['passed'])==int(a0>1.e-12 and b0>1.e-12 and not sums[3])
                count+=1
    assert max(errs)<1.e-9
    paired(k);js(k+'_audit.json',dict(panel=k,seal=sha(O/('seal_'+k+'.json')),max_error=max(errs),stress=count,action_slots=nt))
if __name__=='__main__':
    a=ArgumentParser();a.add_argument('panel',choices=['B','C','F']);a.add_argument('file',type=Path)
    q=a.parse_args();audit(q.panel,q.file)
