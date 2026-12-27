"""Realize exact batch quotas and verify four serialized files per request.
The replay adapter looks up precomputed acoustic laws only on purchased rows.
"""
if 'Process' not in globals():
    from joint import (torch, np, F, Image, compile_quota, json, sys, wave, math,
                       digest, hashlib, Path, random, SEEDS, GAMMA, loss)
    from split_control import load_fixed, route, top, N
from PIL import ImageSequence


def public(root,split):
    part,ref=('EIGHT_SPEAKERS','ASR_EXTERNAL_128') if split=='external' else ('REPLICA_256_PACKETS','REPLICA_256_FULL')
    items=json.loads((root/part/'PACKETS.json').read_bytes())['cases']
    early=json.loads((root/f'CENSORED_CTC_{split.upper()}_V1'/'PUBLIC.json').read_bytes())
    rows,files=[],[]
    for r,c in zip(items,early,strict=True):
        f=root/part/'PACKETS'/r['packet']
        assert digest(f)==r['sha256']==c['packet']
        files.append(f)
        with np.load(f,allow_pickle=False) as z:
            rows.append([z['public_tokens'][0]-1,z['public_audio'],z['public_image']/255,
                         z['public_video']/255,c['clocks']['1.0']['law']])
    tok,a,im,v,e=[torch.from_numpy(np.stack(c)) for c in zip(*rows)]
    feat=torch.cat((F.one_hot(tok.long(),4),a.flatten(1),im.flatten(1),v.flatten(1)),1).double()
    return feat,im,e,items,files,ref


def quota(w,rng):
    result=[]
    for x in w.split(N):
        plan=compile_quota(x.tolist(),N//2)
        plan.verify()
        result.extend(plan.sample(rng))
    return result


def pack(folder,outputs):
    folder.mkdir(parents=True,exist_ok=False)
    t,a,i,v=outputs
    (folder/'text.txt').write_text(f'action={t//4};sound={t%4}\n',encoding='ascii')
    with wave.open(str(folder/'audio.wav'),'wb') as f:
        f.setparams((1,2,2048,0,'NONE','not compressed'))
        f.writeframes(a.tobytes())
    Image.fromarray(i).save(folder/'image.png')
    frames=[Image.fromarray(x) for x in v]
    frames[0].save(folder/'video.apng',format='PNG',save_all=True,
                   append_images=frames[1:],duration=120,loop=0)
    return [digest(folder/k) for k in ('text.txt','audio.wav','image.png','video.apng')]


def unpack(folder):
    acts=(folder/'text.txt').read_text().strip().split(';')
    t=4*int(acts[0].split('=')[1])+int(acts[1].split('=')[1])
    with wave.open(str(folder/'audio.wav'),'rb') as f:
        assert (f.getframerate(),f.getnchannels(),f.getnframes())==(2048,1,1024)
        a=np.frombuffer(f.readframes(1024),dtype='<i2')
    with Image.open(folder/'image.png') as f:
        i=np.array(f)
    with Image.open(folder/'video.apng') as f:
        v=np.stack([np.asarray(fr.convert('RGB')) for fr in ImageSequence.Iterator(f)])
    return t,a,i,v


def materialize(path,model,inputs,root,plan):
    feat,im,e,items,files,ref=inputs
    late={(r['speaker'],r['stem']):r for r in json.loads((root/ref/'ASR.json').read_bytes())['rows']}
    indices=[j for j,take in enumerate(plan) if take]
    assert len(indices)==len(e)//2
    p=torch.tensor([late[items[j]['speaker'],items[j]['stem']]['joint_law'] for j in indices])
    state,_=model.init(feat,e)
    probs,a,i,v=model.emit(state,im,e,0)
    new,_,_,_=model.emit(tuple(t[indices] for t in state),im[indices],p,1)
    probs[indices]=new
    # Common innovations pair the policies. Only one text pair is delivered.
    draw=torch.Generator().manual_seed(723617+len(items))
    t=torch.multinomial(probs,1,generator=draw)[:,0]
    pcm=(a*32768).round().clamp(-32768,32767).numpy().astype('<i2')
    pixels=lambda x:(255*x).round().byte().movedim(-3,-1).numpy()
    packets=list(zip(t.tolist(),pcm,pixels(i),pixels(v),strict=True))
    summary=hashlib.sha256()
    media=hashlib.sha256()
    for j,pkt in enumerate(packets):
        h=pack(path/str(j),pkt)
        summary.update(''.join(h).encode())
        media.update(''.join(h[1:]).encode())
    observed=[]
    for j,pkt in enumerate(packets):
        record=unpack(path/str(j))
        assert all(np.array_equal(x,y) for x,y in zip(pkt,record,strict=True))
        observed.append(record)
    return observed,summary.hexdigest(),media.hexdigest()


def assess(packets,files):
    out=[]
    for (t,a,i,v),f in zip(packets,files,strict=True):
        with np.load(f,allow_pickle=False) as z:
            label=int(z['target_text']@[4,1])
            da=(a.astype(float)-z['target_audio'])/32768
            di=(i.astype(float).transpose(2,0,1)-z['target_image'])/255
            dv=(v.astype(float).transpose(0,3,1,2)-z['target_video'])/255
        penalties=np.array([np.mean(d*d) for d in (da,di,dv,di-dv[0])])
        total=float(t!=label)+penalties@[2.,30.,30.,10.]
        out.append([math.exp(GAMMA*total),int(t==label),*penalties])
    values=np.array(out)
    return dict(sampled_loss=math.log(values[:,0].mean())/GAMMA,correct=int(values[:,1].sum()),
                rmse=np.sqrt(values[:,2:].mean(0)).tolist())


@torch.no_grad()
def delivery(root,folder):
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    saved=folder/'delivery'
    saved.mkdir(exist_ok=False)
    seed=SEEDS[0]
    model=load_fixed(folder,json.loads((folder/'results.json').read_bytes()),seed)
    control=folder/'control'/f'control-{seed}.pt'
    assert digest(control)==json.loads((control.parent/'results.json').read_bytes())['artifacts'][str(seed)]
    params=torch.load(control,weights_only=True,map_location='cpu')
    batch={split:public(root,split) for split in ('external','replica')}
    plans={}
    for split,(feat,im,e,*_) in batch.items():
        ent=-(e*e.clamp_min(1e-30).log()).sum(1)
        rng=lambda: random.Random(354901+len(e))
        plans[split]=dict(learned=quota(route(model,params,feat,e),rng()),
                          uniform=quota(torch.full_like(ent,.5),rng()),
                          entropy=top(ent).int().tolist())
        for plan in plans[split].values():
            assert all(sum(plan[j:j+N])==N//2 for j in range(0,len(e),N))
    (saved/'plan.json').write_text(json.dumps(plans))
    report=dict(plan_sha256=digest(saved/'plan.json'),training_seed=seed,fields=['audio','image','video','image_frame_difference'])
    for split,inputs in batch.items():
        outputs={k:materialize(saved/split/k,model,inputs,root,v) for k,v in plans[split].items()}
        assert len({media for obs,sha,media in outputs.values()})==1
        report[split]={k:dict(files=4*len(obs),media_sha256=media,bundle_sha256=sha,early=len(obs),
                              late=len(obs)//2,**assess(obs,inputs[4])) for k,(obs,sha,media) in outputs.items()}
    (saved/'results.json').write_text(json.dumps(report))
    print(json.dumps(report,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    delivery(*map(Path,sys.argv[1:]))
