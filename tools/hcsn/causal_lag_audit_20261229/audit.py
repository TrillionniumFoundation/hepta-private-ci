"""Independent audit for e3ea3b3b983590c0aaab8d20a84406ba8b8bb6dc. No text or per-window derivatives emitted."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import numpy as np

from replica import FREEZE,BUILD,LAG,digest,need,make_parent,sha
from scalar import ARMS,LAGS,audit_samples,all_scalar
from distributions import TRIAL,FIELD,check_full,MUTATE

PANEL='1f86289ec8d93dbbf019380de99a1232e3ec4dab47094ef8b5078ac0d86ae45d'
SUMMARY='2b4e1acfb83fb65f0acc97697272aa5888d0aac449ec70f11a0d60a647fb2300'
SIZES=('0.1B','0.5B','1B')


def read_archive(parts):
    if not parts:
        parts=sorted((LAG/'results').glob('loss-*.npz')) or [LAG/'results/results.npz']
    need(len(parts) in (1,7),'archive part count')
    src=(LAG/'results/summary.json').read_bytes()
    need(sha(src)==SUMMARY,'summary identity')
    meta=json.loads(src)
    values=[]
    for part in parts:
        raw=part.read_bytes()
        if len(parts)==1:
            need(sha(raw)==PANEL,'archive identity')
        with np.load(io.BytesIO(raw),allow_pickle=False) as f:
            need(f.files==['loss'],'loss archive')
            piece=f['loss']
            need(piece.dtype==np.float64 and piece.shape==(21//len(parts),3,2,128,4,7),
                 'archive piece')
            values.append(piece)
    a=np.concatenate(values)
    need(a.shape==(21,3,2,128,4,7) and a.dtype==np.float64 and
         digest(a)==meta['sha256'] and np.isfinite(a).all() and (a>0).all(),'panel values')
    need(tuple(meta['arms'])==ARMS and tuple(meta['lags'])==LAGS and
         tuple(meta['sizes'])==SIZES and list(a.shape)==meta['shape'],'panel dimensions')
    return a,meta


def stats(v):
    perbook=np.array([[math.fsum(book[:,i])/128 for i in range(7)] for book in v])
    out={}
    for j,arm in enumerate(ARMS):
        delta=perbook[:,j]-perbook[:,0]
        avg=math.fsum(delta)/len(delta)
        wins=int((delta>0).sum())
        loo=min(math.fsum(np.delete(delta,k))/20 for k in range(21))
        out[arm]=dict(gain=avg,nll=math.fsum(perbook[:,j])/21,
                      wins=wins,losses=int((delta<0).sum()),min_excluding_one=loo,
                      passes=avg>1e-4 and wins>=16 and loo>0)
    return out


def verify_stats(a,meta):
    gap=0.
    for i,size in enumerate(SIZES):
        for p,side in enumerate(('physical','formula')):
            for t,lag in enumerate(LAGS):
                observed=stats(a[:,i,p,:,t])
                expected=meta['scores'][size][side][str(lag)]
                for arm in ARMS:
                    for key in ('gain','nll','min_excluding_one','wins','losses','passes'):
                        gap=max(gap,abs(float(observed[arm][key])-expected[arm][key]))
    need(gap<1e-12,'reported statistics')
    return gap


def wire(parts):
    # Reproduce byte identity with insertion order from first encounter. Keep ephemeral.
    hasher=hashlib.sha256()
    largest=0
    for block in parts:
        edits={}
        for i in range(1,64):
            for k in range(1,min(i,5)+1):
                address=block[i-k:i]
                if address not in edits:
                    edits[address]=np.zeros(256,'<f4')
                edits[address][block[i]]+=2**(k-5)
        length=sum(len(key)+1025 for key in edits)
        largest=max(largest,length)
        hasher.update(length.to_bytes(4,'little'))
        for key,val in edits.items():
            hasher.update(len(key).to_bytes(1,'little')+key)
            hasher.update(val.tobytes())
    return hasher.hexdigest(),largest


def extra_overlap(windows):
    # Count exact cross-lag repetitions and all selected prefix/common collisions, no substrings emitted.
    pooled=[r[65+k:129+k] for k in LAGS for _,parts in windows for r in parts]
    raw_prefix={r[:64] for _,parts in windows for r in parts}
    return dict(targets_across_lags=len(pooled),duplicate_after_first=len(pooled)-len(set(pooled)),
                target_copies_selected_prefix=sum(x in raw_prefix for x in pooled))


def run(folder,parts):
    archived,meta=read_archive(parts)
    global_gap=verify_stats(archived,meta)
    lex,tables,model=make_parent()
    need(meta['parents'][0]['head']==model['head'] and
         meta['parents'][0]['keys']==model['keys'],'reported parent')
    windows,roster=audit_samples(folder)
    roster['pooled']=extra_overlap(windows)
    for (name,blocks),receipt in zip(windows,meta['books'],strict=True):
        got,n=wire(blocks)
        need(name==receipt['id'] and got==receipt['wire_stream'] and n==receipt['peak_wire'],
             'prefix storage')
    fresh=all_scalar(lex.index,tables,windows)
    error=abs(fresh-archived[:,0])
    peak=float(error.max())
    need(peak<1e-11,'global discrepancy')
    central=stats(fresh[:,0,:,3])
    passed=central['wrong']['passes'] and central['absent']['passes']
    stronger=central['unit']['passes']
    need(meta['primary']==passed and stronger==meta['stronger'],'decision')
    dense=check_full(lex,tables,windows,archived[:,0])
    return dict(scope='retrospective numerical reproduction',actions=0,authority='DENY_ALL',
                freeze=FREEZE,build=BUILD,archive=PANEL,field=FIELD,trial=TRIAL,summary=SUMMARY,
                profile='0.1B',sample=roster,verified_wire_streams=len(windows),model=model,
                scalar_entries=fresh.size,scalar_max_absolute_error=peak,
                by_arm_error=dict(zip(ARMS,error.max(axis=(0,1,2,3)).tolist())),
                aggregate_max_error_all_archived_profiles=global_gap,
                dense_check=dense,dense_window=0,mutated_steps=MUTATE,
                physical_lag256=central,primary=passed,stronger=stronger,
                formula_minus_physical=float((fresh[:,1,:,3,0]-fresh[:,0,:,3,0]).mean()))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',type=Path)
    ap.add_argument('--archive',nargs='+',type=Path,default=None)
    args=ap.parse_args()
    print(json.dumps(run(args.folder,args.archive),sort_keys=True,indent=2,allow_nan=False))
