"""Historical query selection with a charged binary-label interface and a fresh fourth batch."""
from pool import make
from shift import *
from rank_bound import choose,upper
from scipy.special import expit
from scipy.sparse import csr_matrix
import io

OUT=Path(__file__).resolve().parent
SIZES={10:15,20:135}
K=choose(1500,SIZES)

def score(training,learn,cal,text):
    tx,lab=zip(*sorted(training,key=lambda v:uid(v[0])))
    lx,ll=zip(*sorted(learn,key=lambda v:uid(v[0])))
    (x,_),(z,pred),_,_=features(tx,lab,lx,list(cal)+list(text))
    model=make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',random_state=19,max_iter=500))
    model.fit(x,(np.asarray(ll)!='oos').astype(int))
    vals=model.decision_function(z)
    tau=np.sort(vals[:len(cal)])[K-1]
    return vals[len(cal):],tau,pred[len(cal):]

def cover(ids,words,p):
    # Symmetric cosine before row-wise truncation. Each column is one possible purchase.
    tr=[words[j]for j in ids]
    word=TfidfVectorizer(sublinear_tf=True,ngram_range=(1,2)).fit_transform(tr)
    char=TfidfVectorizer(sublinear_tf=True,analyzer='char_wb',ngram_range=(3,5)).fit_transform(tr)
    bank=normalize(hstack([word,char]).tocsr())
    sim=(bank@bank.T).toarray()
    nearest=np.argsort(-sim,axis=1,kind='stable')[:,:64]
    j=nearest.reshape(-1);i=np.repeat(np.arange(len(ids)),64)
    value=sim[i,j]*p[ids[i]]*p[ids[j]]
    best=np.zeros(len(ids))
    chosen=np.zeros(len(ids),dtype=bool)
    selected=[];sums=[]
    for step in range(COST):
        gain=np.bincount(j,weights=np.maximum(value-best[i],0),minlength=len(ids))
        gain[chosen]=-1.
        k=int(gain.argmax())
        vis=j==k
        before=best.sum()
        best[i[vis]]=np.maximum(best[i[vis]],value[vis])
        assert abs(best.sum()-before-gain[k])<1e-8
        chosen[k]=True
        selected.append(int(ids[k]))
        sums.append(float(best.sum()))
    assert np.all(np.diff(np.diff([0.]+sums))<1e-8)
    peak=np.maximum.reduceat(value,np.arange(0,len(value),64)).sum()
    return selected,dict(value=round(sums[-1],6),all_candidates_upper=round(float(peak),6))

def select(hist,raw):
    trial=np.argsort(raw,kind='stable')[:2*COST]
    acts={'cold':[],'uniform':sorted(range(len(hist)),key=lambda i:uid('fourth-uniform/'+hist[i]))[:COST],
          'risk':list(map(int,trial[:COST]))}
    acts['cover'],diag=cover(trial,hist,expit(-raw))
    assert all(len(v)==len(set(v))==COST for k,v in acts.items()if k!='cold')
    return acts,diag
class Purchase:
    def __init__(self,labels):
        self.labels=labels
        self.seen=set()
    def buy(self,i):
        assert i not in self.seen and len(self.seen)<COST and 0<=i<len(self.labels)
        self.seen.add(i)
        return self.labels[i]
def learn_updates(hist,indices,store):
    schedule=sorted(indices,key=lambda i:uid('fourth-purchase/'+hist[i]))
    fresh=[];dev=[]
    for j,k in enumerate(schedule):
        if store.buy(k):
            (fresh if j<450 else dev).append((hist[k],'oos'))
    assert len(store.seen)==len(indices)
    return fresh,dev

def evaluate(cl,repo):
    train,learn,cal,hist,test=make(cl,repo)
    htext=[s for s,t,g in hist]
    requests=[s for s,t,g in test]
    logits,tau,pred=score(train,learn,cal,htext+requests)
    plans,diag=select(htext,logits[:len(hist)])
    fixed={};rates={}
    for k,query in plans.items():
        if k=='cold':
            values=logits[len(hist):];cutoff=tau;top=pred[len(hist):]
            n0=n1=0
        else:
            interface=Purchase([t=='oos'for s,t,g in hist])
            aux,dev=learn_updates(htext,query,interface)
            n0=len(aux);n1=len(dev)
            values,cutoff,top=score(train+aux,learn+dev,cal,requests)
        fixed[k]=(values<cutoff,top)
        rates[k]=dict(charged_history=len(query),new_queries=0,negative_train=n0,negative_fit=n1,
                      purchased_known=len(query)-n0-n1,positions_hash=uid(','.join(map(str,query))))
    # No current labels enter the four decisions above. Only now compare to gold.
    y=np.asarray([t for s,t,g in test])
    g=np.asarray([g for s,t,g in test])
    counts=Counter(y)
    assert Counter(n for t,n in counts.items()if t!='oos')==SIZES and counts['oos']==1000
    classes=io.StringIO()
    rows=csv.writer(classes,lineterminator='\n')
    rows.writerow(['class','n']+list(fixed))
    for t in sorted(counts):
        rows.writerow([t,counts[t]]+[int((a&(y==t)).sum())for a,b in fixed.values()])
    for k,(mask,top) in fixed.items():
        ds=Counter(y[mask])
        exceeded={str(t):n for t,n in ds.items()if t!='oos' and 10*n>counts[t]}
        miss=1000-ds['oos']
        rates[k].update(missed=miss,old_false=int(mask.sum())-ds['oos'],lost=int((mask&(y==top)).sum()),
                        violations=exceeded,worst=max(ds[t]/counts[t]for t in counts if t!='oos'),
                        pass_empirical=miss<=248 and not exceeded,
                        missed_source=dict(Counter(map(str,g[(y=='oos')&~mask]))))
    # Compact history selections contain ordinal indices, no texts or item identifiers.
    selections=io.StringIO()
    wr=csv.writer(selections,lineterminator='\n')
    wr.writerow(['uniform','risk','cover'])
    wr.writerows(zip(plans['uniform'],plans['risk'],plans['cover']))
    report=dict(calibrated_rank=K,homogeneous_upper=float(upper(len(cal),K,SIZES)),
                next_upper=float(upper(len(cal),K+1,SIZES)),cover=diag,results=rates,
                test=uid(''.join(uid(s)for s in requests)),history=uid(''.join(uid(s)for s in htext)))
    return {'active.json':json.dumps(report,sort_keys=True,indent=2)+'\n',
            'active.csv':classes.getvalue(),'positions.csv':selections.getvalue()}
if __name__=='__main__':
    records=evaluate(*sys.argv[1:3])
    for k,v in records.items():
        path=OUT/k
        if '--init' in sys.argv and not path.exists():
            path.write_text(v)
        else:
            assert path.read_text()==v
    print(records['active.json'])
