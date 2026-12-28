"""Rerun a single three-clock policy from MPEG, reading the ASR bank only after emission."""
import os
if 'kernel' not in globals():
    from asr.replay_asr import setup, pcm, kernel, clock, sha
    from feedback import rank, mid
    from portfolio import (torch,np,Path,json,sys,entropy,read_pair,public_order,
                           first,reveal,loss,summarize,targets,SEEDS)
    from prefix import SETS_V7
    from deliver import pack,unpack,assess
    from joint import hashlib,F
    from hybrid import continue_sparse, train_tiles


@torch.inference_mode()
def run_live(root,folder,name,policy="locked"):
    assert policy in ("locked","pre","post")
    root,folder=root.resolve(),folder.resolve()
    os.chdir(root)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    net,labels,backend=setup()
    filt=kernel()
    torch.set_default_dtype(torch.float64)
    out=folder/name
    out.mkdir(exist_ok=False)
    pair=read_pair(root,folder,SEEDS[0])
    model=pair[0]
    if policy!="locked":
        params,_=train_tiles(root,folder,pair)
    report={}
    for key in ('evaluation','external','replica'):
        sub,_,_,n=SETS_V7[key]
        rows=json.loads((root/sub/'PACKETS.json').read_bytes())['cases']
        if key=='evaluation':
            rows=[r for r in rows if r['split']==key]
        assert len(rows)==n
        file=folder/(key+'.npy')
        assert sha(file)==json.loads((folder/'prefix.json').read_bytes())[key]['sha256']
        f=torch.from_numpy(np.load(file,allow_pickle=False))
        people=np.array([r['speaker'] for r in rows])
        order=[]
        for sp in sorted(set(people)):
            ids=torch.tensor(np.where(people==sp)[0])
            order.extend(ids[public_order(f[ids],True)].tolist())
        o=torch.tensor(order)
        timing=[]
        def recognize(indices,t):
            started=clock()
            laws=[]
            for j in indices:
                r=rows[int(j)]
                src=root/sub/'originals'/r['speaker']/(r['stem']+'.mpg')
                assert sha(src)==r['original_video_sha256']
                cmd=('bin','lay','place','set')[int(f[j,:4].argmax())]
                raw=pcm(src,r,t)
                a=torch.from_numpy(raw.astype('float32')/32768.)
                inp=F.conv1d(F.pad(a[None,None],(17,458)),filt,stride=441)
                inp=inp.transpose(1,2).reshape(1,-1)[:,:int(t*16000)]
                logits,_=net(inp)
                lp=logits[0].double().log_softmax(-1).numpy()
                if t<1.5:
                    masses,_=backend.censored_ctc_tree.grid(labels,cmd).run(lp)
                else:
                    masses,_=backend.ctc_prefix_events.grid_law(lp,labels,cmd)
                laws.append(np.exp(masses-np.logaddexp.reduce(masses)))
            timing.append([t,len(indices),round(clock()-started,4)])
            print(key,t,len(indices),flush=True)
            return torch.from_numpy(np.stack(laws))
        e=recognize(range(n),1.)
        buy=rank(1-e[o].max(1).values,torch.ones(n,dtype=torch.bool),8)
        idx=o[buy]
        fixed=rank(entropy(e[o]),buy,4)
        m=recognize(idx,1.25)
        signal=torch.zeros(n)
        signal[buy]=entropy(m)
        cont=fixed if policy=="pre" else rank(signal,buy,4)
        jdx=o[cont]
        l=recognize(jdx,1.5)
        assert len(idx)==2*len(jdx)==n//2
        latest=e.clone()
        latest[idx]=m
        latest[jdx]=l
        im=f[:,1028:1796].reshape(-1,3,16,16)
        account={}
        if policy=="locked":
            state,_=model.init(f,e)
            t,a,i,v=model.emit(state,im,e,0)
            t[idx]=model.emit(tuple(q[idx] for q in state),im[idx],latest[idx],1)[0]
        else:
            (t,a,i,v),account=continue_sparse(pair,params,root,sub,rows,(f,im,e),idx,jdx,m,l)
        gen=torch.Generator().manual_seed(723617+n)
        draw=torch.multinomial(t,1,generator=gen)[:,0].tolist()
        audio=(a*32768).round().clamp(-32768,32767).numpy().astype('<i2')
        pixels=lambda x:(255*x).round().byte().movedim(-3,-1).numpy()
        digest_all=hashlib.sha256()
        observed=[]
        for j,payload in enumerate(zip(draw,audio,pixels(i),pixels(v),strict=True)):
            path=out/key/str(j)
            h=pack(path,payload)
            digest_all.update(''.join(h).encode())
            rec=unpack(path)
            assert all(np.array_equal(x,y) for x,y in zip(payload,rec,strict=True))
            observed.append(rec)
        # Access archived probabilities and task outcomes only after content is fixed.
        ref=first(root,folder,key)[2]
        refm=mid(root,key,idx.tolist())
        refl=reveal(root,key,jdx.tolist())[3]
        cached=rank(1-ref[o].max(1).values,torch.ones(n,dtype=torch.bool),8)
        refsig=torch.zeros(n)
        refsig[cached]=entropy(mid(root,key,o[cached].tolist()))
        reference=rank(entropy(ref[o]) if policy=="pre" else refsig,cached,4)
        lossvec=loss((t,a,i,v),targets(root,key))
        report[key]=dict(**account,stages=timing,files=len(observed)*4,sha256=digest_all.hexdigest(),
          max_abs=[float((x-y).abs().max()) for x,y in ((e,ref),(m,refm),(l,refl))],
          choice_changes=[int((a!=b).sum()) for a,b in ((buy,cached),(cont,reference))],
          expected=summarize(lossvec),
          actual=assess(observed,[root/sub/'PACKETS'/r['packet'] for r in rows]))
    (out/'results.json').write_text(json.dumps(report))
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    run_live(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:])
