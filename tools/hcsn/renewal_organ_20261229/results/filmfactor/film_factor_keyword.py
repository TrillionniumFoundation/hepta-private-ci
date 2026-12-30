"""Exploratory lexical transfer from independently recorded graph names.
Only train-side receipt generation. All weight material stays in RAM."""
import os,sys,json
from pathlib import Path
from collections import defaultdict,Counter
for s in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[s]='1'
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_factor_lexicon import tokens
from film_factor_graph import check,parse,pin

BINS=12
Q=1<<14


def signals(ear,rows):
    from core_small import step
    xs=[ear.sample(u) for u in rows]
    n=len(xs)
    X=np.zeros((n,max(map(len,xs)),20),dtype=np.float32)
    for j,x in enumerate(xs):X[j,:len(x)]=x
    b=r=np.full((n,40),.5,dtype=np.float32)
    Y=np.empty_like(X)
    for t in range(X.shape[1]):
        u=X[:,t];d=np.float32(.825)+np.concatenate((u,-u),axis=-1)
        b,r=step(b,r,d)
        Y[:,t]=r[:,20:]-r[:,:20]
    def clean(Z):
        Z=ear.unit(Z)
        return [np.rint(Z[i,:len(x)]*Q).astype('i8') for i,x in enumerate(xs)]
    return dict(renewal=clean(Y),raw=clean(X))


def centers(n):
    return ((2*np.arange(BINS)+1)*n)//(2*BINS)


def templates(bank):
    groups=defaultdict(list)
    for i,x in enumerate(bank):groups[len(x)].append(i)
    return [(time,np.asarray(ids),np.stack([bank[i][centers(time)].ravel() for i in ids]).T)
            for time,ids in sorted(groups.items())]


def scores(signal,weights,size):
    # Hypotheses are generated solely from source length, no time annotations.
    bank=np.full(size,-(1<<60),dtype='i8')
    n=len(signal)
    sampled={}
    for time,indices,mat in weights:
        for width in {max(1,min(n,(time*i+3)//6)) for i in (4,5,6,7,8)}:
            if width not in sampled:
                starts=np.unique(np.r_[np.arange(0,n-width+1,2),n-width])
                sampled[width]=signal[starts[:,None]+centers(width)].reshape(len(starts),-1)
            values=(sampled[width]@mat).max(axis=0)
            bank[indices]=np.maximum(bank[indices],values)
    return bank


def prepare(book,sound,voice,src):
    exact,rows=parse(book,sound,src)
    for p in (sound/'train.npz',voice/'kb_entity_dict.txt',voice/'kb_entity.npz',
              src/'film_ear.py',src/'core_small.py',src/'film_predict.py'):pin(p)
    sys.path.insert(0,str(src.resolve()))
    import film_ear as ear
    owned=defaultdict(set)
    for t,p in exact.items():
        for term in tokens(t):
            if term!='[]':owned[term].add(p)
    index=[]
    for row in (voice/'kb_entity_dict.txt').read_text().splitlines():
        i,s=row.split('\t')
        seq=tokens(s)
        if len(seq)==1 and len(owned.get(seq[0],()))==1:
            index.append((int(i),seq[0],next(iter(owned[seq[0]]))))
    with np.load(voice/'kb_entity.npz',allow_pickle=False) as z:
        prefix={s[:7] for s in z.files}
        check(len(prefix)==1,'prefix')
        mark=next(iter(prefix))
        clips=[z[mark+str(i)] for i,_,_ in index]
    refs=signals(ear,clips)
    queries=signals(ear,ear.audio(sound,'train.npz'))
    return ear,rows,index,refs,queries


def compile_tables(index,anchors,queries):
    bank=templates(anchors)
    terms=sorted({w for i,w,p in index})
    labels={w:p for i,w,p in index}
    byterm=[[j for j,(_,k,_) in enumerate(index) if w==k] for w in terms]
    values=np.stack([scores(x,bank,len(index)) for x in queries])
    W=np.stack([values[:,cols].max(axis=1) for cols in byterm],axis=1)
    return terms,[labels[w] for w in terms],W,bank,byterm


def calibrate(rows,terms,W,fit):
    # Strict inequality against the maximum known negative per term.
    return np.asarray([max(int(W[j,i]) for j in fit if w not in tokens(rows[j][1]))
                       for i,w in enumerate(terms)],dtype='i8')


def decide(paths,logits,beta,allowed=None):
    outputs={p for p,v,b in zip(paths,logits,beta,strict=True)
             if v>b and (allowed is None or p in allowed)}
    return next(iter(outputs)) if len(outputs)==1 else None


def build(book,sound,voice,src):
    ear,rows,index,refs,queries=prepare(*map(Path,(book,sound,voice,src)))
    terms,paths,W,bank,byterm=compile_tables(index,refs['renewal'],queries['renewal'])
    beta=calibrate(rows,terms,W,range(len(rows)))
    def predict(utterance,allowed=None):
        x=signals(ear,[utterance])['renewal'][0]
        vals=scores(x,bank,len(index))
        return decide(paths,[int(vals[cols].max()) for cols in byterm],beta,allowed)
    return predict

def evaluate(book,sound,voice,src):
    ear,rows,index,refs,queries=prepare(book,sound,voice,src)
    seen={p for topic,t,p in rows}
    report={}
    for arm,z in refs.items():
        terms,paths,W,bank,byterm=compile_tables(index,z,queries[arm])
        counts=Counter()
        for i,w in enumerate(terms):
            actual=np.asarray([w in tokens(t) for _,t,p in rows])
            if not actual.any():continue
            counts['terms_with_template_occurrences']+=1
            pos=W[actual,i,None];neg=W[~actual,i]
            counts['positive_term_occurrences']+=len(pos)
            counts['positive_beats_every_negative']+=int(np.count_nonzero(pos>neg.max()))
            counts['aucs_twice_credit']+=int(2*np.count_nonzero(pos>neg)+np.count_nonzero(pos==neg))
            counts['aucs_twice_max']+=2*len(pos)*len(neg)
        prod=calibrate(rows,terms,W,range(len(rows)))
        for i,(_,t,p) in enumerate(rows):
            v=decide(paths,W[i],prod)
            check(v is None or v==p,'zero-error finite template fit')
            counts['calibration_emits']+=int(v is not None)
            counts['known_exclusive_word_present']+=int(any(w in tokens(t) for w in terms))
        group={u:j%5 for j,u in enumerate(sorted({u for u,t,p in rows}))}
        for g in range(5):
            fit=[i for i,(u,_,_) in enumerate(rows) if group[u]!=g]
            beta=calibrate(rows,terms,W,fit)
            for i,(u,t,p) in enumerate(rows):
                if group[u]!=g:continue
                v=decide(paths,W[i],beta)
                counts['queries']+=1
                counts['held_emits']+=int(v is not None)
                counts['held_correct']+=int(v==p)
                counts['held_wrong']+=int(v is not None and v!=p)
                counts['held_novel_false_alarms']+=int(v is not None and v not in seen)
        check(counts['queries']==288,'folds')
        report[arm]=counts
    return dict(scope='internal entity folds, no positive examples for the missing programs',
           directed_term_count=len(terms),independent_clips=len(index),
           directed_word_classes=len(set(paths)),missing_paths_with_anchors=sorted(set(paths)-seen),
           quantization=Q,statistics=report)


if __name__=='__main__':
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
