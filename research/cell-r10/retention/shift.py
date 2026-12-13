"""Frozen exploratory resplits. No official CLINC test text used in fit/calibration/evaluation."""
import os
for flag in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[flag]='1'
from feed import *
import random
import numpy as np
from scipy.sparse import hstack
from sklearn.preprocessing import StandardScaler,normalize
from sklearn.svm import LinearSVC
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer

ALT='fa9553312b1dba54b1be0aae2d30b13171f898e5'
SOURCE={
    'HWU64':('email_addcontact email_sendemail email_query email_querycontact play_game play_audiobook recommendation_movies',
             'news_query qa_stock qa_factoid social_query social_post play_podcasts'),
    'SNIPS':('RateBook SearchCreativeWork','SearchScreeningEvent'),
    'BANKING77-OOS':('automatic_top_up top_up_failed request_refund failed_transfer beneficiary_not_allowed transfer_not_received_by_recipient',
                     'pending_transfer pending_top_up top_up_reverted transfer_timing verify_top_up why_verify_identity transfer_fee_charged cash_withdrawal_charge')}
EXPOSED=set('how_busy order restaurant_reviews income meal_suggestion travel_suggestion distance spending_history calculator yes no maybe directions definition insurance'.split())
def key(t):
    return uid('r10/fresh/'+t)
def ext(repo,exclude):
    train=[];valid=[];test=[]
    pool=defaultdict(set)
    for source in SOURCE:
        for fold in ('train','valid','test'):
            def fetch(kind):
                path=f'{ALT}:Datasets/{source}/{fold}/{kind}'
                return subprocess.check_output(['git','-C',repo,'show',path],text=True).splitlines()
            for s,k in zip(fetch('seq.in'),fetch('label'),strict=True):
                s=norm(s)
                if s and s not in exclude:
                    pool[s].add((source,k))
    for source,(p,q) in SOURCE.items():
        assert not (set(p.split())&set(q.split()))
        def sample(labels):
            return sorted([s for s,v in pool.items()if len(v)==1 and next(iter(v))[0]==source and next(iter(v))[1] in labels.split()],key=key)
        train_keys=sample(p)
        test_keys=sample(q)
        assert len(train_keys)>=640 and len(test_keys)>=283
        train.extend((s,'oos',source)for s in train_keys[:540])
        valid.extend((s,'oos',source)for s in train_keys[540:640])
        test.extend((s,'oos',source)for s in test_keys[:283])
    return train,valid,test

def prepare(cl,other,within=False,proxy=True):
    full=load(cl,'data_full',FULL)
    split=defaultdict(list)
    for t,c in full['train']:
        split[c].append(t)
    seen=set()
    # Training examples displayed during dictionary construction never enter a new holdout.
    for c,a in split.items():
        seen.update(map(norm,random.Random(321).sample(a,2)))
        if c in EXPOSED:
            seen.update(map(norm,random.Random(449).sample(a,12)))
    held=set(sorted(split,key=key)[:25]) if within else set()
    known=set(split)-held
    train=[];valid=[];test=[]
    rows=read(cl,'train',True)
    for k in sorted(split):
        allowed=sorted([t for t,c in rows if c==k and t not in seen],key=key)
        target=30 if not within else (34 if k in held else 36)
        assert len(allowed)>=target
        if k in held:
            test.extend((t,'oos','removed')for t in allowed[:target])
        else:
            holdout=set(allowed[:target])
            test.extend((t,k,'known')for t in sorted(holdout))
            train.extend((t,k,'known')for t,c in rows if c==k and t not in holdout)
    train.extend((t,k,'cl') for t,k in rows if k=='oos')
    valid.extend((t,k,'known'if k!='oos'else 'cl')for t,k in read(cl,'val',True)if k not in held)
    extra=sorted(read(cl,'extra'),key=key)
    assert len(extra)==151
    test.extend((t,'oos','plus')for t in extra[:150 if within else 151])
    if not within:
        banned=set(extra)|{norm(s)for fold in full.values()for s,_ in fold}
        x,y,z=ext(other,banned)
        if proxy:
            train.extend(x);valid.extend(y)
        test.extend(z)
    assert len(test)==5500 and sum(t=='oos'for s,t,g in test)==1000
    assert len({s for s,t,g in train+valid+test})==len(train+valid+test)
    assert not {s for s,t,g in test}&seen
    assert {t for s,t,g in train if t!='oos'}==known
    return [sorted(x,key=lambda q:uid(q[0]))for x in (train,valid,test)]

def features(tr,lab,va,te):
    y=np.array(lab)
    old=y!='oos'
    w=TfidfVectorizer(sublinear_tf=True,ngram_range=(1,2)).fit(tr)
    c=TfidfVectorizer(sublinear_tf=True,analyzer='char_wb',ngram_range=(3,5)).fit(tr)
    def enc(t):
        return normalize(hstack([w.transform(t),c.transform(t)]).tocsr())
    x,v,e=map(enc,(tr,va,te))
    def fit(x,y):
        return LinearSVC(C=2,dual=True,tol=1e-5,max_iter=3000,random_state=19).fit(x,y)
    multiclass=fit(x[old],y[old])
    binary=fit(x,old.astype(int))
    def primary(z,txt):
        mat=multiclass.decision_function(z)
        mx=np.sort(mat,axis=1)[:,-3:]
        top=multiclass.classes_[mat.argmax(1)]
        return np.stack([mx[:,2],mx[:,2]-mx[:,1],mx[:,1]-mx[:,0],binary.decision_function(z),np.log1p(z.getnnz(axis=1)),np.log1p(list(map(len,txt)))],axis=1),top
    def second(z):
        values=[]
        for j in range(0,z.shape[0],96):
            d=(z[j:j+96]@x.T).toarray()
            out=[]
            for active in (old,~old):
                sim=np.partition(d[:,active],-12,axis=1)[:,-12:]
                out.extend([sim.max(1),sim.mean(1)])
            out.append(out[0]-out[2]);out.append(out[1]-out[3])
            values.append(np.stack(out,axis=1))
        return np.vstack(values)
    return primary(v,va),primary(e,te),lambda:second(v),lambda queue:second(e[queue])

def cut(a,dev,q):
    base=np.sort(a[dev])
    return float(base[int(q*len(base))])
def classify(train,valid,text):
    tr,lab,_=zip(*train); va,val,_=zip(*valid)
    known=np.array(val)!='oos'
    fit=(~known)|np.array([int(uid(t)[-1],16)%2==0 for t in va])
    dev=~fit
    (base,_),(target,pred),memory,review=features(tr,lab,va,text)
    def learn(x):
        return make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',random_state=19,max_iter=500)).fit(x[fit],known[fit].astype(int))
    fast=learn(base)
    a=fast.decision_function(base); b=fast.decision_function(target)
    slowbase=np.hstack([base,memory()])
    slow=learn(slowbase)
    sec=slow.decision_function(slowbase)
    results={}
    for p in (.0025,.005,.01,.02):
        immediate=b<cut(a,dev,p)
        candidate=np.flatnonzero(~immediate)
        queue=candidate[np.argsort(b[candidate],kind='stable')[:COST]]
        assert len(queue)==COST
        more=slow.decision_function(np.hstack([target[queue],review(queue)]))<cut(sec,dev,2*p)
        results[str(p)]=(immediate,queue,more)
    return results,pred

def evaluate(name,data):
    tr,va,te=data
    x,y,g=map(np.asarray,zip(*te))
    decisions,pred=classify(tr,va,x)
    counts=Counter(y)
    rec={}
    for p,(auto,queue,more)in decisions.items():
        report={}
        for mode in ('fast','review','oracle'):
            gate=auto.copy()
            if mode!='fast':
                gate[queue]=more if mode=='review'else y[queue]=='oos'
            bad=Counter(y[gate])
            missed=1000-bad['oos']
            fail=sum(10*bad[k]>counts[k]for k in counts if k!='oos')
            report[mode]=dict(missed=missed,false=int(gate.sum())-bad['oos'],lost=int((gate&(pred==y)).sum()),
                max_error=max(bad[k]for k in counts if k!='oos'),violations=fail,
                missed_source=dict(Counter(map(str,g[(~gate)&(y=='oos')]))),
                cost=0 if mode=='fast'else len(queue),pass_empirical=missed<=248 and fail==0)
        rec[p]=report
        h=report['review']
        print(name,p,h['missed'],h['violations'],h['max_error'],h['false'],report['oracle']['missed'],flush=True)
    return dict(train=len(tr),valid=len(va),test=len(te),classes=len(counts)-1,
                primary='0.005/review',test_index=uid(''.join(uid(s)for s in x)),policies=rec)
def main():
    cl,other=sys.argv[1:3]
    runs={}
    for name,within,proxy in [('external',False,True),('no_proxy',False,False),('internal',True,False)]:
        runs[name]=evaluate(name,prepare(cl,other,within,proxy))
    assert runs['external']['test_index']==runs['no_proxy']['test_index']
    body=json.dumps(runs,indent=2,sort_keys=True)+'\n'
    out=HERE/'shifts.json'
    if '--init' in sys.argv and not out.exists():
        out.write_text(body)
    else:
        assert out.read_text()==body
if __name__=='__main__':
    main()
