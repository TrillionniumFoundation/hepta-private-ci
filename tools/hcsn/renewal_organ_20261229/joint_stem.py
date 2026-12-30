"""A shared 184-field HCSN state for two simultaneous sensory streams, CPU only."""
import sys,os,time,json,math,gc
from pathlib import Path
from hashlib import sha256
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import numpy as np
import torch
torch.set_num_threads(2)
import stem_precise as d
import stem_population as bank
import fashion_guard as fg
import speech_desk as sd
import phone_guards as g
from phase_core import check,save_load
from sem_frozen import file_sha
N=184
T=8
J=23
STEP=.18
A=64.
CENTER=.55
OFF=16.
SITES=195
ARMS=('parent','spectral','first','last')

def inputs(base):
    images,ids,_=fg.reserve(base)
    take=sorted(range(len(ids)),key=lambda i:sha256(('hepta-tuple-a:'+str(ids[i])).encode()).digest())[:120]
    picture,_=fg.features(images[take])
    waves,speech_truth=sd.inputs(base/'fsdd_public_pinned.zip')
    sounds=g.ev.features(waves)
    check(sounds.shape==(120,120) and (sounds**2).sum(1).max()<=28.45611,'speech bound')
    content=np.column_stack((picture[:,:64]/g.f.Q,sounds/4.))
    check(content.shape==(120,N),'joint state')
    return content,ids[take],np.asarray(speech_truth)

def stream(z,c):
    check(z.shape[1]==N and np.isfinite(z).all(),'content')
    a=np.zeros((len(z),T+1,32))
    b=a[:,:T,:J]
    b[:]=z.reshape(-1,T,J)*.5
    b[:]-=b**3*c[None,:,None]
    r=(b*b).sum(-1)
    check(r.max()<=1,'pre-emphasis norm')
    a[:,:T,J:J+T]=1-np.eye(T)
    a[:,:T,-1]=np.sqrt(1-r)
    check(np.max(np.abs((a[:,:T]**2).sum(-1)-T))<1e-11 and not a[:,-1].any(),'clock')
    return torch.from_numpy(a.astype('<f4'))

def calibration(m,affine):
    c=m.config
    def response(k,u):
        y=torch.full((T+1,),OFF+CENTER,dtype=torch.float64)
        y[T]=CENTER
        y[k]=CENTER-u
        q=affine(.825-y,torch.zeros_like(y),c.dt_min,c.dt_max)
        b,r=c.initial_boundary,c.initial_ready
        for j in range(T+1):
            b,r=q['db'][j]*b+q['g'][j]*r+q['rb'][j],q['da'][j]*r+q['ra'][j]
        return float(b)
    h=1e-5
    gain=np.array([(response(t,h)-response(t,-h))*STEP/h for t in range(T)])
    check(np.all(abs(gain)>1e-5),'slope')
    u=.25
    cubic=(np.array([response(t,STEP*u)-response(t,-STEP*u) for t in range(T)])/gain-u)/u**3
    f=torch.zeros(())
    one=affine(f+.825,f,c.dt_min,c.dt_max)
    b,r=c.initial_boundary,c.initial_ready
    for t in range(T+1):
        b,r=one['db']*b+one['g']*r+one['rb'],one['da']*r+one['ra']
    k=float(6*(b-.375))
    check(abs(k)>.2,'shared response')
    return gain,cubic,k

def branch(m,affine):
    width=m.config.width
    check(width>=max(2*N,bank.M),'width')
    p=np.zeros((width,32))
    p[:32]=np.eye(32)*(math.sqrt(width)/8)
    lift=(64/width)*math.sqrt(T/64+m.config.rms_eps)*p.T
    gain,cubic,b=calibration(m,affine)
    rows={'input_projection.weight':p.astype('<f4')}
    check(not m.input_projection.bias.count_nonzero(),'initial bias')
    for j in range(m.config.layers):
        count=width if j==0 else SITES
        rows['blocks.%d.out.weight'%j]=np.zeros((count,width),dtype='<f4')
        rows['blocks.%d.out.bias'%j]=np.zeros(count,dtype='<f4')
    for j,n in enumerate((2*N,bank.M)):
        for name in ('drive','gate','time'):
            k='blocks.%d.%s.'%(j,name)
            rows[k+'weight']=np.zeros((n,width),dtype='<f4')
            rows[k+'bias']=np.zeros(n,dtype='<f4')
    for i in range(N):
        t,k=divmod(i,J)
        for idx,sign in enumerate((1,-1)):
            j=2*i+idx
            rows['blocks.0.drive.weight'][j]=-OFF*lift[J+t]+sign*STEP*lift[k]
            rows['blocks.0.drive.bias'][j]=.825-CENTER
            rows['blocks.0.out.weight'][i,j]=sign/(3*gain[t]*.5*m.blocks[0].residual_scale)
    rows['blocks.0.out.bias'][N]=A/m.blocks[0].residual_scale
    rows['blocks.1.drive.bias'][:]=.825
    w,h=bank.bank('image')
    rows['blocks.1.gate.weight'][:,:64]=A/math.sqrt(width)*w[:,:64]
    rows['blocks.1.gate.weight'][:,N]=h/math.sqrt(width)
    for k in range(10):
        rows['blocks.1.out.weight'][N+1+k,k*81:(k+1)*81]=1/(81*b*m.blocks[1].residual_scale)
    return rows,dict(gain=gain.tolist(),cubic=cubic.tolist(),boundary=b)

def page(m,kind):
    W=np.zeros((20,m.config.width),dtype='<f4')
    b=np.zeros(20,dtype='<f4')
    if kind=='parent':W[:10,:64]=fg.heads.silhouettes()@fg.im.A.T
    else:W[:10,N+1:SITES]=np.eye(10)
    cfg=json.loads(sd.INPUT.read_bytes())[dict(parent='parent',spectral='spectrum',
                                    first='negative1',last='negative4')[kind]]
    q=g.merge(*g.endpoints(),cfg['steps'])
    data=json.dumps(dict(steps=cfg['steps'],rows=q.tolist()),separators=(',',':')).encode()
    check(sha256(data).hexdigest()==cfg['digest'],'assignment')
    W[10:,64:N]=q[:,:120]/(2**31)
    b[10:]=q[:,120]/(2**31)
    return dict(w=W,b=b)

def observe(m,h,page):
    head=m.heads['PERC']
    outputs=[]
    for k in range(0,20,4):
        head.weight.copy_(torch.from_numpy(page['w'][k:k+4]))
        head.bias.copy_(torch.from_numpy(page['b'][k:k+4]))
        outputs.append(head(h))
    a=torch.cat(outputs,-1).double().numpy()
    check(np.isfinite(a).all(),'logits')
    return a
def ideal(z,k):
    if k=='parent':
        image=z[:,:64]@(fg.heads.silhouettes()@fg.im.A.T).T
    else:
        w,b=bank.bank('image')
        u=z[:,:64]@w[:,:64].T+b
        scale=A/np.sqrt(A*A+(z[:,:64]**2).sum(1))
        image=(1/(1+np.exp(-u*scale[:,None]))).reshape(-1,10,81).mean(2)
    cfg=json.loads(sd.INPUT.read_bytes())[dict(parent='parent',spectral='spectrum',
                                    first='negative1',last='negative4')[k]]
    q=g.merge(*g.endpoints(),cfg['steps'])
    audio=g.f.quantize(np.column_stack((z[:,64:],np.ones(len(z)))))@q.T
    return np.stack((image.argmax(1),audio.argmax(1)),axis=1)
def pick(y):return y.reshape(len(y),2,10).argmax(2)
def diff(a,b):return np.sum(a!=b,axis=0).tolist()
def grade(p,truth,base):
    good=p==truth
    joint=good.all(1)
    old=(base==truth).all(1)
    return dict(correct=good.sum(0).tolist(),total=len(good),joint=int(joint.sum()),
         both_wrong=int((~good).all(1).sum()),joint_gains=int((joint&~old).sum()),
         joint_losses=int((old&~joint).sum()))

@torch.inference_mode()
def run(base,src,official,size,out):
    sys.path.insert(0,str(src))
    from tools.hcsn.direct_stem_20261227 import consumer,program
    from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients as affine
    check(program.compiler_source_hash()=='5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081','version')
    out.mkdir(mode=0o700)
    start=time.monotonic()
    z,index,sound=inputs(base)
    model,receipt=consumer.load_direct_stem(official/size)
    archive=json.loads((official/size/'manifest.json').read_bytes())
    identity=d.payload(model,archive)
    call=consumer.forward_checked
    rows,cal=branch(model,affine)
    params=dict(model.named_parameters())
    old={k:params[k][:len(v)].numpy().copy() for k,v in rows.items()}
    for k in ('heads.PERC.bias','heads.PERC.weight'):old[k]=params[k].numpy().copy()
    c=np.array(cal['cubic'])
    test=stream(z[:3],c)
    pristine=call(model,test)
    old=save_load(out,'saved',**old)
    child=save_load(out,'child',**rows)
    changes=d.write(model,child)
    first=call(model,test)
    marks={k:int((first['heads'][k]!=v).sum()) for k,v in pristine['heads'].items()}
    d.write(model,old)
    check(d.same(pristine,call(model,test)) and d.payload(model,archive)==identity,'original')
    check(d.write(model,child)==changes and d.same(first,call(model,test)),'reloaded')
    pages={k:save_load(out,'page_'+k,**page(model,k)) for k in ARMS}
    paths={}
    for k,content in [('same',z),('swapAudio',np.column_stack((z[:,:64],np.roll(z[:,64:],1,0)))),
                      ('swapImage',np.column_stack((np.roll(z[:,:64],1,0),z[:,64:])))]:
        seq=stream(content,c)
        h=torch.cat([call(model,b)['hidden'][:,-1].clone() for b in seq.split(40)])
        paths[k]=h
        if k=='same':
            a=call(model,seq[:,:T])
            state=save_load(out,'state',states=torch.stack([torch.stack(pair) for pair in a['state']]).numpy())
            back=[tuple(q) for q in torch.from_numpy(state['states'])]
            paths['restart']=call(model,seq[:,T:],back)['hidden'][:,-1].clone()
            paths['cold']=call(model,seq[:,T:])['hidden'][:,-1].clone()
    check(all(h.isfinite().all() for h in paths.values()),'finite hidden')
    check(torch.all(paths['cold']==paths['cold'][:1]),'cold')
    held=paths['same'][:,:N].double().numpy()
    drift=abs(held-z)
    votes={}
    native={}
    invariant={}
    for k,u in pages.items():
        scores={t:observe(model,h,u) for t,h in paths.items()}
        a={t:pick(y) for t,y in scores.items()}
        votes[k]=a['same']
        invariant[k]=dict(restart=diff(a['same'],a['restart']),
            ideal=diff(a['same'],ideal(z,k)),cold_distinct=np.unique(a['cold'],axis=0).shape[0],
            wrong_image_on_audio_shift=int((a['same'][:,0]!=a['swapAudio'][:,0]).sum()),
            wrong_audio_on_image_shift=int((a['same'][:,1]!=a['swapImage'][:,1]).sum()),
            joint_permutation_diff=diff(np.roll(a['same'],1,0),np.column_stack((
                              a['swapImage'][:,0],a['swapAudio'][:,1]))),
            image_score_shift=float(abs(scores['swapAudio'][:,:10]-scores['same'][:,:10]).max()),
            audio_score_shift=float(abs(scores['swapImage'][:,10:]-scores['same'][:,10:]).max()))
    votes=save_load(out,'predictions',**votes)
    d.write(model,old)
    check(d.payload(model,archive)==identity and d.same(pristine,call(model,test)),'final restoration')
    del model
    m,_=fg.public(base)
    truth=np.column_stack((fg.source(base,m,labels=True)[index],sound))
    grades={k:grade(v,truth,votes['parent']) for k,v in votes.items()}
    check(votes['first'].shape==(120,2),'joint coverage')
    clean=all(not any(q['ideal']+q['restart']+q['joint_permutation_diff']+
            [q['wrong_image_on_audio_shift'],q['wrong_audio_on_image_shift']]) for q in invariant.values())
    utility=all(grades['first']['joint']>grades[k]['joint'] for k in ('parent','spectral'))
    return dict(size=size,assigned=identity,delta=changes,initial_head_changes=marks,calibration=cal,
            payload_restored=True,phase_max_error=float(drift.max()),scores=grades,
            scores_against_spectral=grade(votes['first'],truth,votes['spectral']),checks=invariant,
            profile=receipt['source_profile_id'],parameters=receipt['assigned_scalars'],
            threads=torch.get_num_threads(),torch=torch.__version__,gradient_steps=0,
            program=file_sha(Path(__file__)),votes=file_sha(out/'predictions.npz'),body=file_sha(out/'child.npz'),
            seconds=time.monotonic()-start,passes=bool(clean and utility),faithful=clean,better=utility)
if __name__=='__main__':
    base,src,official,size,out=sys.argv[1:]
    r=run(Path(base).resolve(),Path(src).resolve(),Path(official).resolve(),size,Path(out).resolve())
    print(json.dumps(r,sort_keys=True,indent=2,allow_nan=False))
