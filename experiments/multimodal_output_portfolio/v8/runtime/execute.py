"""Three-clock GRID lab run. Use only on the licensed machine, with a new output directory."""
import os
from decimal import Decimal,localcontext
import json
import sys
from pathlib import Path
from time import perf_counter as clock
import argparse
from wire import Controller,sha

V7=Path(__file__).resolve().parents[2]/'v7'
sys.path.insert(0,str(V7))
from asr.replay_asr import setup,pcm,kernel,WEIGHTS
from prefix import SETS_V7
from joint import np,torch,F,loss,summarize,digest
from feedback import rank,mid
from portfolio import entropy,public_order,read_pair,targets,first,reveal,estimate,visible,SEEDS
from tile_policy import event_features,restrict,sparse_decode,train_tiles,QUOTA,COST,optimize
from deliver import pack,unpack,assess


def exact_order(laws):
    with localcontext() as ctx:
        ctx.prec=78
        def score(v):
            return -sum((Decimal.from_float(z)*Decimal.from_float(max(z,1e-30)).ln() for z in v),Decimal(0))
        return [sorted(range(8),key=lambda i:-score(row[i]))[:4] for row in laws.reshape(-1,8,16).tolist()]


def unpack_rows(law,extras=None):
    values=law if extras is None else torch.column_stack((law,extras))
    return [" ".join(map(repr,row)) for row in values.tolist()]


def audio_reader(model,root,rows,f,idx,seconds):
    net,labels,backend,filt=model
    results=[]
    for j in idx:
        r=rows[int(j)]
        source=root/'originals'/r['speaker']/(r['stem']+'.mpg')
        assert digest(source)==r['original_video_sha256']
        cmd=('bin','lay','place','set')[int(f[j,:4].argmax())]
        raw=pcm(source,r,seconds)
        sig=torch.from_numpy(raw.astype('float32')/32768.)
        x=F.conv1d(F.pad(sig[None,None],(17,458)),filt,stride=441)
        x=x.transpose(1,2).reshape(1,-1)[:,:int(seconds*16000)]
        logits,_=net(x)
        lp=logits[0].double().log_softmax(-1).numpy()
        if seconds<1.5:
            m,_=backend.censored_ctc_tree.grid(labels,cmd).run(lp)
        else:
            m,_=backend.ctc_prefix_events.grid_law(lp,labels,cmd)
        results.append(np.exp(m-np.logaddexp.reduce(m)))
    return torch.from_numpy(np.stack(results))


def features_late(root,rows,f,e,jdx,l):
    data=[]
    for j in jdx.tolist():
        r=rows[j]
        src=root/'PACKETS'/r['packet']
        assert digest(src)==r['sha256']
        with np.load(src,allow_pickle=False) as z:
            im=z['public_image']/255
            feat=np.concatenate((f[j,:4].numpy(),z['public_audio'].flatten(),im.flatten(),
                                 (z['public_video']/255).flatten()))
            data.append((feat,im))
    g,u=(torch.from_numpy(np.stack(a)) for a in zip(*data))
    return g,u,e[jdx],l


def decode(pair,x,m,z,idx,jdx,masks):
    f,im,e=x
    state,_=pair[0].init(f,e)
    o=pair[0].emit(state,im,e,0)
    done=~torch.isin(idx,jdx)
    keep=idx[done]
    latest=m[done]
    assert len(keep)==len(jdx)
    c=pair[0].step(*restrict(state,keep),latest)[0]
    tau=(np.log(2)*pair[0].temp[1].tanh()).exp()
    o[0][keep]=(latest.clamp_min(1e-9).log()/tau+.6*pair[0].heads[0](c)).softmax(1)
    update=sparse_decode(pair[1],z,restrict(o,jdx),masks)
    for target,value in zip(o,update,strict=True):
        target[jdx]=value
    return o


def save_files(directory,output):
    t,a,i,v=output
    draw=torch.Generator().manual_seed(723617+len(t))
    codes=torch.multinomial(t,1,generator=draw)[:,0].tolist()
    audio=(a*32768).round().clamp(-32768,32767).numpy().astype('<i2')
    pixels=lambda x:(255*x).round().byte().movedim(-3,-1).numpy()
    observed=[]
    hashes=[]
    for j,payload in enumerate(zip(codes,audio,pixels(i),pixels(v),strict=True)):
        where=directory/str(j)
        hashes.append(pack(where,payload))
        rec=unpack(where)
        assert all(np.array_equal(a,b) for a,b in zip(payload,rec,strict=True))
        observed.append(rec)
    return hashes,observed


def order_blocks(rows,f):
    people=np.array([r['speaker'] for r in rows])
    order=[]
    for sp in sorted(set(people)):
        v=torch.tensor(np.where(people==sp)[0])
        assert len(v)%16==0
        order.extend(v[public_order(f[v],True)].tolist())
    return torch.tensor(order)


def run_split(root,folder,key,pair,params,out,acoustic,client,policy,eps,seed):
    t0=clock()
    sub,_,_,n=SETS_V7[key]
    rows=json.loads((root/sub/'PACKETS.json').read_bytes())['cases']
    if key=='evaluation':
        rows=[r for r in rows if r['split']==key]
    assert len(rows)==n
    file=folder/(key+'.npy')
    assert digest(file)==json.loads((folder/'prefix.json').read_bytes())[key]['sha256']
    f=torch.from_numpy(np.load(file,allow_pickle=False))
    im=f[:,1028:1796].reshape(-1,3,16,16)
    o=order_blocks(rows,f)
    names=[sha(row.numpy().tobytes()) for row in f]
    groups=list(o.view(-1,16))
    model=sha((digest(folder/'train'/f'net-{seed}-0.pt')+
               digest(folder.parent/f'net-{seed}-0.pt')+WEIGHTS).encode())
    sid=[sha((out.name+key+model+"".join(names[i] for i in ids)).encode()) for ids in groups]
    fit=" ".join(map(repr,torch.cat([v.flatten() for v in params]).tolist()))
    parent=['-']*len(groups)
    def decide(stage,body_fn):
        choices=[]
        for j,ids in enumerate(groups):
            parent[j],res=client.call(stage,sid[j],parent[j],body_fn(j,ids))
            choices.append(res)
        return choices

    times=[]
    def read(idx,sec):
        t=clock()
        if acoustic:
            value=audio_reader(acoustic,root/sub,rows,f,idx,sec)
        elif sec==1.:
            value=first(root,folder,key)[2]
        elif sec==1.25:
            value=mid(root,key,idx.tolist())
        else:
            value=reveal(root,key,idx.tolist())[3]
        times.append(round(clock()-t,6))
        return value

    e=read(torch.arange(n),1.)
    x=(f,im,e)
    first_data=unpack_rows(e,visible(f,e)[:,4:])
    ans=decide('B',lambda j,ids:f'{policy} {eps} {model} {fit} '+
        ' '.join(f'{names[i]} {first_data[i]}' for i in ids))
    assert all(a[0]=='MID' for a in ans)
    p1=torch.tensor([list(map(int,a[1:9])) for a in ans])
    idx=torch.cat([v[k] for v,k in zip(groups,p1,strict=True)])
    assert len(idx)==len(idx.unique())==n//2
    a1=np.array([int(a[-1]) for a in ans])
    m=read(idx,1.25)
    mids=dict(zip(idx.tolist(),unpack_rows(m),strict=True))
    ans=decide('M',lambda j,ids:' '.join(f'{names[i]} {mids[i]}' for i in ids[p1[j]].tolist()))
    assert all(a[0]=='LATE' for a in ans)
    p2=torch.tensor([list(map(int,a[1:5])) for a in ans])
    jdx=torch.cat([v[k] for v,k in zip(groups,p2,strict=True)])
    assert len(jdx)==len(jdx.unique())==n//4 and torch.isin(jdx,idx).all()
    a2=np.array([int(a[-1]) for a in ans])
    # Restart at a durable boundary, pinned to the previous response.
    client.close()
    client.start()
    for j,r in enumerate(ans):
        assert client.resume(sid[j],parent[j])==r
    l=read(jdx,1.5)
    z=features_late(root/sub,rows,f,e,jdx,l)
    h=event_features(restrict(x,jdx),z)
    late=dict(zip(jdx.tolist(),unpack_rows(l,h[:,[12,13,14,15,17,18,19]]),strict=True))
    ans=decide('L',lambda j,ids:' '.join(f'{names[i]} {late[i]}' for i in ids[p2[j]].tolist()))
    assert all(a[0]=='EMIT' for a in ans)
    all_masks=np.zeros(n,dtype=int)
    all_masks[o.numpy()]=np.array([list(map(int,a[2:])) for a in ans]).flatten()
    masks=all_masks[jdx.numpy()]
    assert np.all(masks&1) and np.count_nonzero(all_masks)==n//2
    assert np.array_equal(all_masks[idx[~torch.isin(idx,jdx)].numpy()],np.ones(n//4,dtype=int))
    used=COST[all_masks[o.numpy()]].reshape(-1,16).sum(1)
    assert np.all(used<=776) and used.tolist()==[int(a[1]) for a in ans]
    t1=clock()
    output=decode(pair,x,m,z,idx,jdx,masks)
    t2=clock()
    hashes,observed=save_files(out/key,output)
    t3=clock()
    def receipt(j,ids):
        return " ".join(f"{names[i]} {all_masks[i]} {512*COST[all_masks[i]]} "+" ".join(hashes[i])
                        for i in ids.tolist())
    ans=decide('D',receipt)
    assert all(a==['DONE',str(int(v)*512)] for a,v in zip(ans,used,strict=True))
    t4=clock()
    # Cross-check independently after all outputs are fixed and acknowledged.
    buy=rank(1-e[o].max(1).values,torch.ones(n,dtype=torch.bool),8)
    actual=torch.isin(o,idx)
    score=entropy(e[o])
    if policy.startswith('post'):
        score[actual]=entropy(m)
    cont=rank(score,actual,4)
    dec=exact_order(m if policy.startswith('post') else e[idx])
    oracle=torch.cat([a[b] for a,b in zip(idx.reshape(-1,8),dec,strict=True)])
    changes=int((~torch.isin(oracle,jdx)).sum())*2
    g=estimate(params,h).numpy()
    g[:,::2]=-(1+32*np.abs(g).max())
    expected=np.concatenate([optimize(part,4*QUOTA) for part in g.reshape(-1,4,16)])
    assert np.array_equal(expected,masks)
    scores=loss(output,targets(root,key))
    files=[root/sub/'PACKETS'/r['packet'] for r in rows]
    answer=dict(n=n,observations=[n,n//2,n//4],files=4*n,
      ambiguous1=int((a1>0).sum()),ambiguous2=int((a2>0).sum()),
      first_changes=int((buy!=actual).sum()),second_changes=int((cont!=torch.isin(o,jdx)).sum()),
      mask_changes=int((expected!=masks).sum()),mask_counts=np.bincount(masks,minlength=16).tolist(),
      peak_macs=int(max(used))*512,total_macs=int(sum(used))*512,
      final_chain_sha256=sha("".join(parent).encode()),
      bundle_sha256=sha("".join("".join(a) for a in hashes).encode()),
      expected=summarize(scores),actual=assess(observed,files),
      observations_sec=times,decision_plus_inputs_sec=round(t1-t0-sum(times),6),
      decode_sec=round(t2-t1,6),file_sec=round(t3-t2,6),ack_sec=round(t4-t3,6),
      wall_sec=round(t4-t0,6))
    answer['decimal_changes']=changes
    policy=policy.removesuffix('q')
    ref=json.loads((V7/'results'/f'hybrid_{policy}.json').read_text())[key] if acoustic else (
        json.loads((V7/'results'/'hybrid_replay.json').read_text())[str(seed)][key][policy])
    answer['expected_minus_v7']=round(answer['expected'][0]-ref['expected'][0],10)
    answer['same_v7_counts']=answer['mask_counts']==ref['masks']
    if acoustic:
        answer['same_v7_bundle']=answer['bundle_sha256']==ref['sha256']
    return answer


@torch.inference_mode()
def run(root,folder,binary,out,source,policy,eps,seed):
    root,folder,binary,out=(p.resolve() for p in (root,folder,binary,out))
    out.mkdir(mode=0o700,exist_ok=False)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    acoustic=None
    if source=='audio':
        os.chdir(root)
        acoustic=(*setup(),kernel())
    torch.set_default_dtype(torch.float64)
    pair=read_pair(root,folder,seed)
    params,_=train_tiles(root,folder,pair)
    client=Controller(binary,out/'journal')
    report=dict(source=source,policy=policy,epsilon=eps,seed=seed,torch=str(torch.__version__),splits={})
    for key in ('evaluation','external','replica'):
        result=run_split(root,folder,key,pair,params,out,acoustic,client,policy,eps,seed)
        report['splits'][key]=result
        print(key,result['observations'],result['wall_sec'],flush=True)
    client.close()
    report['request_ms']={k:[len(v), float(np.mean(v)),float(np.quantile(v,.95))]
                          for k,v in client.elapsed.items()}
    report['journal_bytes']=sum(p.stat().st_size for p in (out/'journal').iterdir())
    (out/'result.json').write_text(json.dumps(report))
    print(json.dumps(report,separators=(',',':')),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    p=argparse.ArgumentParser()
    for arg in ('root','folder','binary','out'):
        p.add_argument(arg,type=Path)
    p.add_argument('source',choices=['audio','bank'])
    p.add_argument('policy',choices=['pre','post','preq','postq'])
    p.add_argument('eps',type=float)
    p.add_argument('seed',type=int,choices=SEEDS)
    run(**vars(p.parse_args()))
