"""Score fixed anonymous outputs only after seal publication."""
from mass_edit import Extension,digest,np,need,sha,save,json,report,read
from mass_predict import STORE
from mass_partition import LABELS
from pathlib import Path
from math import comb

def compare(a,b):
    gains=int((a&~b).sum());losses=int((b&~a).sum())
    n=gains+losses
    numerator=sum(comb(n,i)for i in range(gains,n+1))
    denominator=1<<n
    cap=bool(losses*100<=int(b.sum()))
    sig=numerator*60<=denominator
    return dict(gain=gains,loss=losses,net=gains-losses,prior=int(b.sum()),after=int(a.sum()),
        p=numerator/denominator,p_numerator=str(numerator),p_denominator_log2=n,
        qualified=bool(cap and sig and gains>losses),within_loss_limit=cap)
def score(d,data,stage,pin):
    def verified(file,h):
        b=(stage/file).read_bytes()
        need(sha(b)==h,'file '+file)
        return json.loads(b)
    seal=verified('mass_seal.json',pin)
    need(seal['store']==STORE and seal['source']==sha(Path(__file__).with_name('mass_predict.py').read_bytes()),'code')
    raw=verified('mass_predictions.json',seal['content'])
    novel=np.array(verified('mass_novel.json',seal['novel']),bool)
    k=np.array(read(data,'test','keep'),bool)
    need(k.shape==novel.shape==(2974,)and set(raw)==set(seal['streams']),'structure')
    pred={}
    for name,vals in raw.items():
        z=np.array(vals)
        need(z.shape==(len(k),2)and z.dtype.kind=='i'and 0<=z.min()and z.max()<len(LABELS)
             and digest(z.astype('u1'))==seal['streams'][name],'stream')
        pred[name]=z
    Y=np.array(read(data,'test','y'))
    rec={}
    for key,idx in [('full',np.ones_like(k)),('strict',k),('novel',k&novel)]:
        T=Y[idx];a=pred['selected'][idx]==T;b=pred['parent'][idx]==T
        pairs=[compare(a[:,j],b[:,j])for j in (0,1)]+[compare(a.all(1),b.all(1))]
        models={}
        for name,p in pred.items():
            z=p[idx]
            counts=report(z,T,pred['parent'][idx])
            for j,lang in enumerate(('en','zh')):
                correct=z[:,j]==T[:,j]
                support=np.bincount(T[:,j],minlength=60)
                hits=np.bincount(T[correct,j],minlength=60)
                forecast=np.bincount(z[:,j],minlength=60)
                active=support>0
                counts[lang]=dict(macro_f1_present=float((2*hits[active]/(support+forecast)[active]).mean()),
                  labels=int(active.sum()),hits=hits.tolist(),counts=support.tolist(),predicted=forecast.tolist())
            models[name]=counts
        rec[key]=dict(n=int(idx.sum()),consistent=int((T[:,0]==T[:,1]).sum()),models=models,pairs=pairs)
    passed=all(item['qualified']for item in rec['novel']['pairs'])
    print('strict novel',rec['novel']['n'],rec['novel']['pairs'],flush=True)
    save(d,'mass_grade.json',dict(seal=pin,panels=rec,passed=passed))
