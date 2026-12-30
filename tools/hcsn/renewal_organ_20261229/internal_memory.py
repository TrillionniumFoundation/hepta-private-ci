"""Install a two-event buffer in the last renewal layer. The only output seen by
the language head is the terminal hidden vector. No label-conditioned weights.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
from scipy.special import expit
import forge
import batched
import forward
import hia_joint
from hia_q38 import CarryNative, Q, S
import language_cell as lang

HERE=Path(__file__).resolve().parent
SIZE='0.1B'
WIDTH=1024
FEATURES=14
N=31*FEATURES
SCALE=4096.0
CFG=forge.program.config_for(SIZE)
MANIFEST=HERE/'weights/0.1B.json'


def check(b,message):
    if not b:
        raise ValueError(message)


def digest(a):
    return sha256(a.tobytes()).hexdigest()


def get_reader(root):
    p=root/SIZE
    m=json.loads(MANIFEST.read_text())
    check(forge.sha(p/'manifest.json')==forge.sha(MANIFEST) and m['source']==forge.pin(),'parent manifest')
    loaded=set()
    def read(name):
        f=p/(name+'.npy')
        check(forge.sha(f)==m['tensors'][name]['sha256'],'identity '+name)
        loaded.add(name)
        return np.load(f,allow_pickle=False)
    return read,loaded


def block(read,i):
    return {site+'.'+t:read(f'blocks.{i}.{site}.{t}') for site in ('drive','time','gate','out')
            for t in ('weight','bias')}


def calibration():
    lo,hi=np.stack(forward.coefficients(np.array([-100.,100.]),np.zeros(2),CFG)).T
    def next_state(c,b=.5,a=.5):
        x,y,z,u,v=c
        return x*b+y*a+z,u*a+v
    l=next_state(lo)
    h=next_state(hi)
    b0=next_state(hi,*l)[0]
    b1=next_state(hi,*h)[0]
    check(0<b0<b1<1,'response')
    return dict(low=lo.tolist(),high=hi.tolist(),after_low=l,after_high=h,
        second_low_history=b0,second_high_history=b1,contrast=b1-b0,
        from_boundary=hi[0]*(h[0]-l[0]),from_ready=hi[1]*(h[1]-l[1]))


def compile_patch(out,projection):
    # In the ideal projection D U = I. An extra column is the read phase flag
    # and another is the constant for a homogeneous threshold under RMSNorm.
    D=np.float64(projection.T)*(64./WIDTH)
    extra=forge.Body(SIZE).basis[:,32:32+FEATURES]*4.
    channel=np.repeat(np.arange(FEATURES),31)
    threshold=np.tile((np.arange(31)+.5)/32.,FEATURES)
    k=calibration()
    lines=SCALE*(D[channel]-threshold[:,None]*D[31]+2*D[30])
    scale=CFG.effective_residual_scale
    col_gain=1./(32*3*k['contrast']*scale)
    offset=-31*3*(k['second_low_history']-.375)*col_gain
    # Store the actual dense changes. The simultaneous low state contributes
    # only one common offset per coordinate.
    with out.open('xb') as f:
        np.savez_compressed(f,parent=np.array(forge.sha(MANIFEST)),
            drive=np.asarray(lines,dtype='<f4'),columns=np.asarray(extra[:,channel]*col_gain,dtype='<f4'),
            bias=np.asarray(offset*extra.sum(1),dtype='<f4'),
            readout=np.asarray((64./WIDTH)*extra.T,dtype='<f4'),
            direct=np.asarray(D[:FEATURES],dtype='<f4'),
            sites=np.arange(N,dtype='<i4'))
    return k


def install(saved,w):
    with np.load(saved,allow_pickle=False) as z:
        check(z['parent'].item()==forge.sha(MANIFEST) and np.array_equal(z['sites'],np.arange(N)),'binding')
        v={k:a.copy() for k,a in w.items()}
        v['drive.weight'][:N]=z['drive']
        v['drive.bias'][:N]=0
        for key in ('time','gate'):
            v[key+'.weight'][:N]=0
            v[key+'.bias'][:N]=0
        v['out.weight'][:,:N]=z['columns']
        v['out.bias'][:]=z['bias']
        return v,z['readout'],z['direct']


def instrument(raw):
    check(raw.shape[1:]==(2,32) and not raw[:,:,14:].any(),'reserved input')
    x=raw.copy()
    x[:,1,30]=1.
    x[:,:,31]=1.
    return x


def run_last(x,w,engine,mode):
    # Host coefficient evaluation; all 1024 recurrent pairs use the native ABI.
    def fc(a,k):
        return batched.linear(a,w[k+'.weight'],w[k+'.bias'])
    z=x.astype('f8')
    n=z/np.sqrt(np.mean(z*z,axis=2,keepdims=True)+CFG.rms_eps)
    drive=fc(n,'drive')
    coeff=np.stack(forward.coefficients(drive,fc(n,'time'),CFG))
    q=np.rint(S*coeff).astype('<i8')
    state=np.full((len(x),2,WIDTH),Q//2,dtype='<i8')
    carry=np.zeros_like(state)
    for t in range(2):
        if t==1:
            if mode=='reset':
                state.fill(Q//2)
                carry.fill(0)
            if mode=='no_ready':
                state[:,1]=Q//2
                carry[:,1]=0
            if mode=='no_boundary':
                state[:,0]=Q//2
                carry[:,0]=0
        state,carry=hia_joint.native_step(engine,q[:,:,t],state,carry)
    # Only the last event's hidden vector enters the residual, gate and head.
    response=6*(state[:,0]/Q-.375)
    gate=expit(fc(n[:,1:2],'gate')[:,0])
    delta=fc((response*gate)[:,None,:],'out')[:,0]
    y=z[:,1]+CFG.effective_residual_scale*delta
    return y,drive[:,:,:N],q[:,:,:,:N]


def terminal(y,memory,current):
    # No event history, cues or target is accessible to this decoder.
    return np.stack([y@memory.T,y@current.T],axis=1)


def measure(z,expected):
    decoded=np.rint(32*z).astype(int)
    wanted=np.rint(32*expected).astype(int)
    clipped=np.clip(decoded,0,31)
    points=clipped.sum(axis=1)
    scores=points[:,:7]+points[:,7:]
    return dict(rows_correct=int(np.all(wanted==decoded,axis=(1,2)).sum()),
                first_slots_correct=int((decoded[:,0]==wanted[:,0]).sum()),
                final_slots_correct=int((decoded[:,1]==wanted[:,1]).sum()),
                out_of_range_slots=int((clipped!=decoded).sum()),
                max_deviation=float(abs(z-expected).max())),lang.argmax(scores)


def eval_run(root,source,out):
    out.mkdir(parents=True,exist_ok=False)
    read,loaded=get_reader(root)
    projection=read('input_projection.weight')
    original=block(read,23)
    file=out/'memory.npz'
    constants=compile_patch(file,projection)
    patched,mem,direct=install(file,original)
    changed={k:int((patched[k]!=v).sum()) for k,v in original.items()}
    check(np.isfinite(mem).all(),'readout')
    # No labels are read until the terminal predictions of all arms are fixed.
    lines=lang.fixture(source/'seq.in')
    keys,weights=lang.lexicon()
    data,_=lang.encode(lines,keys,weights)
    n=len(data)
    rng=np.random.default_rng(42031)
    patterns=np.zeros((32+1024,2,32),dtype='f4')
    levels=np.arange(32)[:,None]
    patterns[:32,0,:14]=levels/32.
    patterns[:32,1,:14]=(31-levels)/32.
    patterns[32:,:,:14]=rng.integers(0,32,(1024,2,14))/32.
    raw=np.concatenate([data,patterns])
    x=batched.linear(instrument(raw),projection,read('input_projection.bias'))
    start=x.copy()
    for i in range(23):
        w=block(read,i)
        for j in range(0,len(x),256):
            x[j:j+256]=batched.layer(x[j:j+256],w,CFG)
    check(len(loaded)==194,'tensors')
    exp=raw[:,:,:14]
    engine=CarryNative()
    arms={}
    pred={}
    diagnostics={}
    for mode in ('patched','reset','no_ready','no_boundary','skip23','old_terminal'):
        count=engine.calls
        y,drive,q=run_last(start if mode=='skip23' else x,
                           original if mode=='old_terminal' else patched,engine,mode)
        decoded=terminal(y,mem,direct)
        if mode=='patched':
            guard=(exp[:,0]*32).round().astype('i4')[:,:,None]>np.arange(31)
            high=np.stack([guard.reshape(-1,N),np.ones((len(raw),N),bool)],axis=1)
            ideal=np.rint(np.stack([constants['low'],constants['high']])*S).astype('i8')
            want=ideal[high.astype('i4')].transpose(3,0,1,2)
            diagnostics=dict(plateau_changes=int(np.count_nonzero(q!=want)),
                min_high=float(drive[high].min()),max_low=float(drive[~high].max()),
                coefficients_checked=int(q.size),all_symbols_checked=int(exp.size),
                prefix_response_max=float(abs(x-start).max()))
            check(diagnostics['plateau_changes']==0,'saturation')
            check(float(abs(decoded-exp).max())<1/64,'terminal recovery')
            native,read_calls=lang.hia(decoded)
            check(np.array_equal(native,(exp*32).reshape(-1,2,2,7).sum((1,2))),'intent sums')
            diagnostics['head_calls']=read_calls
        metrics,choices=measure(decoded[:n],exp[:n])
        extra,_=measure(decoded[n:],exp[n:])
        pred[mode]=choices
        arms[mode]=dict(calls=engine.calls-count,text=metrics,grid_and_random=extra)
    # A literal store of 14 five-bit symbols is an exact cheap alternative.
    ref,_=lang.hia(exp[:n])
    pred['literal']=lang.argmax(ref)
    sealed=out/'predictions.json'
    sealed.write_text(json.dumps({k:v.tolist() for k,v in pred.items()},separators=(',',':')))
    y=np.array([lang.NAMES.index(s) for s in lang.fixture(source/'label')])
    correct={k:int((v==y).sum()) for k,v in pred.items()}
    frozen=json.loads((HERE/'results/language_blind.json').read_text())['predictions']['native']
    check(pred['patched'].tolist()==frozen,'old two-frame language scores')
    report=dict(parent=forge.sha(MANIFEST),script=forge.sha(Path(__file__)),change_count=changed,
        patch_sha256=forge.sha(file),patch_bytes=file.stat().st_size,calibration=constants,
        hia_elf=hia_joint.h.ELF,recurrence_calls=engine.calls,prior_layers=23,installed_pairs=N,
        terminal_hidden_width=1024,diagnostics=diagnostics,arms=arms,correct=correct,
        literal_first_bits=70,n=n,grid_and_random=len(patterns),predictions_sha256=forge.sha(sealed),
        automatic_adoption=False)
    (out/'result.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print(correct,diagnostics)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('root','source','out'):
        p.add_argument(n,type=Path)
    eval_run(**vars(p.parse_args()))
