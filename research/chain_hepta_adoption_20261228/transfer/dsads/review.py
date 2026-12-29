"""Independent support and decision checks for saved DSADS logits (NumPy only)."""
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
    need(z.shape==(len(y),19) and np.isfinite(z).all(), 'shape')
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
    need(prior['shape']==[9120,125,9] and prior['people']==[1140]*8 and prior['labels']==[480]*19,'balance')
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
    keys={f'{i}_{a}'for i in range(4)for a in labels}
    for j,doc in enumerate(docs):
        need(doc['test_evaluated']==bool(j) and doc['phase']==('fit','test')[j],'phase')
        need(doc['status']=='complete' and set(doc['rows'])==keys,'all arms')
        need(doc['lambdas']==RIDGE and doc['grid']==GRID,'all hyperparameters')
    return docs,labels

def sample_checks(docs,labels):
    truth=np.repeat(np.arange(19),480)
    groups=np.tile(np.repeat(np.arange(1,9),60),19)
    norm=None
    if (P/'windows.npz').exists():
        need(sha(P/'windows.npz')==read(P/'PREPARE.json')['prepared_sha'],'windows')
        with np.load(P/'windows.npz',allow_pickle=False)as a:
            need(np.array_equal(a['y'],truth)and np.array_equal(a['g'],groups),'prepared labels')
            need(np.array_equal(a['k'],np.tile(np.arange(1,61),152)),'sequence')
            norm=a['x']
    held=[]
    for i in range(4):
        is_test=(groups-1)//2==i
        is_dev=(groups-1)//2==(i+1)%4
        is_train=~(is_test|is_dev)
        rows=np.r_[np.where(is_train)[0],np.where(is_dev)[0]]
        out=np.where(is_test)[0]
        need(len(out)==2280 and len(rows)==6840,'size')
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
    need(sorted(held)==list(range(9120)),'unique coverage')
    return truth,groups,norm is not None


def select(k,doc,yval):
    r=doc['rows'][k]['result']
    with np.load(S/'fit'/(k+'.npz'),allow_pickle=False)as z:
        a=z['logits']
        need(a.shape==(4,2280,19),'validation')
        size=doc['rows'][k]['dimensions'][1]
        need(z['coefs'].shape==(4,size+1,19)and z['mean'].shape==z['sigma'].shape==(size,),'ridge dimensions')
        need(np.min(z['sigma'])>=1e-6 and np.isfinite(z['coefs']).all(),'standardization')
    need(0<=r['max_residual']<1.e-8,'residual')
    pairs=[match(z,yval,r['validation'][j])for j,z in enumerate(a)]
    which=min(range(4),key=lambda i:(-pairs[i][0],pairs[i][1],i))
    vals=[scores(a[which],yval,t)[1]for t in GRID]
    close(vals,r['losses'],'temperatures')
    t=min(range(7),key=vals.__getitem__)
    need(which==r['best'] and t==r['temperature_index'],'selected')
    return which,t

def details(docs,labels,y,g):
    decisions={}
    metrics={}
    flags={}
    for name in labels:
        out=np.full(9120,-1,dtype='int64')
        loss=[]
        for i in range(4):
            k=f'{i}_{name}'
            valid=(g-1)//2==(i+1)%4
            test=(g-1)//2==i
            ridge,temp=select(k,docs[0],y[valid])
            decisions[k]=dict(ridge=RIDGE[ridge],temperature=GRID[temp])
            if len(docs)<2:
                continue
            r=docs[1]['rows'][k]['result']
            with np.load(S/'test'/(k+'.npz'),allow_pickle=False)as f:
                z=f['logits']
            h,a=match(z,y[test],r['raw'])
            ht,b=match(z,y[test],r['calibrated'],GRID[temp])
            need(h==ht,'prediction invariance')
            out[test]=z.argmax(1)
            loss.append([a,b])
        if len(docs)==2:
            need(out.min()>=0 and out.max()<19,'predictions')
            cm=np.bincount(y*19+out,minlength=361).reshape(19,19)
            correct=out==y
            need(np.all(cm.sum(1)==480),'classes')
            hits=np.bincount(g[correct],minlength=9)[1:]
            need(hits.sum()==correct.sum()==np.trace(cm),'hits')
            metrics[name]=dict(hits=int(correct.sum()),accuracy=float(correct.mean()),
                people_hits=hits.tolist(),recall=(np.diag(cm)/480).tolist(),
                confusion=cm.tolist(),loss_raw_calibrated=np.mean(loss,axis=0).tolist())
            flags[name]=correct.astype('int64')
    return decisions,metrics,flags


def compare(flags,y,g):
    out={}
    for arm in ARMS:
        def collect(state):
            return np.array([flags[f'{arm}_seed{s}_{state}']for s in range(3)])
        initial=collect('initial')
        final=collect('selected')
        delta=final-initial
        person=np.array([delta[:,g==k].sum(1)for k in range(1,9)]).T
        people=person.sum(0)
        seed=person.sum(1)
        omit=people.sum()-people
        need(people.sum()==seed.sum()==delta.sum(),'support')
        condition=[bool(delta.sum()>0),bool(np.all(seed>0)),bool(np.all(omit>0))]
        out[arm]=dict(initial=float(initial.mean()),selected=float(final.mean()),
            gained=int(np.sum(delta>0)),lost=int(np.sum(delta<0)),net=int(delta.sum()),
            delta_pp=float(delta.mean()*100),
            subject_by_seed=person.T.tolist(),seed_net=seed.tolist(),seed_pp=(seed/9120*100).tolist(),
            people_net=people.tolist(),people_pp=(people/(1140*3)*100).tolist(),
            person_signs=[int((people>0).sum()),int((people==0).sum()),int((people<0).sum())],
            omit_one_pp=(omit/(1140*3*7)*100).tolist(),
            recall_delta_pp=[float(delta[:,y==k].mean()*100)for k in range(19)],
            three_requirements=condition,positive_transfer=all(condition))
    return out


def cost(doc,labels):
    r=doc['rows']
    def group(ks):
        rows=[r[k]for k in ks]
        times={k:sum(a[k]for a in rows)for k in ('setup_s','feature_s','head_s')}
        need(all(np.isfinite(v)and v>=0. for v in times.values()),'timer')
        return dict(**times,additional_features=sum(not a['reused']for a in rows),
            reused=sum(a['reused']for a in rows),rows=len(rows))
    return dict(elapsed_s=doc['elapsed_s'],total=group(r),models={
        k:group([f'{i}_{k}'for i in range(4)])for k in labels})


def main(full):
    docs,labels=check_plan(full)
    y,g,means=sample_checks(docs,labels)
    choices,metrics,flags=details(docs,labels,y,g)
    report=dict(frozen=sha(S/'frozen.json'),counts=[len(choices),4*len(choices),7*len(choices)],
        normalization_replayed=means,decisions=choices,costs={d['phase']:cost(d,labels)for d in docs},
        ridges=dict(Counter(str(x['ridge'])for x in choices.values())),
        temperatures=dict(Counter(str(x['temperature'])for x in choices.values())))
    if full:
        report.update(evaluation=sha(S/'evaluation.json'),metrics=metrics,paired=compare(flags,y,g))
    return report


if __name__=='__main__':
    need(len(sys.argv)==4 and sys.argv[3]in ('fit','test'),'arguments')
    print(json.dumps(main(sys.argv[3]=='test'),sort_keys=True,indent=1,allow_nan=False))

