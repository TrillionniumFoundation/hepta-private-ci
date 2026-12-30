"""Synthetic front-end stress experiments. No audio, answer, or gallery files."""
from pathlib import Path
import os,sys,tempfile
HERE=Path(__file__).resolve().parent
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
os.environ['TMPDIR']=str(HERE)
tempfile.tempdir=str(HERE)
sys.path.insert(0,str(HERE))
import ctypes as ct, subprocess, ast, hashlib, json, time, itertools
import numpy as np
from event_retrieve import EventBank, Events, EventKernel, offsets, gather, FIELDS

REFERENCE={
'film_seek.c':'c96e85a95e1a374aa8e9480d6c13325341e26a4dcb38867a3bde76e0f40733d1',
'film_seek.py':'a18ca3f740b303ab9cef8c11e7d642833bd8943e73eb567e88927760ca8dd2a8',
'film_ear.py':'4a2a41c154de5ad10d13e15892f52966b4f2eda1dfd2d0d1387ebfbdb1646faa',
'film_span_direct.py':'025a295d401c3b4f0a5e7b98ace786b31fb8007a7e8daf55b0bce55fe81c16d5',
'film_span_rank.py':'6941f7df7a580ba5285b12f94ce07818a17a2fea759767ef1bb4f7b12c1578f0',
'film_span_budget.py':'a763f7379131ed3defbdec9cb37480bfe0baa3e993c2330bcb8aee28b8632c4e',
'film_span_collect.py':'a2effb0571d17c07bd19e5dec424aa1dd8b3dda95b55b7d72dfac4a1eb3d0526',
'film_gallery.py':'91d079df258fbe6dd476a324ad058dea80f808b2367bb13ba20cd40cc8ec041a',
'film_role_audio.py':'bd7e88b303bed2f6a7776804bf971441b292967a1c7f5001db698b85d4547726'}
PICK={'film_ear.py':'unit','film_seek.py':'Search frames','film_span_collect.py':'require',
      'film_span_rank.py':'order clip variable_span iou_defect',
      'film_span_budget.py':'coarse cap_first fine choose',
      'film_span_direct.py':'pick_bank forward','film_gallery.py':'candidates',
      'film_role_audio.py':'short'}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def reference(folder):
    for key,expected in REFERENCE.items():
        if digest(folder/key)!=expected:raise ValueError(key)
    z=dict(ROOT=folder,SCALE=1<<24,np=np,ct=ct,Path=Path,tempfile=tempfile,subprocess=subprocess)
    for key,select in PICK.items():
        tree=ast.parse((folder/key).read_text())
        tree.body=[t for t in tree.body if isinstance(t,(ast.FunctionDef,ast.ClassDef))
                   and t.name in select.split()]
        assert len(tree.body)==len(select.split())
        exec(compile(tree,key,'exec'),z)
        if key=='film_span_collect.py':z['check']=z['require']
    return z

def make_refs(X):
    a=np.concatenate(X).astype('<f4')
    p=offsets(list(map(len,X)))
    return Events((a,p),None,None,np.diff(p))
def check_bottleneck(lib,kernel):
    allrows=[np.eye(20,dtype='f4')[list(row)]
             for n in range(1,5) for row in itertools.product(range(2),repeat=n)]
    d,a,b=kernel.search(make_refs(allrows),make_refs(allrows))
    witnesses=0
    for i,x in enumerate(allrows):
        for j,y in enumerate(allrows):
            table=[]
            def visit(s,p,q,score):
                now=max(score,1.-int(np.array_equal(x[p],y[q])))
                if q==len(y)-1:table.append((now,p+1,s))
                for dp,dq in ((1,0),(0,1),(1,1)):
                    if p+dp<len(x) and q+dq<len(y):visit(s,p+dp,q+dq,now)
            for s in range(len(x)):visit(s,s,0,0)
            assert (d[i,j],b[i,j])==min(table)[:2] and (d[i,j],b[i,j],a[i,j]) in table
            witnesses+=len(table)
    gen=np.random.default_rng(3214509)
    inp=[gen.standard_normal((n,20),dtype='f4') for n in (*range(1,50),125,4096)]
    inp+=[np.zeros((13,20),dtype='f4'),np.eye(20,dtype='f4')[:17]]
    raw=lib['frames'](inp,1)
    rep=kernel.events(raw)
    for idx in range(len(inp)):
        x=raw[0][raw[1][idx]:raw[1][idx+1]].astype('f8')
        jumps=np.sum(np.diff(x,axis=0)**2,axis=1)
        selected=[k+1 for k in np.argsort(-jumps,kind='stable') if jumps[k]>.28**2]
        bound=[0]+sorted(selected[:(len(x)-1)//4])+[len(x)]
        p,q=rep.data[1][idx:idx+2]
        assert rep.original_count[idx]==len(selected)+1
        assert rep.start[p:q].tolist()==bound[:-1] and rep.end[p:q].tolist()==bound[1:]
        for r,s,t in zip(rep.data[0][p:q],bound,bound[1:]):
            w=x[s:t].sum(axis=0);w=w/(np.linalg.norm(w) or 1.)
            assert np.allclose(r,w,atol=1e-7,rtol=0)
    query=make_refs([x[:11] for x in inp])
    query.data=lib['frames']([x[:11] for x in inp],1)
    both=kernel.search(query,query,True)
    sep=kernel.search(query,query)+lib['Search'](1).score(query.data,query.data,.14)
    assert all(np.array_equal(a,b) for a,b in zip(both,sep))
    return dict(binary_pairs=d.size,alignment_paths=witnesses,segmentation_clips=len(inp),
                dual_single_field_checks=sum(a.size for a in both))

def collide():
    orders=[(0,)+a+b+(9,) for a in itertools.permutations(range(1,5))
            for b in itertools.permutations(range(5,9))]
    T=np.eye(20,dtype='f4')
    def form(word):
        return np.repeat(T[list(word)],[16]+[1]*8+[16],axis=0)
    bank=[form(w) for w in orders]+[form((12,)+w[1:]) for w in orders[:64]]
    clips=[np.concatenate((np.repeat(T[10:11],8,axis=0),x,np.repeat(T[11:12],8,axis=0)))
           for x in bank[:576]]
    return bank,clips,np.arange(576),np.tile([8,48],(576,1))
def challenge(tag,seed,n=192):
    rng=np.random.default_rng(seed)
    words=np.array([(0,)+w+(9,) for w in itertools.permutations(range(1,9),4)],'i4')
    words=words[rng.permutation(len(words))[:768]]
    centers=np.linalg.qr(rng.normal(size=(20,20)))[0]
    if tag=='subthreshold':
        centers[1:9]=centers[12]+.16*centers[1:9]
        centers[1:9]/=np.linalg.norm(centers[1:9],axis=1)[:,None]
    def build(letters,lengths,jitter=.006):
        x=np.repeat(centers[list(letters)],lengths,axis=0)
        v=rng.uniform(-jitter,jitter,x.shape)
        return ((x+v)*rng.uniform(.90,1.1,(len(x),1))).astype('f4')
    bank=[build(w,[10,1,1,1,1,10]) for w in words]
    ids=rng.choice(len(bank),n,replace=False)
    clips=[];span=[]
    for k in ids:
        word=words[k]
        lengths=[rng.integers(4,19),*rng.integers(1,7,size=4),rng.integers(4,19)]
        if tag in ('outlier','smooth','subthreshold'):lengths=[10,1,1,1,1,10]
        left,right=rng.integers(8,16,size=2)
        sample=build([10,*word,11],[left,*lengths,right])
        if tag=='outlier':
            sample[left+5]=centers[13]
        if tag=='smooth':
            r=sample.copy()
            sample[1:-1]=.2*r[:-2]+.6*r[1:-1]+.2*r[2:]
        clips.append(sample)
        span.append([left,len(sample)-right])
    return bank,clips,ids,np.array(span)
def broken_landmark(n=192):
    words=[(0,a,b,c,16,15) for a,b,c in itertools.product(range(1,11),repeat=3)
           if a!=b and b!=c]
    T=np.eye(20,dtype='f4')
    bank=[np.repeat(T[list(w)],4,axis=0) for w in words]
    ids=np.random.default_rng(2026122905).choice(len(bank),n,replace=False)
    clips=[]
    for i in ids:
        w=list(words[i]);w[4]=17
        clips.append(np.repeat(T[[11,11,*w,12,12]],4,axis=0))
    return bank,clips,ids,np.tile([8,32],(n,1))
def disagreement(seed=2026122906):
    eye=np.eye(20)
    rng=np.random.default_rng(seed)
    def bulk(x):
        return np.repeat(x,4,axis=0).astype('f4')
    bank=[]
    for i in range(639):
        x=eye[:6].copy()
        j=i%6
        t=.101+.020*rng.random()
        v=rng.normal(size=12);v/=np.linalg.norm(v)
        x[j]=(1.-t)*x[j]+np.r_[np.zeros(8),v*np.sqrt(t*(2-t))]
        bank.append(bulk(x))
    bank.append(bulk(.969*eye[:6]+np.sqrt(1.-.969**2)*eye[8:14]))
    query=bulk(eye[[6,6,0,1,2,3,4,5,7,7]])
    costs=[np.min(np.sum(x*query[8:32],axis=1)) for x in bank[:-1]]
    return bank,[query,query.copy()],np.array([639,int(np.argmax(costs))]),np.tile([8,32],(2,1))
def scrambled(seed=2026122907,n=128):
    rng=np.random.default_rng(seed)
    basis=rng.standard_normal((768,24,20),dtype='f4')
    basis/=np.linalg.norm(basis,axis=2,keepdims=True)
    ids=rng.choice(len(basis),n,replace=False)
    clips=[np.vstack((np.zeros((8,20),'f4'),basis[i],np.zeros((8,20),'f4'))) for i in ids]
    return list(basis),clips,ids,np.tile([8,32],(n,1))

class Recorder:
    def __init__(self,engine):
        self.engine=engine
        self.calls=[]
    def score(self,x,y,gap,choice=None):
        self.calls.append((None if choice is None else choice.copy(),
            len(x[0])*len(y[0]) if choice is None else
            int((np.diff(x[1]).astype('i8')[:,None]*np.diff(y[1])[choice]).sum())))
        return self.engine.score(x,y,gap,choice)
def prior(lib,engine,bank,clips,span):
    r=Recorder(engine)
    if span:data=lib['forward'](r,clips,bank,lib['frames'])
    else:data=lib['short'](lib['candidates'](r,clips,bank))
    assert len(r.calls)==2
    return data,r.calls[1][0],r.calls[0][1],r.calls[1][1]

def episode(lib,engine,args):
    bank,clips,ids,limits=args
    event=EventBank(engine,bank,lib['frames'],lib['choose'])
    output={};runtime={};counts={}
    def add(tag,top,body,a,b,coarse,fine):
        rec=output.setdefault(tag,{k:[] for k in ('rank','a','b')})
        rank=np.array([list(dict.fromkeys((*t,*u))) for t,u in zip(top,body)])
        assert rank.shape==(len(top),160)
        rec['rank'].append(rank);rec['a'].append(a);rec['b'].append(b)
        q=counts.setdefault(tag,[0,0]);q[0]+=int(coarse);q[1]+=int(fine)
    def mark(tag,t):
        runtime[tag]=round(runtime.get(tag,0)+time.monotonic()-t,6)
    covered=misleading=clipped=0
    for k in range(0,len(ids),192):
        rows=clips[k:k+192]
        for key,latest in [('gallery',False),('span',True)]:
            t=time.monotonic()
            s,table,c,f=prior(lib,engine,bank,rows,latest)
            mark(key,t)
            add(key,s['ids'],table,s['start'][:,0],s['end'][:,0],c,f)
        for metric in ('sum','dual','max'):
            t=time.monotonic()
            r,trace=event.propose(rows,True,promote=metric!='sum',metric=metric)
            mark('event_'+metric,t)
            table=trace['candidate'];c=trace['coarse_cells'];f=trace['fine_cells']
            assert np.all((0<=r['start'])&(r['start']<r['end']))
            assert np.all(r['end']<=np.array(list(map(len,rows)))[:,None])
            add('event_'+metric,r['ids'],table,r['start'][:,0],r['end'][:,0],c,f)
            if metric=='sum':continue
            gate=trace['strong']
            aa=np.where(gate,trace['event_start'][:,0],r['start'][:,0])
            bb=np.where(gate,trace['event_end'][:,0],r['end'][:,0])
            add(metric+'_boundaries',r['ids'],table,aa,bb,c,f)
            if metric=='dual' and k==0:
                check0=event.batches(rows[:4],batch_size=2,event_bounds=True)
                assert np.array_equal(check0['ids'],r['ids'][:4])
                assert np.array_equal(check0['start'][:,0],aa[:4])
                assert np.array_equal(check0['end'][:,0],bb[:4])
        add('only_max',table,table,trace['event_start'][:,0],trace['event_end'][:,0],c,0)
        initial=trace['raw_before']
        index=np.argmax(table==initial[:,0:1],axis=1)
        add('max_uncorrected',initial,table,trace['fine_start'][np.arange(len(rows)),index],
            trace['fine_end'][np.arange(len(rows)),index],c,f)
        clipped+=int(trace['clipped'].sum())
        win=table[:,0]==ids[k:k+len(rows)]
        covered+=int((gate&win).sum())
        misleading+=int((gate&~win).sum())
    obj={name:{k:np.concatenate(t) for k,t in v.items()}for name,v in output.items()}
    span=obj['span']['rank']
    summary={}
    for name,val in obj.items():
        a,b=val['a'],val['b']
        r=val['rank']
        right=r[:,0]==ids
        err=np.abs(np.column_stack((a,b))-limits)
        row=dict(exact_first=int((right&(err.sum(axis=1)==0)).sum()),
                 abs_endpoint_sum_at_correct_first=int(err[right].sum()))
        for n in (1,10,16,160):
            now=(r[:,:n]==ids[:,None]).any(axis=1)
            old=(span[:,:n]==ids[:,None]).any(axis=1)
            row['hit'+str(n)]=int(now.sum())
            row['gain_harm'+str(n)]=[int((now&~old).sum()),int((~now&old).sum())]
        row['coarse_fine_cells']=counts[name]
        assert counts[name][0]<=counts['span'][0] and counts[name][1]<=counts['span'][1]
        summary[name]=row
    return dict(rows=len(ids),gallery=len(bank),query_cap_exceeded=clipped,
                strong=covered+misleading,strong_true=covered,strong_false=misleading,arms=summary),runtime
def main():
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE.parent/'seek9'
    lib=reference(root);engine=lib['Search'](1)
    checks=check_bottleneck(lib,EventKernel(1))
    jobs={'collision':collide(),'warp':challenge('warp',2026122901),
          'smooth':challenge('smooth',2026122902),'outlier':challenge('outlier',2026122903),
          'subthreshold':challenge('subthreshold',2026122904),
          'landmark':broken_landmark(),'two_worlds':disagreement(),'dense':scrambled()}
    base=jobs['collision'][0]
    v,p=lib['frames'](base[:576],4)
    assert np.array_equal(v.reshape(576,10,20),np.broadcast_to(v[:10],(576,10,20)))
    records={};timing={}
    for name,args in jobs.items():
        result,times=episode(lib,engine,args)
        records[name]=result;timing[name]=times
        print(name,[(k,v['hit16'],v['exact_first']) for k,v in result['arms'].items()],flush=True)
    assert records['collision']['arms']['span']['hit160']<=160
    assert records['collision']['arms']['max_boundaries']['exact_first']==576
    assert records['warp']['arms']['max_boundaries']['exact_first']==192
    assert records['landmark']['arms']['event_dual']['hit1']==192
    assert records['two_worlds']['strong_false']==1
    report=dict(scope='synthetic prepared frames only',source=REFERENCE,tests=checks,panels=records,
                code={k:digest(HERE/k) for k in ('run_event_checks.py','event_seek.c','event_retrieve.py')})
    for name,data in [('event_checks.json',report),('event_seconds.json',timing)]:
        (HERE/name).write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
