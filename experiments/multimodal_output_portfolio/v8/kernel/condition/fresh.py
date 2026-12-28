"""One locked exploratory endpoint on 13 additional speakers."""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
import torch
import conditional as c

s=c.s
PEOPLE=tuple('s'+str(i) for i in range(22,35))
TRAINING='c112fb1c19c3bce8c9874479cd9d8c99f01a45aa6df470868067056b1f9f629f'


def input_bank(folder):
    X=[]
    P=[]
    speakers=[]
    packets=[]
    checksum=hashlib.sha256()
    for sp in PEOPLE:
        path=folder/(sp+'.npz')
        meta=folder/(sp+'.packets.json')
        checksum.update(bytes.fromhex(s.digest(path)))
        checksum.update(bytes.fromhex(s.digest(meta)))
        records=json.loads(meta.read_bytes())
        assert len(records)==32 and all(r['speaker']==sp for r in records)
        assert len({r['packet'] for r in records})==32
        for r in records:
            assert Path(r['packet']).name==r['packet']
            packets.append((folder/'PACKETS'/r['packet'],r['sha256']))
        with np.load(path,allow_pickle=False) as z:
            f,p=z['early'],z['events']
            assert f.shape==(32,4868) and p.shape==(32,3,16)
            assert np.isfinite(f).all() and np.isfinite(p).all() and p.min()>=0
            assert np.max(np.abs(p.sum(2)-1))<1e-8
            X.append(f)
            P.append(p)
        speakers.extend([sp]*32)
    people=np.asarray(speakers)
    f,p=[torch.from_numpy(np.concatenate(v)).double() for v in (X,P)]
    x=(f,f[:,1028:1796].reshape(-1,3,16,16),*p.unbind(1))
    choice=s.selections(x,people)['post']
    assert len(packets)==416 and c.N==16
    for sp in PEOPLE:
        assert choice[people==sp].bincount().tolist()==[16,8,8]
    return (x,None,{'post':choice},people),packets,checksum.hexdigest()


def labels(packets):
    clips=[]
    for packet,h in packets:
        assert s.digest(packet)==h
        with np.load(packet,allow_pickle=False) as z:
            u=z['target_video']
            assert u.shape==(4,3,16,16) and u.dtype==np.uint8
            clips.append(u)
    return torch.from_numpy(np.stack(clips)).double()/255.


def compare(v,y):
    def fields(z):
        return z.diff(dim=1).flatten(1).reshape(13,32,2304)
    x,b=fields(v),fields(y)
    j,k=torch.triu_indices(32,32,offset=1)
    D=((x[:,j]-x[:,k])*(b[:,j]-b[:,k])).sum(-1)
    assert D.shape==(13,496) and torch.isfinite(D).all()
    return [(int(w),int(t)) for w,t in zip((D>0).sum(1),(D==0).sum(1))]


@torch.no_grad()
def run(entry,ancestor,weights,folder,out):
    assert not out.exists()
    source=s.setup(entry,ancestor)
    assert s.digest(weights/'media.json')==TRAINING
    record=json.loads((weights/'media.json').read_bytes())
    assert tuple(s.SEEDS)==(19931,22541,38371) and c.MODES==('sampled','ordinary')
    panel,packets,digest=input_bank(folder)
    pred={}
    for seed in s.SEEDS:
        for mode in c.MODES:
            model=c.load(source,record,weights,mode,seed)
            pred[seed,mode]=c.draw(model,panel,seed)[3].mean(0)
    # Target data first accessed after all six predictions are complete.
    y=labels(packets)
    data={mode:{seed:compare(pred[seed,mode],y) for seed in s.SEEDS} for mode in c.MODES}
    means={}
    for mode in c.MODES:
        means[mode]=[sum(2*w+t for w,t in pairs)/(2*496*3)
                     for pairs in zip(*data[mode].values(),strict=True)]
    delta=[a-b for a,b in zip(means['sampled'],means['ordinary'],strict=True)]
    result=dict(speakers=PEOPLE,pairs=496,paths=c.N,seeds=s.SEEDS,training=TRAINING,
                inputs=digest,counts_wins_ties=data,scores=means,differences=delta,
                mean_difference=sum(delta)/13)
    with out.open('x') as handle:
        json.dump(result,handle,allow_nan=False)
    print(s.digest(out))
    print(json.dumps(result,separators=(',',':')))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
