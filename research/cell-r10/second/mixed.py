"""An independent task definition with heterogeneous known classes and fixed conformity guard."""
from active import *
from shift import *
from feed import *
from collections import Counter,defaultdict
from pathlib import Path
import io

DIR=Path(__file__).resolve().parent
# These actions are not part of the supported service taxonomy for this experiment.
UNSUPPORTED=set('pto_request_status next_holiday insurance_change insurance payday taxes income rollover_401k pto_balance pto_request w2 direct_deposit pto_used oil_change_when oil_change_how tire_pressure schedule_maintenance gas mpg last_maintenance gas_type tire_change jump_start'.split())
def fresh(s):
    return uid('r10-reverse/'+s)
def assemble(cl,other):
    corpus=defaultdict(set)
    clinc=load(cl,'data_full',FULL)
    prohibited={norm(s)for v in clinc.values()for s,k in v}
    for sub in ('BANKING77-OOS','BANKING77-OOS/id-oos','SNIPS','HWU64','ATIS'):
        for f in ('train','valid','test'):
            def grab(item):
                addr=f'{ALT}:Datasets/{sub}/{f}/{item}'
                return subprocess.check_output(['git','-C',other,'show',addr],text=True).splitlines()
            for x,y in zip(grab('seq.in'),grab('label_original'if sub.endswith('id-oos')else 'label'),strict=True):
                if norm(x) and norm(x) not in prohibited:
                    corpus[norm(x)].add(sub+'/'+y)
    pool=defaultdict(list)
    for s,bag in corpus.items():
        if len(bag)==1:
            pool[next(iter(bag))].append(s)
    labels=sorted(pool,key=lambda k:(-len(pool[k]),k))[:150]
    current=[];reserve=[];train=[];fit=[];cal=[]
    for c in labels:
        a=sorted(pool[c],key=fresh)
        assert len(a)>=75
        current.extend((s,c)for s in a[:30])
        fit.extend((s,c)for s in a[30:35])
        cal.extend((s,c)for s in a[35:45])
        train.extend((s,c)for s in a[45:145])
        reserve.extend((s,c)for s in a[145:])
    history=sorted(reserve,key=lambda item:fresh('reserve/'+item[0]))[:4500]
    rows=read(cl,'train',True)+read(cl,'val',True)
    extra=sorted([s for s,c in rows if c in UNSUPPORTED],key=fresh)
    assert len(extra)>=2000 and len(history)==4500
    history.extend((s,'oos')for s in extra[:1000])
    current.extend((s,'oos')for s in extra[1000:2000])
    train.extend((s,c)for s,c in read(cl,'train',True)if c=='oos')
    fit.extend((s,c)for s,c in read(cl,'val',True)if c=='oos')
    allrows=train+fit+cal+history+current
    assert len({s for s,c in allrows})==len(allrows)
    return tuple(sorted(v,key=lambda x:uid(x[0]))for v in (train,fit,cal,history,current))

def model(training,fit,cal,text):
    docs,y=map(np.asarray,zip(*sorted(training,key=lambda v:uid(v[0]))))
    val,k=map(np.asarray,zip(*sorted(fit,key=lambda v:uid(v[0]))))
    zh,gold=map(np.asarray,zip(*cal))
    w=TfidfVectorizer(sublinear_tf=True,ngram_range=(1,2)).fit(docs)
    c=TfidfVectorizer(sublinear_tf=True,analyzer='char_wb',ngram_range=(3,5)).fit(docs)
    def encode(s):
        return normalize(hstack([w.transform(s),c.transform(s)]).tocsr())
    x=encode(docs)
    old=y!='oos'
    from sklearn.svm import LinearSVC
    def sv(a,b):
        return LinearSVC(C=2,dual=True,tol=1e-5,max_iter=3000,random_state=19).fit(a,b)
    clf=sv(x[old],y[old]);neg=sv(x,old.astype(int))
    def signals(sentences):
        z=encode(sentences)
        mat=clf.decision_function(z)
        m=np.sort(mat,axis=1)[:,-3:]
        b=np.stack([m[:,2],m[:,2]-m[:,1],m[:,1]-m[:,0],neg.decision_function(z),np.log1p(z.getnnz(axis=1)),np.log1p(list(map(len,sentences)))],axis=1)
        return b,mat
    reg=make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',random_state=19,max_iter=500)).fit(signals(val)[0],(k!='oos').astype(int))
    def apply(items):
        base,mat=signals(items)
        return reg.decision_function(base),mat
    scores,m=apply(text)
    return scores,m,clf.classes_,lambda:apply(zh),gold

def gates(out):
    scores,m,classes,compute,gold=out
    v,z=compute()
    k=choose(len(gold),{30:150})
    assert k>0
    tau=np.sort(v)[k-1]
    fast=scores<tau
    # The score for a possible true class is defined before reading calibration labels.
    a=v[:,None]+z-z.max(1)[:,None]
    b=scores[:,None]+m-m.max(1)[:,None]
    assert all((gold==t).sum()==10 for t in classes)
    low=np.array([a[gold==t,j].min()for j,t in enumerate(classes)])
    guard=fast&np.all(b<low,axis=1)
    return fast,guard,classes[m.argmax(1)]

def run(cl,repo):
    train,fit,cal,past,today=assemble(cl,repo)
    htext=[s for s,c in past];te=[s for s,c in today]
    x=model(train,fit,cal,htext+te)
    risk=x[0][:len(past)]
    trial=np.argsort(risk,kind='stable')[:2*COST]
    chosen,diag=cover(trial,htext,expit(-risk))
    acts={'cold':[],'risk':list(map(int,trial[:COST])),'cover':chosen}
    results={};final={}
    for mode,q in acts.items():
        charge=Purchase([c=='oos'for s,c in past])
        fresh_tr,fresh_dev=learn_updates(htext,q,charge)
        if mode=='cold':
            plain,strict,top=(r[len(past):]for r in gates(x))
        else:
            plain,strict,top=gates(model(train+fresh_tr,fit+fresh_dev,cal,te))
        for tag,dec in [('global',plain),('mondrian',strict)]:
            name=mode+'_'+tag
            final[name]=(dec,top)
            results[name]=dict(paid_history=len(q),purchased_negative=len(fresh_tr)+len(fresh_dev),current_queries=0)
    y=np.asarray([c for s,c in today])
    counts=Counter(y)
    assert counts['oos']==1000 and Counter(n for k,n in counts.items()if k!='oos')=={30:150}
    for mode,(mask,pred)in final.items():
        errors=Counter(y[mask])
        miss=1000-errors['oos']
        fail={str(t):m for t,m in errors.items()if t!='oos'and m>3}
        results[mode].update(violations=fail,known_false=int(mask.sum())-errors['oos'],
            worst=max(errors[t]for t in counts if t!='oos'),missed=miss,lost=int((mask&(pred==y)).sum()),
            empirical_pass=miss<=248 and not fail)
    a=io.StringIO();t=csv.writer(a,lineterminator='\n')
    t.writerow(['class','count']+list(final))
    for key in sorted(counts):
        t.writerow([key,counts[key]]+[int((mask&(y==key)).sum())for mask,pred in final.values()])
    b=io.StringIO();w=csv.writer(b,lineterminator='\n')
    w.writerow(['risk','cover']);w.writerows(zip(acts['risk'],acts['cover']))
    summary=dict(primary='cover_mondrian',training=len(train),fit=len(fit),calibration=len(cal),test=len(te),history=len(htext),
                 test_digest=uid(''.join(uid(t)for t in te)),rank=choose(len(cal),{30:150}),coverage=diag,policies=results)
    return {'mixed.json':json.dumps(summary,indent=2,sort_keys=True)+'\n','mixed.csv':a.getvalue(),'mixed_positions.csv':b.getvalue()}
if __name__=='__main__':
    data=run(*sys.argv[1:3])
    for name,txt in data.items():
        path=DIR/name
        if '--init' in sys.argv and not path.exists():
            path.write_text(txt)
        else:
            assert path.read_text()==txt
    print(data['mixed.json'])
