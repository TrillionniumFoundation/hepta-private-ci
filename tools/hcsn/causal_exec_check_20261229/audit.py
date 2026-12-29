"""Offline numerical check of a pinned Rust arithmetic/control test, without executing Rust."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
TEST=HERE.parent/'causal_execute_20261229'
STEM=HERE.parent/'causal_stem_20261229'
PINS={STEM/'RELEASE.json':'29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2',
      TEST/'causal_execute.rs':'211739d9f5d40c63ce6aac4761f69c32c19982fc8d6f1abf9b3d63c4b4e60c80',
      TEST/'prepare.py':'3adea31c1a083f979bdd6ea3faebd9723ead3e05dfd344745c2d4a90317fc7fe',
      TEST/'vectors.json':'9c67618506b9b3df65045571e8fb88343c91d0bcaee37852d11f17cb8c2e96fc',
      HERE/'mirror.c':'e4ad1b7b7e62491db15682cad851c880cb1709d2689a1a0f7e69e0d573349068'}
DIMS={'0.1B':(24,1024),'0.5B':(30,2048),'1B':(38,2560)}
Q=1<<24
F=np.float32
I=np.int64


def check(ok,why):
    if not ok:
        raise ValueError(why)


def digest(arr):
    return sha256(memoryview(np.ascontiguousarray(arr)).cast('B')).hexdigest()


def peak(arr):
    return float(np.abs(arr).max(initial=0))


def sources():
    for path,expected in PINS.items():
        check(sha256(path.read_bytes()).hexdigest()==expected,'source mismatch '+path.name)
    release=json.loads((STEM/'RELEASE.json').read_bytes())['files']
    for key in ['native.py','stem.py','q24_renewal.hepta']+[
            'results/'+size+'/'+name for size in DIMS for name in ('manifest.json','weights.npz','ci_prior.npz')]:
        data=(STEM/key).read_bytes()
        check(release[key]==[len(data),sha256(data).hexdigest()],'asset mismatch '+key)
    spec=json.loads((TEST/'vectors.json').read_bytes())
    check([v['size'] for v in spec['models']]==list(DIMS),'profile order')
    return spec


def events():
    # Rebuild from the seed. No score array is a parameter of this function.
    rng=np.random.default_rng(662991)
    x=rng.uniform(-1,1,(4,32)).astype(F)
    x[:,4:8]=rng.integers(0,2,(4,4))
    x[:,:4]*=x[:,4:8]
    x[:,12:16]=abs(x[:,12:16])
    x[:,16:20]=rng.integers(0,2,(4,4))
    x[:,24:]=abs(x[:,24:])
    x=np.rint(x*32)/32
    x[:,0]=[1.,0.,-1.,.5]
    x[:,4]=[1.,0.,1.,1.]
    x[:,8]=[-1.,0.,.5,-.25]
    return x


def coefficients(d,c):
    x=.825-d
    y=np.maximum(x,0)
    z=np.exp(-y)
    gap=-np.expm1(-y)
    call=gap*gap*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call+=(640/3711)*(y*np.exp(-4*y)-gap)
    put=(1+3*y)*np.exp(-3*y)
    hit=np.where(x>=0,(.625+.5*y)*z*z,1-.375*np.exp(2*np.minimum(0,x)))
    hit=hit.clip(0,1)
    dt=.05+.95/(1+np.exp(-c.clip(-50,50)))
    rate=hit+.5
    equilibrium=.5/rate
    b=np.exp(-.75*dt)
    a=np.exp(-rate*dt)
    arg=abs(rate-.75)*dt
    div=np.divide(-np.expm1(-arg),arg,out=np.ones_like(arg),where=arg>0)
    g=.1875*hit*dt*np.maximum(a,b)*div
    steady=(3*call.clip(0,1)+9*put+4*equilibrium*hit)/16
    return np.stack((b,g,(1-b)*steady-g*equilibrium,a,(1-a)*equilibrium),axis=-1)


def rest():
    z=np.array([0.],dtype=float)
    b,g,s,a,t=coefficients(z,z)[0]
    u=t/(1-a)
    initial=np.array([(s+g*u)/(1-b),u],F)
    check(np.array_equal(initial*Q,(initial*Q).astype(I)),'rest quantization')
    return (initial*Q).astype(I)


class Mirror:
    def __init__(self,folder):
        file=Path(folder)/'mirror.so'
        args=['gcc','-std=c11','-O3','-fPIC','-shared','-ffp-contract=off','-fno-fast-math',
              str(HERE/'mirror.c'),'-lm','-o',str(file)]
        subprocess.run(args,check=True,env={**os.environ,'TMPDIR':str(folder)})
        self.lib=ct.CDLL(str(file.resolve()))
        self.sha=sha256(file.read_bytes()).hexdigest()
        self.lib.mat.argtypes=[ct.c_int]*3+[ct.c_void_p]*4
        self.lib.evolve.argtypes=[ct.c_int]*3+[ct.c_void_p]*7
        self.lib.mat.restype=self.lib.evolve.restype=ct.c_int

    def mat(self,x,w,b):
        check(x.ndim==w.ndim==2 and x.shape[1]==w.shape[1] and
              all(a.dtype==F and a.flags.c_contiguous for a in (x,w)) and
              (b is None or (b.shape==(len(w),) and b.dtype==F and b.flags.c_contiguous)),
              'dot input')
        y=np.empty((len(x),len(w)),F)
        check(self.lib.mat(len(x),x.shape[1],len(w),x.ctypes.data,w.ctypes.data,
                           b.ctypes.data if b is not None else None,y.ctypes.data)==0,'dot')
        return y

    def update(self,init,arrays,cold):
        n,d=arrays[0].shape
        check(all(a.dtype==F and a.shape==(n,d) and a.flags.c_contiguous for a in arrays)
              and len(arrays)==3 and init.shape==(2,) and init.dtype==I and init.flags.c_contiguous,
              'evolution input')
        coeff=np.empty((n,d,5),I)
        state=np.empty((n,d,2),I)
        mix=np.empty((n,d),F)
        check(self.lib.evolve(n,d,int(cold),init.ctypes.data,
              *(v.ctypes.data for v in (*arrays,coeff,state,mix)))==0,'state range')
        return coeff,state,mix


def recurrence(init,p,cold,op=None,layer=0):
    n,d,_=p.shape
    h=np.empty((n,d,2),I)
    current=np.tile(init,(d,1))
    for t in range(n):
        if cold:
            current[:]=init
        b,a=current.T
        m,g,r,j,l=p[t].T
        high=(m*b+g*a+(Q//2))//Q+r
        low=(j*a+(Q//2))//Q+l
        if op:
            x,y=op(tuple(p[t].T),b,a,layer,t)
            check(np.array_equal(high,x) and np.array_equal(low,y),'physical HIA')
        current=h[t]=np.stack((high,low),axis=1)
    check(h.min()>=0 and h.max()<=Q,'state outside domain')
    return h


def numpy_update(init,arrays,cold,op,layer):
    drive,clock,gate=arrays
    coeff=coefficients(drive,clock)
    check(coeff.dtype==F,'expected fp32 law')
    words=np.floor(coeff.astype(float)*Q).astype(I)
    state=recurrence(init,words,cold,op,layer)
    b0=F(init[0])/F(Q)
    mix=(state[:,:,0].astype(F)*(6/Q)-6*b0)/(1+np.exp(-gate.clip(-50,50)))
    return words,state,np.ascontiguousarray(mix)


def assets(size):
    path=STEM/'results'/size
    arrays=[]
    for file in ['weights.npz','ci_prior.npz']:
        with np.load(path/file,allow_pickle=False) as z:
            check(str(z['preset'])==size and float(z['gain'])==.25 and int(z['version'])==1,
                  'profile')
            arrays.append((z['book'].copy(),z['head'].copy()))
    (book,w),(book2,p)=arrays
    candidate=w.copy()
    candidate[8]*=F(.75)
    candidate[8,-1]+=F(.225)
    check(np.array_equal(book,book2) and np.array_equal(candidate,p) and
          digest(candidate)==digest(p),'row identity')
    return book,w,p,json.loads((path/'manifest.json').read_bytes())


def f32bytes(a):
    check(a.dtype==F and a.flags.c_contiguous and np.isfinite(a).all(),'finite contiguous f32')
    return memoryview(a).cast('B')


class Ledger:
    def __init__(self,meta):
        self.meta=meta
        self.raw=sha256()
        self.entries=[]
        self.length=0

    def add(self,name,t):
        data=f32bytes(t)
        rec=[name,list(t.shape),t.size,sha256(data).hexdigest()]
        check(self.meta['tensors'][len(self.entries)]==rec,'matrix '+name)
        self.raw.update(data)
        self.entries.append([name,t.size,rec[3]])
        self.length+=len(data)

    def finish(self):
        check(len(self.meta['tensors'])==len(self.entries) and self.raw.hexdigest()==self.meta['sha256']
             and self.length==self.meta['bytes']==4*self.meta['weights'],'whole file')
        return self.entries


def matrices(book,d):
    # Direct row and column indexing, independent of Stem.matrix's roll operations.
    rows=np.arange(d,dtype=np.int64)
    indices=(2*rows[:,None]+1)*rows[None,:]%(4*d)
    indices[:,0]=4*d
    cos=book[indices]
    phase=np.where((73*rows+17*rows**2)%199<99,F(1),F(-1))
    projection=np.ascontiguousarray(cos[:,:32]*phase[:,None]*F(math.sqrt(d)/4))
    def affine(layer,site):
        n=4*layer+site+1
        i=(rows-17*n-1)%d
        j=(rows-31*n-3)%d
        w=(cos.T if site==3 else cos)[np.ix_(i,j)]
        w*=phase[(rows-13*n)%d,None]
        w*=phase[(rows+7*n)%d][None,:]
        w*=F((.25,.125,.25,1.)[site])
        t=((rows+37*layer)%d+.5)/d
        b=((-2.5+4*t) if site==1 else (.25-.5*t) if site==2 else np.zeros(d)).astype(F)
        return np.ascontiguousarray(w),b
    return projection,affine


def compare(x,y):
    delta=np.abs(x.astype(float)-y)
    return dict(max=float(delta.max()),different=int((delta!=0).sum()),total=int(delta.size))


def carry(scores):
    scaled=scores.astype(float)*Q
    words=(np.sign(scaled)*np.floor(abs(scaled)+.5)).astype(I)
    # The request uses the previous emitted values. At t=0 these are all zero.
    previous=np.zeros((len(words),8),I)
    previous[1:,:4]=2*words[:-1,8:12]-Q
    previous[1:,4:]=words[:-1,4:8]
    return words[:,:8],previous


def simulate(size,mirror,op):
    # No labels, vectors, target scores or Rust test cases are accepted here.
    layers,d=DIMS[size]
    book,base,child,manifest=assets(size)
    l=Ledger(manifest)
    inp,matrix=matrices(book,d)
    l.add('input',inp)
    init=rest()
    x=events()
    names=['numpy32','serial32','numpy64','serial64','numpy_reset','serial_reset','serial_perturb']
    a={}
    states={k:[] for k in names}
    count_diff=total_words=peak_word=0
    for k in names:
        z=x.copy()
        if k=='serial_perturb':
            z[-1,8]*=-1
        a[k]=mirror.mat(z,inp,None) if k.startswith('serial') else z@inp.T
    gain=F(.25)/np.sqrt(F(layers))
    for layer in range(layers):
        blocks={k:[] for k in names}
        for site in range(4):
            w,b=matrix(layer,site)
            prefix='block.'+str(layer)+'.'+str(site)
            l.add(prefix+'.W',w)
            l.add(prefix+'.bias',b)
            for k in names:
                z=a[k] if site<3 else blocks[k][3]
                transformed=mirror.mat(z,w,b) if k.startswith('serial') else z@w.T+b
                if site<3:
                    blocks[k].append(transformed)
                else:
                    a[k]+=gain*transformed
            if site==2:
                for k in names:
                    cold=k.endswith('reset')
                    if k in ('numpy32','numpy_reset','serial32'):
                        words,h,y=numpy_update(init,blocks[k],cold,op if k.startswith('numpy') else None,layer)
                    else:
                        words,h,y=mirror.update(init,blocks[k],cold)
                        check(np.array_equal(h,recurrence(init,words,cold)),'independent Q24 recurrence')
                    if k=='numpy32':
                        q2,_,_=mirror.update(init,blocks[k],False)
                        count_diff+=int((words!=q2).sum())
                        total_words+=words.size
                        peak_word=max(peak_word,int(abs(words-q2).max()))
                    states[k].append(h)
                    blocks[k].append(y)
            del w
        check(np.array_equal(a['serial64'][:3],a['serial_perturb'][:3]),'future affected prefix')
    l.add('head',base)
    entries=l.finish()
    scores={}
    for k,h in a.items():
        z=np.pad(h,((0,0),(0,1)),constant_values=1)
        a0,b0=[mirror.mat(z,w,None) if k.startswith('serial') else z@w.T for w in (base,child)]
        combined=np.vstack((a0[:2],b0[2:]))
        check(np.array_equal(np.delete(a0,8,axis=1),np.delete(b0,8,axis=1)),'other head rows changed')
        scores[k]=(a0,b0,combined)
    check(peak(scores['serial64'][2][3]-scores['serial_perturb'][2][3])>.001,'empty perturbation')
    return dict(scores=scores,states={k:np.stack(v) for k,v in states.items()},
        tensor_rows=entries,bytes=l.length,whole_file=l.raw.hexdigest(),original=digest(base),
        candidate=digest(child),initial=init,events=(x*Q).astype(I),
        words=dict(changed=count_diff,peak=peak_word,total=total_words))


def validate_reference(size,result,spec):
    layers,d=DIMS[size]
    check((spec['size'],spec['d'],spec['layers'])==(size,d,layers),'case profile')
    for left,right in [('tensor_rows','tensors'),('bytes','size_bytes'),('whole_file','base'),
                       ('original','original'),('candidate','candidate')]:
        check(result[left]==spec[right],'identity '+right)
    for left,right in [('events','events'),('initial','rest')]:
        check(np.array_equal(result[left],spec[right]),'reference '+right)
    states=result['states']['numpy32']
    final=states[:,-1].transpose(0,2,1)[:,:,None,:]
    check(digest(final)==spec['hia_state'],'HIA state digest')
    a,b,c=result['scores']['numpy32']
    check(np.array_equal(c,spec['targets']),'target scores')
    check(np.array_equal(a,spec['unchanged']),'original scores')
    check(np.array_equal(result['scores']['numpy_reset'][0],spec['reset']),'reset scores')


def evidence(size,result,spec):
    validate_reference(size,result,spec)
    layers,d=DIMS[size]
    scores=result['scores']
    base,child,normal=scores['numpy32']
    old,new,serial=scores['serial64']
    history=result['states']
    # Changing the active head only changes one lane. Its first Cell feedback is one step later.
    ch,feedback=carry(serial)
    before,older=carry(old)
    hc,hs=carry(normal)
    changed=np.argwhere(feedback!=older).tolist()
    check(changed==[[3,0]] and np.array_equal(ch,before),'partial readout causality')
    threshold=peak(serial-np.asarray(spec['targets']))
    temporal=peak(serial[:2]-np.asarray(spec['reset'])[:2])
    edited=peak(serial[2:,8]-np.asarray(spec['unchanged'])[2:,8])
    check(threshold<.0002 and temporal>.01 and edited>.01,'test threshold')
    def outside(z):
        return [[int(i),int(j),int(z[i,j])] for i,j in np.argwhere(abs(z)>Q)]
    # The raw encoder bounds inputs, not necessarily the signed readout logits.
    check(not outside(feedback),'lagged fixture')
    check(np.array_equal(serial[:3],scores['serial_perturb'][2][:3]),'temporal perturbation')
    check(np.array_equal(old[0],scores['serial_reset'][0][0]),'first event is initially cold')
    check(peak(old[1:]-scores['serial_reset'][0][1:])>.01,'history signal')
    state_size=layers*d*16
    return dict(size=size,layers=layers,d=d,sha256=result['whole_file'],bytes=result['bytes'],
                parameters=result['bytes']//4,tensors=len(result['tensor_rows']),
                initial=result['initial'].tolist(),original=result['original'],child=result['candidate'],
                same_input_coefficient_words=result['words'],
                backend={k:dict(scores=compare(scores[k][2],normal),states=compare(history[k],history['numpy32']),
                    final_states=compare(history[k][:,-1],history['numpy32'][:,-1]))
                    for k in ('numpy64','serial32','serial64')},
                original_scores=compare(old,base),candidate_scores=compare(new,child),
                state_order='layers, pair, batch=1, channel',
                hia_state=spec['hia_state'],
                serial_last_state=digest(history['serial64'][:,-1].transpose(0,2,1)[:,:,None,:]),
                host=dict(drive_delta_q24=compare(ch,hc),lagged_delta_q24=compare(feedback,hs),
                    drive_outside_unit=outside(ch),numpy_drive_outside_unit=outside(hc),
                    drive_max_word=int(np.max(abs(ch))),lagged_max_word=int(np.max(abs(feedback))),
                    child_visible_only_at=changed,drive_changed_by_child=not np.array_equal(ch,before),
                    v1_state_bytes=state_size,extra_head_bytes=28*(d+1)*4,
                    payload_with_two_states=result['bytes']+28*(d+1)*4+2*state_size,
                    dot_terms_per_event=32*d+4*layers*d*d+28*(d+1)),
                score_digest=digest(serial),glued_trace=[threshold,temporal,edited],
                counterfactual=dict(serial_cold=peak(old-scores['serial_reset'][0]),
                    serial_child=peak(serial-old),change_last_response=peak(serial-scores['serial_perturb'][2]),
                    change_earlier=peak(serial[:3]-scores['serial_perturb'][2][:3])))


def control_scope():
    text=(TEST/'causal_execute.rs').read_text()
    commit=text.index('let receipt=checked(commit_cell_step(')
    labels=['s.targets[','s.unchanged[','s.reset[']
    check(all(text.count(v)==1 and text.index(v)>commit for v in labels),'score references')
    for expression in ['self.model.run(&r.feature_vector_q24[..32],&mut self.state,self.generation)',
                        'prediction_q24:r.feature_vector_q24[32..].to_vec()',
                        'let mut v=s.events[t].to_vec();','v.extend_from_slice(&previous);',
                        'state:state.clone(),generation:g','state=port.state;',
                        'assert_eq!(receipt.selected_candidate,id("abstain"));',
                        'observed_memory_bytes:4096, transient_allocation_bytes:4096,',
                        'queue_age_micros:3,latency_micros:20,']:
        check(expression in text,'source scope')
    return dict(reference_reads_after_commit=True,input_channels=32,previous_channels=8,
                observation_bytes=320,receipt_scores=8,fixture_memory_bytes=4096,
                fixture_transient_bytes=4096,fixture_us=20,
                tested_persistent_dense_checkpoint=False,compiled_or_ran_host_rust=False)


def run(sizes,physical):
    fixture=sources()
    control=control_scope()
    report=dict(schema='hepta.offline.dense-reference.v1',checked={str(k.relative_to(HERE.parent)):v
                    for k,v in PINS.items()},numpy=np.__version__,python=sys.version.split()[0],
                gcc=subprocess.check_output(['gcc','-dumpfullversion'],text=True).strip(),
                threads=os.environ.get('OPENBLAS_NUM_THREADS'),physical_hia=physical,
                scope=control,models={},gpu=False,network=False,
                verifier=sha256(Path(__file__).read_bytes()).hexdigest())
    with TemporaryDirectory(dir=HERE) as tmp:
        mirror=Mirror(tmp)
        op=None
        if physical:
            sys.path.insert(0,str(STEM))
            from native import Native
            op=Native(tmp)
        report['c_binary']=mirror.sha
        for size in sizes:
            # Reference data is consumed only after the numerical replay is complete.
            v=simulate(size,mirror,op)
            reference=next(s for s in fixture['models'] if s['size']==size)
            report['models'][size]=evidence(size,v,reference)
            print('checked',size,report['models'][size]['glued_trace'],file=sys.stderr,flush=True)
            del v
        if op:
            report['native']=op.report
            if sizes==list(DIMS):
                check(op.report['pairs']==fixture['reference']['pairs'] and
                      op.report['calls']==fixture['reference']['calls'],'native workload')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--hia',action='store_true')
    p.add_argument('--sizes',nargs='+',default=list(DIMS),choices=tuple(DIMS))
    args=p.parse_args()
    print(json.dumps(run(args.sizes,args.hia),indent=2,sort_keys=True,allow_nan=False))
