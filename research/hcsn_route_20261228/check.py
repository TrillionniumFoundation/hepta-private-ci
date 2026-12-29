"""Replay both pre-existing cohorts and all 733 addresses without consulting labels."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from research.hcsn_motion_20261228.old_check import build_features
from research.hcsn_motion2_20261228.replay2 import signals,feature_matrix
if __package__:
    from .fusion import Shared,bank,v1,v2,digest,require,REPO,HISTORY,BANK_PATH,SIZES,Q,snap,compute29,original
    from .hia import Native,owner_output,recover
else:
    from fusion import Shared,bank,v1,v2,digest,require,REPO,HISTORY,BANK_PATH,SIZES,Q,snap,compute29,original
    from hia import Native,owner_output,recover

COHORTS = REPO/'research/hcsn_motion2_20261228/predictions.json'
PRED = 'f748fe1cc91d593b3951e3bcb4555ec648041edfd86f3f02d5a107ffac4d1203'
OLD = '9a55f4989bfea6cf1ae308e557aa5f919ccb7058a6402d9b4abe2aa10daea0ca'
IN = 'b405b98dced127a3a9dae186e3b6baaa2eb93dd7e8d128a053d82ffcabadeb86'


def tally(mask):
    return int(np.count_nonzero(mask))


def load(bank_folder,previous,recent):
    old = build_features(bank_folder,BANK_PATH/'vocabulary.tsv')
    require(digest(old)==IN,'original text feature digest')
    field = bank.Field.read(BANK_PATH)
    m = old[:,1:74].astype(np.int32)
    bp = bank.affine_grid(*field.code(m))
    scores = compute29(*bp)
    history = json.loads(original.pinned(HISTORY/'grid.json',OLD))
    require(all(h['scores']==digest(scores/Q) for h in history.values()),'all BANKING77 scores')
    record = json.loads(original.pinned(COHORTS,PRED))
    frames = [[],[]]
    for split,folder in [('train',recent),('test',previous)]:
        x = signals(folder,split)
        ref = record['cohorts'][split]
        for i,(model,name) in enumerate([(v1,'v1'),(v2,'both')]):
            v = feature_matrix(model,x,'both')
            require(digest(v)==ref['field'][name]['codes'],'sensor features')
            field_score = compute29(*model.ideal(v))
            require(digest(field_score/Q)==ref['scores'][name]['scores'],'sensor reference')
            frames[i].append(v)
        del x
    a,b = [np.vstack(y) for y in frames]
    return [m,a,b], [bp,v1.ideal(a),v2.ideal(b)], [scores,compute29(*v1.ideal(a)),compute29(*v2.ideal(b))]


def itinerary(k):
    i = np.arange(10299)
    if k==0:
        return i%3080,i,i,i%733
    # All four traversal strides are coprime to their source count.
    return (i*13+577)%3080,(i*5+133)%10299,(i*7+881)%10299,(i*43+61)%733


def replay(shared,native,inputs,refs,expected,schedule,naive=False,limit=10299):
    order = itinerary(schedule)
    counts = [3080,10299,10299,733]
    if limit==10299:
        require(all(len(np.unique(val))==n for val,n in zip(order,counts)),'coverage permutation')
    boundary = list(zip(*[np.split(a[:limit],np.arange(192,limit,192)) for a in order]))
    start = shared.calls
    margin = 1.
    peak = np.zeros((3,2))
    drifts = np.zeros(3,dtype=np.int64)
    misses = np.zeros(3,dtype=np.int64)
    leakage = np.zeros(3,dtype=np.int64)
    altered = 0
    state = sha256()
    for ix in boundary:
        parts = [x[i] for x,i in zip(inputs,ix)]
        f = shared.compile(*parts,ix[3])
        y = shared.affine(f,naive=naive)
        current,codes,gap = shared.unpack(y)
        margin = min(gap,margin)
        altered += tally(np.any(codes!=shared.old_codes[ix[3]],axis=1))
        for j,pair in enumerate(current):
            target = [col[ix[j]] for col in refs[j]]
            diff = np.stack([np.max(abs(u-v),axis=(1,2)) for u,v in zip(pair,target)],axis=1)
            peak[j] = np.maximum(peak[j],diff.max(axis=0))
            drifts[j] += tally(diff.max(axis=1)>1.e-4)
            if naive:
                continue
            actual = snap(pair,j)
            leakage[j] += sum(tally(a!=b) for a,b in zip(actual,target))
            current[j] = actual
        if naive:
            continue
        words = native.read(current)
        enabled = np.ones((len(f),4),bool)
        artifact = owner_output(words,codes,enabled)
        revived,levels,flags = recover(artifact)
        require(np.array_equal(levels,original.VALUES[codes]) and flags.all(),'Q24 address result')
        for j,arr in enumerate(words):
            truth = expected[j][ix[j]]
            require(np.array_equal(revived[j],arr),'Q24 lossless')
            misses[j] += tally(truth!=arr)
        state.update(artifact.tobytes())
    stats = dict(n=limit,batches=shared.calls-start,peak_errors=peak.tolist(),rejected_by_grid=drifts.tolist(),
                 wrong_addresses=altered,min_memory_margin=float(margin))
    if naive:
        return stats
    require(sum(drifts)==sum(misses)==sum(leakage)==altered==0 and margin>0,'cross-role disagreement')
    return dict(**stats,changed_code_words=leakage.tolist(),changed_hia_scores=misses.tolist(),
                feature_receipt=state.hexdigest(),score_count=limit*89)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('models','drives','bank','previous','recent'):
        p.add_argument(name,type=Path)
    p.add_argument('--size',nargs='+',choices=SIZES,default=list(SIZES))
    p.add_argument('--limit',type=int,default=10299)
    args = p.parse_args()
    data = load(args.bank,args.previous,args.recent)
    native = Native()
    for size in args.size:
        s = Shared(size,args.models,args.drives,args.bank/'patch')
        result = dict(size=size,identity=s.telemetry,hia=native.impl.info['artifact_sha256'])
        result['naive'] = replay(s,native,*data,0,True,733)
        result['mixed'] = [replay(s,native,*data,k,False,args.limit) for k in [0,1]]
        print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
        del s


if __name__=='__main__':
    main()
