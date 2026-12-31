"""Offline synthetic checks for the six-slot aggregate scorer. No corpus I/O."""
from pathlib import Path
import sys,json,time
from collections import Counter,defaultdict
from fractions import Fraction
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from six_second import score,_sign

A=[0,0,0,0,0,0]
B=[3,3,3,24,9,3]
NA=[-1]*6
R='reference';C='candidate'
def need(ok):
    if not ok:raise AssertionError('synthetic regression')
def data():
    def part(people,profiles):
        out=[]
        for person,(p,l) in zip(people,profiles):
            for mode,n in enumerate((p,l)):
                for i in range(n):out.append([person,mode]+(B if mode else A))
        return np.asarray(out,dtype=np.int32)
    h=part([500+5*j for j in range(11)],[(50,50)]*11)
    b=part([601+5*j for j in range(10)],[(20,30),(40,50)]+[(50,50)]*8)
    d=part([700+5*j+k for k in range(2,5) for j in range(11)],[(51,49)]+[(50,50)]*32)
    d[:,2:]=A;d[-1,2:]=NA
    return np.vstack((h,b)),d

def base():
    t,d=data()
    p={k:t[:,2:].copy().astype(np.int8) for k in (R,C,'empty')}
    p['empty'][:]=NA
    for speaker in np.unique(t[:,0]):
        ix=np.flatnonzero((t[:,0]==speaker)&(t[:,1]==0))
        l=np.flatnonzero((t[:,0]==speaker)&(t[:,1]==1))
        p[R][ix[0],5]=1;p[R][ix[2],4]=1
        for k in (R,C):
            p[k][ix[1],3]=1;p[k][ix[3]]=NA
        t[l[0],2:]=NA
    return t,p,d

def trial():
    t,p,d=base()
    r=score(t,p,d,R,C)
    need(json.loads(json.dumps(r,allow_nan=False))==r and r['both_pass'])
    need(r['dev_valid']==3299 and r['dev_unique_complete']==1)
    x=r['actual']['combined']['all'];q=x['pair']['six'];u=x['pair']['four']
    need((x['n'],x['known'],x['unscorable'],x['seen'],x['unseen'])==(2040,2019,21,1010,1009))
    need((x['arms'][R]['six']['correct'],x['arms'][C]['six']['correct'])==(1935,1977))
    need((x['arms'][R]['four']['correct'],x['arms'][C]['four']['correct'])==(1956,1977))
    need((q['both_correct'],q['both_wrong'],q['gains'],q['losses'])==(1935,63,42,0))
    need((u['both_correct'],u['both_wrong'],u['gains'],u['losses'])==(1956,63,21,0))
    need(x['arms']['empty']['matched_slots']==0 and x['arms']['empty']['refused']==2040)
    need(q['speaker_sign']['positive']==21 and q['speaker_sign']['p']==2**-20)
    for mode,counts in [('actual',((550,550),(460,480),(1010,1030))),
                        ('nominal',((550,550),(500,500),(1050,1050)))]:
        for key,(a,b) in zip(('hold0','hold1','combined'),counts):
            f=r[mode][key]
            need((f['p']['n'],f['l']['n'],f['all']['n'])==(a,b,a+b))
            need(f['p']['pair']['six']['gains']==2*f['p']['speakers'])
            need(f['l']['pair']['six']['speaker_sign']['tie']==f['l']['speakers'])
            need(f['l']['pair']['six']['speaker_sign']['p']==1.)
            need(f['unknown']['arms']['empty']['six']['correct']==0)
            need(f['unseen']['n']+f['seen']['n']+f['unknown']['n']==a+b)
    need(r['nominal']['combined']['unknown']['n']==81)
    need(r['nominal']['combined']['all']['pair']['six']['both_wrong']==123)
    need(r['nominal']['hold1']['l']['missing_nominal']==20 and r['nominal']['hold1']['p']['missing_nominal']==40)
    flip=score(t,p,d,C,R)
    need(not flip['both_pass'] and flip['actual']['combined']['all']['pair']['six']['losses']==42)
    d[:,2:]=NA
    g=score(t,p,d,R,C)['actual']['combined']['seen']
    need(g['n']==0 and g['arms'][R]['six']['accuracy'] is None and g['pair']['six']['speaker_sign']['p']==1.)
    t[:,2:]=NA
    empty=score(t,{R:p['empty'],C:p['empty']},d,R,C)
    need(not empty['both_pass'] and empty['nominal']['combined']['all']['arms'][R]['matched_slots']==0)
    return dict(n=x['n'],reference_exact=1935,challenger_exact=1977,full_gains=42,four_gains=21,
                exact_sign=q['speaker_sign'],unknown_actual=21,unknown_nominal=81)

def paradox():
    t,d=data();a=t[:,2:].copy();b=t[:,2:].copy()
    for speaker in np.unique(t[:1100,0]):a[np.flatnonzero(t[:,0]==speaker)[0],0]=1
    half=[j for j in np.unique(t[1100:,0]) if (t[:,0]==j).sum()==50]
    full=[j for j in np.unique(t[1100:,0]) if (t[:,0]==j).sum()==100]
    for j in full[:5]:a[np.flatnonzero(t[:,0]==j)[0],0]=1
    b[np.flatnonzero(t[:,0]==half[0])[:4],0]=1
    r=score(t,{R:a,C:b},d,R,C)
    g=r['actual']['hold1']['all']['pair']['six'];h=r['nominal']['hold1']['all']['pair']['six']
    need((g['net'],g['speaker_macro_delta'],h['speaker_macro_delta'])==(1,-.003,.001))
    need(not r['actual']['primary']['passed'] and r['nominal']['primary']['passed'] and not r['both_pass'])
    return dict(hold1_net=g['net'],macro_delta_actual=g['speaker_macro_delta'],
           macro_delta_nominal=h['speaker_macro_delta'],actual_pass=False,nominal_pass=True,both_pass=False)

def signs():
    ways=[1];count=0
    for n in range(22):
        for wins in range(n+1):
            row=_sign(np.array([1]*wins+[-1]*(n-wins)+[0]*(21-n)))
            num=sum(weight for i,weight in enumerate(ways) if abs(2*i-n)>=abs(2*wins-n))
            need(Fraction(row['numerator'],row['denominator'])==Fraction(num,sum(ways)))
            need(row['tie']==21-n and row['nonzero']==n)
            count+=1
        ways=[i+j for i,j in zip([0]+ways,ways+[0])]
    return count

def oracle():
    t,p,d=base()
    rng=np.random.default_rng(61703)
    t=t[np.r_[rng.permutation(1100),1100+rng.permutation(940)]]
    d=d[rng.permutation(3300)]
    for k in (R,C):
        p[k]=t[:,2:].copy()
        for i in range(len(t)):
            flip=rng.integers(11)
            if flip>=9:p[k][i]=NA
            elif flip<6 and p[k][i,0]!=-1:
                p[k][i,flip]=1 if p[k][i,flip]!=1 else 0
    r=score(t,p,d,R,C);cells=0
    for fold in ('hold0','hold1','combined'):
        ids=[i for i in range(len(t)) if fold=='combined' or i//1100==int(fold[-1])]
        for mode in ('actual','nominal'):
            rows=[]
            for i in ids:
                sid,cond,*target=t[i].tolist()
                rows.append((sid,cond,target,p[R][i].tolist(),p[C][i].tolist()))
            if mode=='nominal':
                pop=Counter(x[:2] for x in rows)
                for (sid,cond),n in pop.items():
                    for _ in range(50-n):rows.append((sid,cond,NA,NA,NA))
            for group in ('all','p','l','seen','unseen','unknown'):
                check=r[mode][fold][group]
                for name,cols in [('six',range(6)),('four',[0,1,3,4])]+[
                    (x,[k]) for k,x in enumerate(('command','color','preposition','letter','digit','adverb'))]:
                    subj=defaultdict(lambda:[0,0,0]);out=Counter()
                    for speaker,condition,target,x,y in rows:
                        state='unknown' if target==NA else 'seen' if target==A else 'unseen'
                        if group not in ('all','pl'[condition],state):continue
                        ax=int(target!=NA and all(x[k]==target[k] for k in cols))
                        by=int(target!=NA and all(y[k]==target[k] for k in cols))
                        out[ax,by]+=1
                        s=subj[speaker];s[0]+=1;s[1]+=ax;s[2]+=by
                    q=check['pair'][name]
                    need((out[1,1],out[0,0],out[0,1],out[1,0])==(q['both_correct'],q['both_wrong'],q['gains'],q['losses']))
                    for k,j in ((R,1),(C,2)):
                        if subj:
                            mean=sum(Fraction(x[j],x[0]) for x in subj.values())/len(subj)
                            need(float(mean)==check['arms'][k][name]['speaker_macro'])
                    sign=q['speaker_sign']
                    need((sum(x<y for _,x,y in subj.values()),sum(x>y for _,x,y in subj.values()),sum(x==y for _,x,y in subj.values()))==
                           (sign['positive'],sign['negative'],sign['tie']))
                    cells+=1
    return cells

def mutant():
    done=0
    for test in range(20):
        t,p,d=base();a=R;b=C
        if test==0:t=t[:-1]
        elif test==1:d=d[:-1]
        elif test==2:t=t[::-1]
        elif test==3:d[0,0]=1
        elif test==4:t[0,0]+=5
        elif test==5:t[0,1]=2
        elif test==6:t[1100,1]=1
        elif test==7:d[0,1]=1
        elif test==8:t[2,3]=-1
        elif test==9:d[2,5]=25
        elif test==10:p[C][0,3]=-1
        elif test==11:p[C][0,3]=25
        elif test==12:p[C]=p[C].astype(float)
        elif test==13:p[R]=p[R].astype(np.uint64)
        elif test==14:t=t.astype(bool)
        elif test==15:b=a
        elif test==16:p[C]=p[C][:-1]
        elif test==17:del p[R]
        elif test==18:d[5,3]=-1
        elif test==19:p['']=p[C]
        try:score(t,p,d,a,b)
        except ValueError:done+=1
        else:raise AssertionError('mutation not detected: %d'%test)
    return done

if __name__=='__main__':
    t=time.perf_counter()
    out=dict(scope='synthetic_only',canonical=trial(),denominator_counterexample=paradox(),sign_splits=signs(),
             independent_metric_cells=oracle(),invalid_inputs_rejected=mutant())
    out['wall_seconds']=time.perf_counter()-t
    print(json.dumps(out,allow_nan=False,sort_keys=True,indent=1))
