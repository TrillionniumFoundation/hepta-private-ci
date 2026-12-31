"""Post-study capacity, finite repair and cross-fitted damage at the same decision interface."""
from slot_canonical import *
from itertools import product
SEAL='675a8c566e23841d80b7d8634eda8796109298354db2cca86d538d437fdfb667'
ACTIVE=[201,206,207,213]
LIMIT=[14,10,28,15]
DIMS={'mask':1,'presence':3,'fields':16,'context':16*4}
def groupids(A,spans,old,style):
    X=A[:,ACTIVE]
    mask=X@np.array([8,1,2,4],dtype='i4')
    need(int(mask.max())<=8,'two simultaneous destinations')
    if style=='mask':modifier=np.zeros(len(mask),'i4')
    elif style=='presence':
        modifier=np.array([int(bool(v))+int(any(s[2]==T for s in v)) for v in spans])
    else:
        flags=np.array([sum(1<<j for j,t in enumerate(TAGS) if any(s[2]==t for s in v))for v in spans])
        if style=='fields':modifier=flags
        else:
            need(style=='context','style')
            # query, other time-related, other alarm/calendar or unrelated parent
            route=np.select([old==7,np.isin(old,[12,13]),np.isin(old,[0,1,2,8,9])],[1,2,3],0)
            modifier=flags+16*route
    return np.where(mask,mask+8*modifier,0)
def facts(source_dir,pred,storage):
    seal=pinned(pred/'slot_seal.json',SEAL)
    need(sha((source_dir/'slot_source.json').read_bytes())==seal['source'],'panel')
    keep=np.array(get(source_dir,'keep'))
    x=get(source_dir,'x')
    y=get(source_dir,'y')
    spans=pinned(pred/'terms.json',seal['terms'])['hcsn']
    prev=pinned(pred/'routes.json',seal['routes'])
    lex=Extension()
    utt=[t for pair in x for t in pair]
    A=lex.batch(utt).astype('i4')
    w=storage/'intent_1B.npz'
    need(sha(w.read_bytes())==DIGEST,'prior')
    with np.load(w,allow_pickle=False)as z:C=z['after']
    need(not C[199:].any(),'empty')
    P=A@C.astype('i4')
    for i,(s,v)in enumerate(zip(utt,spans)):
        A[i,[199+j for j in extra(s,lex,set(np.flatnonzero(A[i])),v)]]=1
    Y=np.array([s[0] for row in y for s in row])
    old=P.argmax(1)
    need(np.array_equal(old,prev['base'])and np.array_equal(Y[::2],Y[1::2]),'parent')
    # Exact increase needed to overtake the current winner with index tie policy.
    X=A[:,ACTIVE]
    need(not (X[:,0]&X[:,1:].any(1)).any(),'exclusive')
    t=np.where(X[:,0],BELL,BOOK)
    req=P.max(1)-P[np.arange(len(t)),t]+(old<t)
    need((req>=0).all() and np.array_equal(req==0,old==t),'tie')
    original=X@np.array([7,4,4,4])*16
    need(np.array_equal(np.where(original>=req,t,old),prev['both']),'edit')
    gold=[[e for e in s[1]if e[2]in TAGS]for row in y for s in row]
    timed=np.isin(Y,[BELL,BOOK])&np.array([bool(v)for v in gold])
    exact=timed&np.array([s[2]and r==g for s,r,g in zip([s for row in y for s in row],spans,gold)])
    return dict(A=A,keep=keep,X=X,Y=Y,t=t,req=req,spans=spans,old=old,exact=exact,
        P=P,C=C,timed=timed,original=original,features={s:groupids(A,spans,old,s) for s in DIMS})
def evaluate(q,mask,delta):
    y=q['Y'];p=q['old'];t=q['t']
    m=np.repeat(mask,2)
    new=np.where(delta>=q['req'],t,p)
    change=new!=p
    def both(v):return v.reshape((-1,2)).all(1)
    def stats(flag):return [int((v&m).sum())for v in (flag&(np.arange(len(m))%2==0),flag&(np.arange(len(m))%2==1))]
    fixed=(new==y)&change
    wrong=(new!=y)&change
    full=both((new==y)&q['exact']);base=both((p==y)&q['exact'])
    return dict(n=int(mask.sum()),timed=int((mask&both(q['timed'])).sum()),
        prior=int((mask&base).sum()),after=int((mask&full).sum()),
        win=int((mask&full&~base).sum()),loss=int((mask&base&~full).sum()),
        fixed=stats(fixed),misdirected=stats(wrong),old_lost=stats((p==y)&change),
        newly_wrong=stats(wrong&~(np.isin(p,(BELL,BOOK))&(p!=y))))
def additive(q,mask):
    m=np.repeat(mask,2);y=q['Y'];p=q['old'];t=q['t']
    X=q['X'];req=q['req']
    vals=[];boxes=[]
    for target_code,idx in [(BELL,[0]),(BOOK,[1,2,3])]:
        grid=np.array(list(product(*[range(LIMIT[j]+1)for j in idx])),'i4')
        ids=np.flatnonzero(m&(p!=t)&(t==target_code)&X.any(1))
        A=X[ids][:,idx]
        good=t[ids]==y[ids]
        flips=(16*(grid@A.T))>=req[ids]
        safe=~np.any(flips[:,~good],axis=1)
        gains=flips[:,good].sum(1)
        # A pair can only be corrected in the block matching the single shared true class.
        relevant=mask&(y[::2]==target_code)&q['exact'][::2]&q['exact'][1::2]
        pairs=np.flatnonzero(relevant&((p[::2]!=target_code)|(p[1::2]!=target_code)))
        full=np.ones((len(grid),len(pairs)),bool)
        for side in (0,1):
            jj=2*pairs+side
            full&=((p[jj]==target_code)|((t[jj]==target_code)&(16*(grid@X[jj][:,idx].T)>=req[jj])))
        score=full.sum(1)
        a=max(np.flatnonzero(safe),key=lambda i:(int(score[i]),int(gains[i]),-int(grid[i].sum()),-int(i)))
        boxes.append(dict(grid=len(grid),safe=int(safe.sum()),max_paired=int(score[a]),best_gain=int(gains[a]),
            independent_gain=int(gains[safe].max()),values=grid[a].tolist()))
        vals+=grid[a].tolist()
    delta=16*(X@np.array(vals))
    e=evaluate(q,mask,delta)
    need(sum(e['misdirected'])==0 and e['win']==sum(z['max_paired'] for z in boxes),'capacity')
    return delta,dict(values=vals,blocks=boxes)
def separate(q,mask,style):
    group=q['features'][style]
    y=q['Y'];p=q['old'];t=q['t'];req=q['req']
    used=np.repeat(mask,2)&(group>0)&(p!=t)
    num=1+8*DIMS[style]
    caps=np.array([0]+[16*sum(w for w,b in zip(LIMIT,(8,1,2,4))if b&j) for j in range(1,9)]*DIMS[style])
    safe=caps.copy()
    negatives=used&(y!=t)
    np.minimum.at(safe,group[negatives],req[negatives]-1)
    pos=used&(y==t)&(req<=safe[group])
    scores=np.zeros(num,'i4')
    np.maximum.at(scores,group[pos],req[pos])
    need(np.array_equal(np.where(safe[group]>=req,t,p)[used],np.where(scores[group]>=req,t,p)[used]),'max')
    need(not (scores[group[negatives]]>=req[negatives]).any(),'preserve')
    return scores[group],dict(weights=scores[1:].tolist(),slots=num-1,nonzero=int((scores!=0).sum()),
        upper_repair=int(pos.sum()),limited=int((safe<caps).sum()),seen=int(np.unique(group[used]).size))
def run(d,source_dir,pred,storage):
    q=facts(source_dir,pred,storage)
    keep=q['keep'];n=len(keep)
    fold=np.random.default_rng(963042).permutation(n)%5
    record={}
    for method in ('additive',*DIMS.keys()):
        solve=lambda m:additive(q,m)if method=='additive'else separate(q,m,method)
        delta,field=solve(keep)
        stats=evaluate(q,keep,delta)
        need(sum(stats['misdirected'])==0,'in-sample')
        pooled=np.zeros(2*n,'i4')
        folds=[]
        for j in range(5):
            train=keep&(fold!=j);test=keep&(fold==j)
            hidden,_=solve(train)
            pooled[np.repeat(test,2)]=hidden[np.repeat(test,2)]
            folds.append(evaluate(q,test,hidden))
        cross=evaluate(q,keep,pooled)
        record[method]=dict(replay=stats,field=field,folds=folds,pooled=cross)
        print(method,stats['win'],cross['win'],cross['old_lost'],cross['misdirected'],flush=True)
    save(d,'slot_capacity.json',dict(seal=SEAL,seed=963042,results=record,original=evaluate(q,keep,q['original'])))
