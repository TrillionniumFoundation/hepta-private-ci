"""Licensed ROG lab only. Time a single serial service, with real ASR and sealed file receipts."""
from pathlib import Path
from time import perf_counter_ns as now
import os
import json
import sys
import math

from control import STAGES,GAMMA,proceed,calibrate

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
from execute import (np,torch,F,sha,digest,Controller,setup,kernel,pcm,WEIGHTS,read_pair,train_tiles,
                     SETS_V7,order_blocks,visible,unpack_rows,restrict,COST,features_late,event_features,
                     save_files,assess,loss,sparse_decode)


class Clock:
    def __init__(self):
        self.cost={}
        self.start=self.last=now()

    def lap(self,key):
        end=now()
        self.cost[key]=self.cost.get(key,0)+(end-self.last)
        self.last=end

    def done(self):
        self.lap('other')
        assert sum(self.cost.values())==self.last-self.start
        return self.cost


def power_access():
    paths=[k for d in ('/sys/class/powercap','/sys/class/hwmon')
             for k in Path(d).glob('*/*energy*') if k.name=='energy_uj' or k.name.endswith('_input')]
    return dict(meters=len(paths),readable=sum(os.access(p,os.R_OK) for p in paths),joules=None)


def front(src,row,raw):
    # prefix.one_second spectrum from the same physical waveform used by Wav2Vec2.
    f=src/'PACKETS'/row['packet']
    assert digest(f)==row['sha256'] and len(raw)==44100
    with np.load(f,allow_pickle=False) as z:
        cmd=np.eye(4)[int(z['public_tokens'][0])-1]
        video=z['public_video'][:3].astype(float)/255
        image=video[-1]
    x=raw[:43520].astype(float).reshape(32,1360)/32768
    spec=np.fft.rfft(x*np.hanning(1360),n=2048,axis=1)[:,1:]
    bands=np.log1p((np.abs(spec)**2).reshape(32,32,32).mean(2)).flatten()
    return np.concatenate([cmd,bands,image.flatten(),video.flatten(),np.zeros_like(image).flatten()])


def read(net,src,rows,ids,seconds,clock,f=None):
    model,labels,backend,filt=net
    heads=[]
    laws=[]
    for j in ids:
        r=rows[int(j)]
        path=src/'originals'/r['speaker']/(r['stem']+'.mpg')
        assert digest(path)==r['original_video_sha256']
        raw=pcm(path,r,seconds)
        clock.lap('mpeg')
        if f is None:
            heads.append(front(src,r,raw))
            cmd=int(heads[-1][:4].argmax())
        else:
            cmd=int(f[j,:4].argmax())
        prompt=('bin','lay','place','set')[cmd]
        sig=torch.from_numpy(raw.astype('float32')/32768.)
        x=F.conv1d(F.pad(sig[None,None],(17,458)),filt,stride=441)
        x=x.transpose(1,2).reshape(1,-1)[:,:int(seconds*16000)]
        clock.lap('preprocess')
        logits,_=model(x)
        lp=logits[0].double().log_softmax(-1).numpy()
        clock.lap('acoustic')
        if seconds<1.5:
            weights,_=backend.censored_ctc_tree.grid(labels,prompt).run(lp)
        else:
            weights,_=backend.ctc_prefix_events.grid_law(lp,labels,prompt)
        laws.append(np.exp(weights-np.logaddexp.reduce(weights)))
        clock.lap('ctc')
    posterior=torch.from_numpy(np.stack(laws))
    return (torch.from_numpy(np.stack(heads)),posterior) if f is None else posterior


def seal(path,packet):
    body=json.dumps(packet,sort_keys=True,separators=(',',':')).encode()
    receipt=sha(body)
    target=path/'delivered.json'
    with target.open('xb') as file:
        file.write(body)
        file.flush()
        os.fsync(file.fileno())
    fd=os.open(path,os.O_DIRECTORY|os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    assert digest(target)==receipt
    return receipt


def exit_cost(path,env,tag,stage,parent,names,masks,output):
    c=Clock()
    client=env['client']
    hashes,observed=save_files(path,output)
    c.lap('files')
    paid=512*COST[masks]
    if stage==2:
        body=" ".join(f"{names[i]} {masks[i]} {paid[i]} "+" ".join(hashes[i]) for i in range(16))
        parent,result=client.call('D',tag,parent,body)
        assert result==['DONE',str(int(paid.sum()))]
    receipt=seal(path,dict(parent=parent,group=tag,model=env['identity'],stage=stage,ids=names,
                           masks=masks.tolist(),files=hashes,additional_macs=paid.tolist()))
    c.lap('receipt')
    return c.done(),receipt,observed


def revise_text(model,state,idx,m,output):
    saved=[u.clone() for u in output]
    c=model.step(*restrict(state,idx),m)[0]
    tau=(np.log(2)*model.temp[1].tanh()).exp()
    saved[0][idx]=(m.clamp_min(1e-9).log()/tau+.6*model.heads[0](c)).softmax(1)
    return tuple(saved)


def group(env,src,rows,ids,expected,where,budget=None,reserve=None,publish=False):
    pair=env['pair']
    net=env['acoustic']
    client=env['client']
    trace=[]
    files=[]
    parent='-'
    start=now()
    for stage in range(3):
        c=Clock()
        if stage==0:
            f,e=read(net,src,rows,range(16),1.,c)
            names=[sha(v.numpy().tobytes()) for v in f]
            tag=sha((where.name+env['identity']+"".join(names)).encode())
            image=f[:,1028:1796].reshape(-1,3,16,16)
            c.lap('preprocess')
            # The v7 training-only soft quota expects 32 rows. Rust handles this 16-row group.
            z0=pair[0].encode(f)
            state=pair[0].step(z0,torch.zeros_like(z0),torch.zeros_like(z0),e)
            c.lap('encoder')
            output=pair[0].emit(state,image,e,0)
            masks=np.zeros(16,dtype=int)
            c.lap('heads')
        elif stage==1:
            parts=unpack_rows(e,visible(f,e)[:,4:])
            data=" ".join(f'{name} {v}' for name,v in zip(names,parts,strict=True))
            body=f"postq 0 {env['identity']} {env['fit']} {data}"
            parent,action=client.call('B',tag,parent,body)
            assert action[0]=='MID'
            idx=torch.tensor(list(map(int,action[1:9])))
            c.lap('planning')
            m=read(net,src,rows,idx,1.25,c,f)
            output=revise_text(pair[0],state,idx,m,output)
            masks[idx.numpy()]=1
            c.lap('heads')
        else:
            body=' '.join(f'{names[i]} {s}' for i,s in zip(idx.tolist(),unpack_rows(m),strict=True))
            parent,action=client.call('M',tag,parent,body)
            assert action[0]=='LATE'
            jdx=torch.tensor(list(map(int,action[1:5])))
            assert torch.isin(jdx,idx).all()
            c.lap('planning')
            l=read(net,src,rows,jdx,1.5,c,f)
            z=features_late(src,rows,f,e,jdx,l)
            c.lap('preprocess')
            h=event_features(restrict((f,image,e),jdx),z)
            late=unpack_rows(l,h[:,[12,13,14,15,17,18,19]])
            body=' '.join(f'{names[i]} {s}' for i,s in zip(jdx.tolist(),late,strict=True))
            parent,action=client.call('L',tag,parent,body)
            assert action[0]=='EMIT'
            masks=np.array(list(map(int,action[2:])))
            assert int(action[1])==COST[masks].sum()<=776
            assert (masks[jdx.numpy()]&1).all()
            c.lap('planning')
            update=sparse_decode(pair[1],z,restrict(output,jdx),masks[jdx.numpy()])
            output=tuple(u.clone() for u in output)
            for target,replacement in zip(output,update,strict=True):
                target[jdx]=replacement
            c.lap('heads')
        compute=c.done()
        spent=now()-start
        stop=stage==2 or not proceed(reserve,spent,budget,stage)
        result={'compute':compute,'compute_ns':sum(compute.values()),'clock_ns':spent,
                'calls':(16,8,4)[stage]}
        trace.append(result)
        if budget is None or stop or publish:
            # Only replay of the single-delivery baseline excludes prior exits from a deeper path.
            cost,receipt,observed=exit_cost(where/STAGES[stage],env,tag,stage,parent,names,masks,output)
            done=now()-start
            result.update(exit=cost,exit_ns=sum(cost.values()),receipt=receipt,retained_macs=int(COST[masks].sum()*512),
                          executed_macs=int((COST[masks].sum()+4*(stage==2))*512))
            files.append((stage,observed,output))
            if publish:
                result['ready_ns']=done
                stop=stage==2 or not proceed(reserve,done,budget,stage)
        if stop:
            break
    assert torch.equal(expected[ids],f)
    row_files=[src/'PACKETS'/r['packet'] for r in rows]
    truth=[]
    for filename in row_files:
        with np.load(filename,allow_pickle=False) as packet:
            truth.append((packet['target_text']@[4,1],packet['target_audio']/32768,
                        packet['target_image']/255,packet['target_video']/255))
    scored=tuple(torch.from_numpy(np.stack(column)) for column in zip(*truth,strict=True))
    for k,samples,prediction in files:
        realized=assess(samples,row_files)
        moment=loss(prediction,scored)[:,0].mean().item()
        trace[k].update(moment=moment,sampled_moment=math.exp(GAMMA*realized['sampled_loss']),
                        correct=realized['correct'])
    row=dict(stages=trace)
    if budget is not None:
        row['wall_ns']=done
    return row


def run_split(env,key,out,budget=None,reserve=None,publish=False):
    root,folder=env['root'],env['folder']
    sub,_,_,n=SETS_V7[key]
    rows=json.loads((root/sub/'PACKETS.json').read_bytes())['cases']
    if key=='evaluation':
        rows=[r for r in rows if r['split']==key]
    spec=json.loads((folder/'prefix.json').read_bytes())
    saved=folder/(key+'.npy')
    assert digest(saved)==spec[key]['sha256']
    expected=torch.from_numpy(np.load(saved,allow_pickle=False))
    order=order_blocks(rows,expected)
    assert len(rows)==n==len(order.unique())
    log=[]
    for j,ids in enumerate(order.view(-1,16)):
        subset=[rows[i] for i in ids.tolist()]
        result=group(env,root/sub,subset,ids,expected,out/f'{key}-{j}',budget,reserve,publish)
        log.append(result)
        (out/f'record-{key}-{j}.json').write_text(json.dumps(result))
    return log


@torch.inference_mode()
def run(root,folder,binary,out,calibration=None):
    root,folder,binary,out=(p.resolve() for p in (root,folder,binary,out))
    if calibration is not None:
        calibration=calibration.resolve()
    os.chdir(root)
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    os.nice(8)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    seed=19931
    c=Clock()
    net=(*setup(),kernel())
    c.lap('acoustic_load')
    torch.set_default_dtype(torch.float64)
    pair=read_pair(root,folder,seed)
    c.lap('pair_load')
    params,_=train_tiles(root,folder,pair)
    line=' '.join(map(repr,torch.cat([v.flatten() for v in params]).tolist()))
    model=sha((digest(folder/'train'/f'net-{seed}-0.pt')+digest(folder.parent/f'net-{seed}-0.pt')+WEIGHTS).encode())
    c.lap('fit')
    client=Controller(binary,out/'journal')
    env=dict(root=root,folder=folder,pair=pair,acoustic=net,fit=line,client=client,identity=model)
    result=dict(load_ns=c.done(),power=power_access(),torch=str(torch.__version__),model=model)
    if calibration is not None:
        plan=calibrate(json.loads(calibration.read_text())['evaluation'])
        result['plan']=plan
        result['published']=run_split(env,'external',out,plan['deadlines_ns'][4],plan['worst'],True)
        client.close()
        (out/'published.json').write_text(json.dumps(result,allow_nan=False,separators=(',',':')))
        print(sha((out/'published.json').read_bytes()),flush=True)
        return
    for key in ('evaluation','external','replica'):
        result[key]=run_split(env,key,out)
        print(key,len(result[key]),flush=True)
        if key=='evaluation':
            plan=calibrate(result[key])
            result['plan']=plan
    client.close()
    budget=plan['deadlines_ns'][4]
    env['client']=Controller(binary,out/'live-journal')
    live=out/'live'
    live.mkdir()
    result['live']=run_split(env,'external',live,budget,plan['worst'])
    env['client'].close()
    (out/'traces.json').write_text(json.dumps(result,allow_nan=False,separators=(',',':')))
    print(sha((out/'traces.json').read_bytes()),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    run(*map(Path,sys.argv[1:]))
