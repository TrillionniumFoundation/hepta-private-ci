"""Test causal separation with disjoint bit clocks. The first answer is read before audio."""
import os,sys,time,json,math,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import joint_stem as joint
from joint_stem import (np,torch,d,fg,bank,g,check,N,T,STEP,CENTER,OFF,A,SITES,ARMS,
                        save_load,inputs,ideal,pick,diff,grade,file_sha)
CODES=np.array([[1 if (i>>j)&1 else -1 for j in range(3)] for i in range(8)],dtype=float)
def stream(z,cal):
    seq=np.zeros((len(z),18,32))
    for c,lo,hi,width,col,start,clk in [('v',0,64,8,0,0,23),('a',64,184,15,8,9,26)]:
        q=seq[:,start:start+8]
        u=z[:,lo:hi].reshape(-1,8,width)*.5
        u-=u**3*np.array(cal[c]['cubic'])[None,:,None]
        r=(u*u).sum(-1)
        check(r.max()<=1,'domain')
        q[:,:,col:col+width]=u
        q[:,:,clk:clk+3]=CODES
        q[:,:,29]=1.
        q[:,:,30]=np.sqrt(1-r)
        check(abs((q*q).sum(-1)-5).max()<1e-11,'RMS compensation')
    check(not seq[:,8].any() and not seq[:,17].any() and not seq[:,:,31].any(),'blank')
    return torch.from_numpy(seq.astype('<f4'))

def slopes(m,affine,is_audio):
    cfg=m.config
    def value(i,u):
        y=CENTER+OFF*(3-CODES@CODES[i])
        y[i]-=u
        y=np.r_[y,CENTER]
        if is_audio:y=np.r_[np.full(8,CENTER+3*OFF),CENTER,y]
        y=torch.from_numpy(y)
        q=affine(.825-y,torch.zeros_like(y),cfg.dt_min,cfg.dt_max)
        b,r=cfg.initial_boundary,cfg.initial_ready
        for j in range(len(y)):
            b,r=q['db'][j]*b+q['g'][j]*r+q['rb'][j],q['da'][j]*r+q['ra'][j]
        return float(b)
    h=1e-5
    gain=np.array([(value(t,h)-value(t,-h))*STEP/h for t in range(T)])
    check(abs(gain).min()>1e-5,'duration')
    a=.25
    cubic=(np.array([value(t,STEP*a)-value(t,-STEP*a) for t in range(T)])/gain-a)/a**3
    return dict(gain=gain.tolist(),cubic=cubic.tolist())

def branch(m,affine):
    rows,orig=joint.branch(m,affine)
    width=m.config.width
    proj=np.zeros((width,32))
    proj[:32]=np.eye(32)*(math.sqrt(width)/8)
    lift=(64/width)*math.sqrt(5/64+m.config.rms_eps)*proj.T
    cal=dict(v=slopes(m,affine,False),a=slopes(m,affine,True),boundary=orig['boundary'])
    for i in range(N):
        if i<64:
            t,k=divmod(i,8)
            name='v';clk=23
        else:
            t,k=divmod(i-64,15)
            k+=8
            name='a';clk=26
        gain=cal[name]['gain'][t]
        for j,sgn in enumerate((1,-1)):
            row=2*i+j
            w=OFF*(CODES[t]@lift[clk:clk+3]-3*lift[29])+sgn*STEP*lift[k]
            rows['blocks.0.drive.weight'][row]=w
            rows['blocks.0.out.weight'][i,row]=sgn/(3*gain*.5*m.blocks[0].residual_scale)
    return rows,cal
def read(h):
    return torch.cat((h[:,8,:64],h[:,17,64:N],h[:,8,N:]),dim=1)
def prefix(call,m,seq,out):
    # Checkpoint the first field and every physical recurrent state, then resume the second half.
    a=call(m,seq[:,:9])
    # Save and reopen once per shard. Keep the inference batch and its ordering fixed.
    states=torch.stack([torch.stack(p) for p in a['state']])
    loaded=torch.empty_like(states)
    image=torch.empty_like(a['hidden'][:,8])
    for start in range(0,len(seq),8):
        part=slice(start,start+8)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            saved=save_load(Path(tmp),'boundary',states=states[:,:,part,:].numpy(),
                            first=a['hidden'][part,8].numpy())
            loaded[:,:,part,:]=torch.from_numpy(saved['states'])
            image[part]=torch.from_numpy(saved['first'])
    check(torch.equal(states,loaded) and torch.equal(image,a['hidden'][:,8]),'shard roundtrip')
    initial=[tuple(row) for row in loaded]
    audio=call(m,seq[:,9:],initial)['hidden'][:,-1]
    return torch.cat((image[:,:64],audio[:,64:N],image[:,N:]),dim=1)
def measure_interference(scores):
    return dict(visual_bits=int(np.sum(scores['same'][:,:10].view('u8')!=
                         scores['swapAudio'][:,:10].view('u8'))),
                auditory_bits=int(np.sum(scores['same'][:,10:].view('u8')!=
                           scores['swapImage'][:,10:].view('u8'))))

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
    c=cal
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
    pages={k:save_load(out,'page_'+k,**joint.page(model,k)) for k in ARMS}
    paths={}
    for k,content in [('same',z),('swapAudio',np.column_stack((z[:,:64],np.roll(z[:,64:],1,0)))),
                      ('swapImage',np.column_stack((np.roll(z[:,:64],1,0),z[:,64:])))]:
        seq=stream(content,c)
        h=torch.cat([read(call(model,b)['hidden']) for b in seq.split(40)])
        paths[k]=h
        if k=='same':
            paths['restart']=prefix(call,model,seq,out)
            paths['cold']=call(model,seq[:,-1:])['hidden'][:,-1].clone()
    check(all(h.isfinite().all() for h in paths.values()),'finite hidden')
    check(torch.all(paths['cold']==paths['cold'][:1]),'cold')
    held=paths['same'][:,:N].double().numpy()
    drift=abs(held-z)
    votes={}
    native={}
    invariant={}
    for k,u in pages.items():
        scores={t:joint.observe(model,h,u) for t,h in paths.items()}
        a={t:pick(y) for t,y in scores.items()}
        votes[k]=a['same']
        invariant[k]=dict(**measure_interference(scores),restart=diff(a['same'],a['restart']),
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
    clean=all(not (q['auditory_bits']+q['visual_bits']) and not any(q['ideal']+q['restart']+q['joint_permutation_diff']+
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
