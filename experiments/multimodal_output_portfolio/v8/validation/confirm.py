"""Frozen independent comparison. Score only after all deliveries are sealed."""
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'v7'))
from portfolio import (SEEDS,configure,read_pair,entropy,visible,estimate,public_order,loss,summarize)
from feedback import train_gains,rank
from hybrid import train_tiles,continue_sparse
from deliver import pack,unpack,assess
from acquire import SPEAKERS,digest,freeze,render

ARMS=('pre','pre_max','pre_ridge','post')
FILES=('text.txt','audio.wav','image.png','video.apng')
PRIOR='8c8834e147f353a74d18258e40a75e4252f2f961'


def raw(f):
    return json.loads(f.read_bytes())


def frozen_model(grid,models,seed):
    # Require exact v7 state hashes, in addition to read_pair's local binding.
    results=Path(__file__).resolve().parents[2]/'v7'/'results'
    if not results.is_dir():
        results=Path('v7/results')
    assert raw(models/'train'/'results.json')['training'][str(seed)+'-fixed']==raw(results/'prefix_train.json')['training'][str(seed)+'-fixed']
    assert raw(models.parent/'results.json')['training'][str(seed)+'-fixed']==raw(results/'joint.json')['training'][str(seed)+'-fixed']
    pair=read_pair(grid,models,seed)
    return pair,train_tiles(grid,models,pair)[0],train_gains(grid,models,pair[0])[0]


def schedules(f,e,pre,observe):
    o=public_order(f,True)
    p=e[o]
    u=1-p.max(1).values
    initial=rank(u,torch.ones(32,dtype=torch.bool),8)
    idx=o[initial]
    locked={'pre':rank(entropy(p),initial,4),'pre_max':rank(u,initial,4),
            'pre_ridge':rank(estimate(pre,visible(f[o],p)),initial,4)}
    mid=observe(idx)
    z=torch.zeros(32)
    z[initial]=entropy(mid)
    locked['post']=rank(z,initial,4)
    assert all(not (v&~initial).any() and (v.view(2,16).sum(1)==4).all() for v in locked.values())
    return idx,mid,{a:o[v] for a,v in locked.items()}


def draw_once(out,seed):
    t,a,i,v=out
    ids=torch.multinomial(t,1,generator=torch.Generator().manual_seed(seed))[:,0]
    audio=(a*32768).round().clamp(-32768,32767).numpy().astype('<i2')
    pixels=lambda x:(255*x).round().byte().movedim(-3,-1).numpy()
    return list(zip(ids.tolist(),audio,pixels(i),pixels(v),strict=True))


def archive(path,out,index):
    h=hashlib.sha256()
    for j,pkt in enumerate(draw_once(out,723617+32+index)):
        folder=path/str(j)
        if not folder.exists():
            hashes=pack(folder,pkt)
        else:
            hashes=[digest((folder/f).read_bytes()) for f in FILES]
        h.update(''.join(hashes).encode())
        assert all(np.array_equal(a,b) for a,b in zip(pkt,unpack(folder),strict=True))
    return h.hexdigest()


def emit(grid,models,folder,out):
    context={s:frozen_model(grid,models,s) for s in SEEDS}
    # Only publisher/source identities are compared with historical samples.
    old=set()
    for sub in ('.','EIGHT_SPEAKERS','REPLICA_256_PACKETS'):
        old.update(r['original_video_sha256'] for r in raw(grid/sub/'PACKETS.json')['cases'])
    new=raw(folder/'cohort.json')
    assert len(old)==576 and len(new)==len({r['original_video_sha256'] for r in new})==416
    assert not old.intersection(r['original_video_sha256'] for r in new)
    ledger={}
    for index,sp in enumerate(SPEAKERS):
        meta=raw(folder/(sp+'.prepared.json'))
        file=folder/(sp+'.npz')
        path=folder/(sp+'.packets.json')
        assert meta['bank']==digest(file.read_bytes()) and meta['manifest']==digest(path.read_bytes())
        rows=raw(path)
        assert [r['original_video_sha256'] for r in rows]==[r['original_video_sha256'] for r in new if r['speaker']==sp]
        with np.load(file,allow_pickle=False) as z:
            f=torch.from_numpy(z['early'])
            bank=torch.from_numpy(z['events'])
        assert bank.shape==(32,3,16) and torch.isfinite(f).all()
        e=bank[:,0]
        x=f,f[:,1028:1796].reshape(-1,3,16,16),e
        entry={}
        for seed,(pair,params,pre) in context.items():
            idx,mid,plans=schedules(f,e,pre,lambda ids:bank[ids,1])
            for name in ARMS:
                jdx=plans[name]
                outputs,stats=continue_sparse(pair,params,folder,'.',rows,x,idx,jdx,mid,bank[jdx,2])
                arrays={a:q.numpy() for a,q in zip('taiv',outputs,strict=True)}
                arrays.update(first=idx.numpy(),second=jdx.numpy())
                tag=f'{seed}-{name}'
                base=out/sp/tag
                base.mkdir(parents=True,exist_ok=True)
                pt=base/'delivery.npz'
                if pt.exists():
                    with np.load(pt,allow_pickle=False) as z:
                        assert all(np.array_equal(z[a],q) for a,q in arrays.items())
                else:
                    np.savez(pt,**arrays)
                assert len(stats['extra_head_macs'])==2 and max(stats['extra_head_macs'])<=397312
                entry[tag]=dict(**stats,sha256=digest(pt.read_bytes()))
                if seed==SEEDS[0]:
                    entry[tag]['serialized']=archive(base,outputs,index)
        ledger[sp]=dict(manifest=meta['manifest'],bank=meta['bank'],arms=entry)
        print('emitted',sp,flush=True)
    record=dict(ancestor=PRIOR,source=digest((folder/'cohort.json').read_bytes()),ledger=ledger)
    freeze(out/'emission.json',render(record))
    print(json.dumps(dict(seal=digest(render(record)),files=len(ARMS)*416*4,
                         rows=416*len(SEEDS)*len(ARMS),historical_sha_overlap=0)),flush=True)


def targets(files):
    fields=[]
    for path in files:
        with np.load(path,allow_pickle=False) as z:
            fields.append((z['target_text']@[4,1],z['target_audio']/32768,
                           z['target_image']/255,z['target_video']/255))
    return tuple(torch.from_numpy(np.stack(c)) for c in zip(*fields))


def finish(values):
    return float(np.log(np.mean(values))/1.5)


def sign_test(trial,base):
    assert len(trial)==len(base)==len(SPEAKERS)==13
    delta=np.log(trial/base)/1.5
    wins=int((delta<0).sum())
    p=sum(math.comb(13,j) for j in range(wins,14))/8192.
    return dict(wins=wins,ties=int((delta==0).sum()),upper_tail=p,
                risk_delta=finish(trial)-finish(base),signed_by_speaker=delta.tolist(),
                passes=bool(p<=.05 and finish(trial)<finish(base)))


def score(folder,out,seal):
    assert digest((out/'emission.json').read_bytes())==seal
    ledger=raw(out/'emission.json')
    assert ledger['source']==digest((folder/'cohort.json').read_bytes())
    assert ledger['ancestor']==PRIOR and set(ledger['ledger'])==set(SPEAKERS)
    data={a:[] for a in ARMS}
    totals={a:dict(correct=0,macs=0,files=0) for a in ARMS}
    repeated={a:[] for a in ARMS}
    for index,sp in enumerate(SPEAKERS):
        part=ledger['ledger'][sp]
        rows=folder/(sp+'.packets.json')
        assert digest(rows.read_bytes())==part['manifest']
        records=raw(rows)
        files=[folder/'PACKETS'/r['packet'] for r in records]
        assert all(digest(f.read_bytes())==r['sha256'] for f,r in zip(files,records,strict=True))
        y=targets(files)
        for seed in SEEDS:
            gen=np.random.default_rng(1648401+index*100000+seed)
            noise=gen.random((512,32))
            for a in ARMS:
                tag=f'{seed}-{a}'
                base=out/sp/tag
                meta=part['arms'][tag]
                path=base/'delivery.npz'
                assert digest(path.read_bytes())==meta['sha256']
                with np.load(path,allow_pickle=False) as z:
                    outputs=tuple(torch.from_numpy(z[k]) for k in 'taiv')
                    assert set(z['second'])<=set(z['first']) and len(set(z['second']))==8
                v=loss(outputs,y)
                data[a].append(v)
                totals[a]['macs']+=sum(meta['extra_head_macs'])
                # For correctness counts only, a Bernoulli draw at the exact hit
                # probability has the same marginal as drawing a full text category.
                repeated[a].append((noise<v[:,1].numpy()).mean(1))
                if seed==SEEDS[0]:
                    h=hashlib.sha256()
                    for j in range(32):
                        h.update(''.join(digest((base/str(j)/k).read_bytes()) for k in FILES).encode())
                    assert h.hexdigest()==meta['serialized']
                    packets=[unpack(base/str(i)) for i in range(32)]
                    totals[a]['correct']+=assess(packets,files)['correct']
                    totals[a]['files']+=128
    means={k:torch.stack(v).view(13,3,32,6) for k,v in data.items()}
    by={k:v[:,:,:,0].mean((1,2)).numpy() for k,v in means.items()}
    report=dict(seal=seal,source=ledger['source'],speakers=SPEAKERS,per_speaker=32,
                seeds=SEEDS,arms={},comparisons={})
    for k,v in means.items():
        hit=np.array(repeated[k]).mean(0)
        report['arms'][k]=dict(**totals[k],scores=summarize(v.reshape(-1,6)),
              seed_scores=[summarize(t.reshape(-1,6)) for t in v.unbind(1)],
              moments=by[k].tolist(),repeat512=np.quantile(hit,[.025,.5,.975]).tolist())
        if k!='post':
            report['comparisons'][k]=sign_test(by['post'],by[k])
    report['passes_all']=all(v['passes'] for v in report['comparisons'].values())
    freeze(out/'confirmation.json',render(report))
    print(json.dumps(report,separators=(',',':'),allow_nan=False))


@torch.inference_mode()
def main(grid,models,folder,out,mode,seal=None):
    if not __debug__:
        raise SystemExit('assertions required')
    configure()
    if mode=='emit':
        emit(grid,models,folder,out)
    elif mode=='score':
        score(folder,out,seal)
    else:
        raise ValueError(mode)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:5]),*sys.argv[5:])
