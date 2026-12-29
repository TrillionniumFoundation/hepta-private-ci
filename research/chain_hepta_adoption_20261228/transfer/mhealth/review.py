"""Independent support and decision checks for saved MHEALTH logits (NumPy only)."""
from pathlib import Path
import json, sys, hashlib
from collections import Counter
import numpy as np

ARMS = ['hcsn_full','gru','transformer','lif']
STATES = ['initial','selected']
GRID = [0.05,0.1,0.25,0.5,1.,2.,4.]
RIDGE = [0.00001,0.001,0.1,10.]
P = Path(sys.argv[1])
S = P/'study'


def need(x, name):
    if not x:
        raise ValueError(name)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a, b, label):
    need(bool(np.allclose(a, b, rtol=2e-12, atol=1e-13)), label)


def scores(z, y, temp=1.):
    need(z.shape==(len(y),12) and np.isfinite(z).all(), 'shape')
    q=z/temp
    q=q-q.max(1,keepdims=True)
    nll=np.log(np.exp(q).sum(1))-q[np.arange(len(y)),y]
    return int(np.sum(np.argmax(z,axis=1)==y)),float(nll.mean())


def match(z, y, report, temp=1.):
    h,v=scores(z,y,temp)
    need(h==report['hits'],'hits')
    close(v,report['ce'],'mean loss')
    return h,v


def check_plan(full):
    d=read(S/'frozen.json')
    docs=[d]
    if full:
        e=read(S/'evaluation.json')
        need(e['frozen']==sha(S/'frozen.json') and e['source']==d['source'] and e['plan']==d['plan'],'freeze')
        docs.append(e)
    src=d['source']
    for k,f in [('study','transfer.py'),('design','PLAN_ZH.md'),('prepare','PREPARE.json')]:
        need(src[k]==sha(P/f),'source '+f)
    prior=read(P/'PREPARE.json')
    need(prior['source_sha']==sha(P/'prepare.py') and prior['plan_sha']==src['design'],'preparation')
    need(prior['shape']==[2681,125,9] and prior['people']==[275,278,277,276,265,251,268,261,267,263]
         and prior['labels']==[240,240,240,240,240,221,231,229,240,240,240,80],'sample sizes')
    need(prior['archive']=='16ad0ce709f3f00df18f348610d15bce0884b79e2143f57f446493673f02b8e0','source data')
    need(prior['plan_sha']=='08e2dcc7501ea2076d0c48035724f4cf1fc1d293c575e51acfa6d5a1280bdb39','plan identity')
    labels=['raw']+[f'{a}_seed{i}_{s}'for i in range(3)for a in ARMS for s in STATES]
    need([e['key']for e in d['plan']]==labels,'ordered candidates')
    training=Path(sys.argv[2])/'run'
    for k,f in [('selections','SELECTIONS.json'),('review','review.json')]:
        need(src[k]==sha(training/f),'HAR '+k)
    review=read(training/'review.json')
    need(src['hepta']==review['source'],'HAR sources')
    for e in d['plan'][1:]:
        tag=e['source']
        base=training/'fits'/tag
        meta=review['results'][tag]
        need(sha(base/'TRAIN.json')==meta['train_sha256'],'train')
        ck=read(base/'TRAIN.json')['initial_checkpoint'] if e['kind']=='initial'else meta['selected']
        need(ck==e['checkpoint'] and sha(base/ck['path'])==ck['sha256'],tag)
    keys={f'{i}_{a}'for i in range(5)for a in labels}
    for j,doc in enumerate(docs):
        need(doc['test_evaluated']==bool(j) and doc['phase']==('fit','test')[j],'phase')
        need(doc['status']=='complete' and set(doc['rows'])==keys,'all arms')
        need(doc['lambdas']==RIDGE and doc['grid']==GRID,'all hyperparameters')
    return docs,labels

def sample_checks(docs,labels):
    prior=read(P/'PREPARE.json')
    groups=np.repeat(np.arange(1,11),prior['people'])
    truth=np.full(2681,-1,dtype=int)
    for i in range(5):
        fp=S/'fit'/('fold%d.npz'%i)
        need(sha(fp)==docs[0]['folds'][i]['sample_sha'],'fit fold')
        with np.load(fp,allow_pickle=False) as a:
            locations=a['rows']
            truth[locations]=a['y']
    need(np.bincount(truth).tolist()==prior['labels'],'labels')
    for i,r in enumerate(prior['counts'],1):
        need(r['subject']==i and r['windows']==[0]+np.bincount(truth[groups==i],minlength=12).tolist(),'subset')
        need(np.all(np.array(r['rows'])==125*np.array(r['windows'])+np.array(r['unused'])),'partition')
    norm=None
    if (P/'windows.npz').exists():
        need(sha(P/'windows.npz')==prior['prepared_sha'],'windows')
        with np.load(P/'windows.npz',allow_pickle=False)as a:
            need(np.array_equal(a['y'],truth)and np.array_equal(a['g'],groups),'prepared labels')
            for i in range(1,11):
                need((np.diff(a['k'][groups==i])>=125).all(),'within-person disjoint windows')
            norm=a['x']
    held=[]
    for i in range(5):
        is_test=(groups-1)//2==i
        is_dev=(groups-1)//2==(i+1)%5
        is_train=~(is_test|is_dev)
        rows=np.r_[np.where(is_train)[0],np.where(is_dev)[0]]
        out=np.where(is_test)[0]
        need(len(out)==sum(prior['people'][i*2:i*2+2]) and len(out)+len(rows)==2681,'size')
        held.extend(out.tolist())
        tr=docs[0]['folds'][i]
        if norm is not None:
            a=norm[is_train].astype('float64').reshape(-1,9)
            close(a.mean(0),tr['norm'][0],'mean')
            close(a.std(0),tr['norm'][1],'scale')
        for j,doc in enumerate(docs):
            meta=doc['folds'][i]
            need(meta['norm']==tr['norm'] and meta['norm_sha']==tr['norm_sha'],'same training stats')
            need(meta['norm_sha']==hashlib.sha256(json.dumps(meta['norm']).encode()).hexdigest(),'norm checksum')
            for name,mask in [('train',is_train),('val',is_dev),('test',is_test)]:
                need(meta[name+'_people']==np.unique(groups[mask]).tolist(),name+' people')
            path=S/doc['phase']/('fold%d.npz'%i)
            need(meta['sample_sha']==sha(path),'sample index')
            expected=(rows,out)[j]
            with np.load(path,allow_pickle=False)as a:
                for k,y in [('rows',expected),('y',truth[expected]),('g',groups[expected])]:
                    need(np.array_equal(a[k],y),k)
            seen={}
            for key in labels:
                entry=str(i)+'_'+key
                state=doc['rows'][entry]
                need(state['dimensions'][0]==len(expected),'feature count')
                need(state['body']==docs[0]['rows'][entry]['body'],'frozen encoder')
                if i:need(state['body']==doc['rows']['0_'+key]['body'],'same across folds')
                need(state['reused']==(state['body']in seen),'reuse')
                need(seen.setdefault(state['body'],state['feature_pin'])==state['feature_pin'],'feature identity')
                file=S/doc['phase']/(entry+'.npz')
                need(sha(file)==state['result']['archive'],'archive')
                need(read(file.with_suffix('.json'))==state,'row')
    need(sorted(held)==list(range(2681)),'unique coverage')
    return truth,groups,norm is not None


def select(k,doc,yval):
    r=doc['rows'][k]['result']
    with np.load(S/'fit'/(k+'.npz'),allow_pickle=False)as z:
        a=z['logits']
        need(a.shape==(4,len(yval),12),'validation')
        size=doc['rows'][k]['dimensions'][1]
        need(z['coefs'].shape==(4,size+1,12)and z['mean'].shape==z['sigma'].shape==(size,),'ridge dimensions')
        need(np.min(z['sigma'])>=1e-6 and np.isfinite(z['coefs']).all(),'standardization')
    need(0<=r['max_residual']<1.e-8,'residual')
    pairs=[match(z,yval,r['validation'][j])for j,z in enumerate(a)]
    which=min(range(4),key=lambda i:(-pairs[i][0],pairs[i][1],i))
    vals=[scores(a[which],yval,t)[1]for t in GRID]
    close(vals,r['losses'],'temperatures')
    t=min(range(7),key=vals.__getitem__)
    need(which==r['best'] and t==r['temperature_index'],'selected')
    return a[which],t

GROUPS=[(a,b) for a in ARMS for b in STATES]
NAMES=[a+'_'+b for a,b in GROUPS]


def prob(z,t):
    u=z/GRID[t]
    p=np.exp(u-u.max(1,keepdims=True))
    p/=p.sum(1,keepdims=True)
    need(np.all(np.isfinite(p))and np.all(p>=0),'probability')
    return p


def collect(members):
    return np.stack([np.mean([members[f'{a}_seed{s}_{state}']for s in range(3)],0)
                     for a,state in GROUPS])


def assess(y,p):
    true=p[np.arange(len(y)),y]
    need(np.all(true>0),'finite loss')
    return int(np.sum(p.argmax(1)==y)),float(-np.log(true).mean())


def members(mask):
    return [j for j in range(8) if mask&(1<<j)]


def choice(d,labels,truth,groups):
    trials=[]
    for i in range(5):
        y=truth[(groups-1)//2==(i+1)%5]
        v={a:prob(*select(f'{i}_{a}',d,y))for a in labels}
        pool=collect(v)
        scores=[]
        for mask in range(1,256):
            selected=members(mask)
            q=pool[selected].mean(0)
            h,ce=assess(y,q)
            scores.append(dict(hits=h,ce=ce,mask=mask,count=len(selected)))
        win=min(scores,key=lambda r:(-r['hits'],r['ce'],r['count'],r['mask']))
        trials.append(dict(fold=i,n=len(y),winner=win,scores=scores))
    return dict(frozen=sha(S/'frozen.json'),plan=sha(P/'PLAN_ZH.md'),script=sha(Path(__file__)),
                groups=NAMES,trials=trials)


def main(phase):
    need(phase in ('select','review','test'),'command')
    path=S/'choices.json'
    full=phase=='test'
    if phase=='select':
        need(not (S/'test').exists() and not (S/'evaluation.json').exists(),'order')
    docs,labels=check_plan(full)
    y,g,has_input=sample_checks(docs,labels)
    proposals=choice(docs[0],labels,y,g)
    if phase=='select':
        with path.open('x')as f:
            json.dump(proposals,f,indent=1,sort_keys=True,allow_nan=False)
    need(proposals==read(path),'choice replay')
    winners=[r['winner']for r in proposals['trials']]
    result=dict(winners=winners,choices=sha(path),frozen=sha(S/'frozen.json'),normalization_replayed=has_input,
                calculated_heads=500,temperatures=875,subsets=1275,
                extractions=sum(not q['reused']for q in docs[0]['rows'].values()))
    if full:
        result['evaluation']=sha(S/'evaluation.json')
        result['scores']=evaluation(docs,labels,y,g,[r['mask']for r in winners])
    print(json.dumps(result,indent=1,sort_keys=True,allow_nan=False))

def performance(y,g,p):
    hit=(p.argmax(1)==y)
    h,nll=assess(y,p)
    ph=np.bincount(g[hit],minlength=11)[1:]
    ch=np.bincount(y[hit],minlength=12)
    people=ph/np.bincount(g)[1:]
    classes=ch/np.bincount(y)
    return dict(hits=h,ce=nll,micro=h/len(y),person_avg=float(people.mean()),
                persons=people.tolist(),classes=classes.tolist(),person_hits=ph.tolist(),
                class_hits=ch.tolist(),minimum_person=float(people.min()),minimum_class=float(classes.min()))


def compare(before,after):
    def diff(k):
        return np.mean([t[k]for t in after],axis=0)-np.mean([t[k]for t in before],axis=0)
    d=diff('persons')
    c=diff('classes')
    seed=np.array([v['person_avg']-u['person_avg'] for u,v in zip(before,after)])
    loo=(d.sum()-d)/9.
    return dict(person_delta=d.tolist(),macro=float(d.mean()),micro=float(diff('micro')),
                ce=float(diff('ce')),seed_macro=seed.tolist(),loo=loo.tolist(),
                class_delta=c.tolist(),regressed_classes=(1+np.flatnonzero(c<0)).tolist(),
                passes=bool(d.mean()>0 and seed.min()>0 and loo.min()>0))


def evaluation(docs,labels,y,g,winners):
    fixed,test=docs
    matrix={a:np.full((len(y),12),np.nan) for a in labels}
    predictions=np.full((len(y),12),np.nan)
    base=np.full_like(predictions,np.nan)
    bodies=[]
    for i,mask in enumerate(winners):
        use=(g-1)//2==i
        hold=y[use]
        for a in labels:
            key=f'{i}_{a}'
            with np.load(S/'test'/(key+'.npz'),allow_pickle=False)as f:
                z=f['logits']
            r=test['rows'][key]['result']
            temp=fixed['rows'][key]['result']['temperature_index']
            match(z,hold,r['raw'])
            match(z,hold,r['calibrated'],GRID[temp])
            matrix[a][use]=prob(z,temp)
        grouped=collect({a:m[use] for a,m in matrix.items()})
        base[use]=grouped[NAMES.index('gru_initial')]
        predictions[use]=grouped[members(mask)].mean(0)
        info={}
        for name,selected in [('gru',[2]),('mix',members(mask))]:
            ids=[f'{i}_{GROUPS[j][0]}_seed{s}_{GROUPS[j][1]}' for j in selected for s in range(3)]
            info[name]=dict(invocations=len(ids),unique=len({fixed['rows'][k]['body'] for k in ids}))
        bodies.append(info)
    single={a:performance(y,g,m)for a,m in matrix.items()}
    arms={}
    for a in ARMS:
        arms[a]=compare(*[[single[f'{a}_seed{s}_{b}'] for s in range(3)] for b in STATES])
    ref=performance(y,g,base)
    mix=performance(y,g,predictions)
    both=(predictions.argmax(1)==y).astype(int)-(base.argmax(1)==y).astype(int)
    gain=compare([ref],[mix])
    gain.update(wins=int((both>0).sum()),losses=int((both<0).sum()))
    del gain['passes']
    gain['all_three']=bool(gain['macro']>0 and all(mix[k]>=ref[k]for k in ('minimum_class','minimum_person')))
    return dict(singles=single,transfer=arms,bodies=bodies,baseline=ref,mean_8=mix,gain=gain)


if __name__=='__main__':
    main(sys.argv[3])
