"""Aggregate source checks, fixed-gallery product-level bootstrap intervals and timings."""
import argparse
import json
from pathlib import Path
import numpy as np


def acc(test):
    return .5*((np.array(test['ri'])<=10).astype(float)+(np.array(test['rt'])<=10).astype(float))


def group(runs,field):
    names=sorted(set(r[field] for r in runs))
    return {name:sorted([r for r in runs if r[field]==name],key=lambda r:r['seed']) for name in names}


def contrast(v,w):
    difference=v-w
    rng=np.random.default_rng(8941)
    samples=[]
    for _ in range(100):
        i=rng.integers(0,len(v),size=(200,len(v)))
        samples.extend(difference[i].mean(1))
    return dict(delta=float(difference.mean()),interval=np.quantile(samples,[.025,.975]).tolist())


def main():
    p=argparse.ArgumentParser();p.add_argument('--folder',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    base=json.loads((args.folder/'results.json').read_text())
    broad=json.loads((args.folder/'external_results.json').read_text())
    portions={};rawscores={}
    for name,rr in group(base['runs'],'arm').items():
        picked=[next(v for v in r['checkpoints'] if v['epoch']==r['best_dev_epoch']) for r in rr]
        scores=np.mean([acc(v['test']) for v in picked],axis=0)
        rawscores[name]=scores
        times={}
        for level in base['levels']:
            first=[next(v for v in r['checkpoints'] if v['epoch']==r['first'][str(level)]) for r in rr
                   if r['first'][str(level)] is not None]
            times[str(level)]=dict(reached=len(first),seconds_full=float(np.median([v['with_raw_s'] for v in first])) if first else None,
                                   seconds_warm=float(np.median([v['feature_warm_s'] for v in first])) if first else None)
        portions[name]=dict(test_r10=float(scores.mean()),dev_epochs=[v['epoch'] for v in picked],
             test_r1=float(np.mean([.5*(v['test']['i2t']['r1']+v['test']['t2i']['r1']) for v in picked])),
             directional_r10=[float(np.mean([v['test'][direc]['r10'] for v in picked])) for direc in ('i2t','t2i')],
             chance_permuted_r10=float(np.mean([v['test']['permuted_r10'] for v in picked])),
             category_r1=float(np.mean([v['test']['category']['directional_r1'] for v in picked])),
             timing=times)
    comparisons={}
    for a,b in [('native_direct','generic_direct'),('native_direct','linear_cca'),
                ('native_direct_bp','native_direct'),('native_direct','native_bp')]:
        comparisons[a+'__'+b]=contrast(rawscores[a],rawscores[b])
    external={};extscores={}
    for name,rr in group(broad['runs'],'arm').items():
        full=np.mean([acc(r['test']['full']) for r in rr],axis=0)
        fixed=np.mean([np.concatenate([acc(z) for z in r['test']['fixed_galleries']]) for r in rr],axis=0)
        extscores[name]=full
        external[name]=dict(full_r10=float(full.mean()),grouped_r10=float(fixed.mean()))
    comp_ext={}
    for b in ('generic_direct','linear_inverse_target','linear_cca'):
        comp_ext['native_direct__'+b]=contrast(extscores['native_direct'],extscores[b])
    info=dict(splits=base['split_counts'],pool=broad['pool'],models=portions,comparisons=comparisons,
              external=external,external_comparisons=comp_ext)
    clip_path=args.folder/'clip_results.json'
    if clip_path.exists():
        c=json.loads(clip_path.read_text());fc=c['frozen']
        f=acc(fc['test']);ef=acc(fc['external'])
        ci=dict(frozen_test=float(f.mean()),frozen_external=float(ef.mean()),
                frozen_fixed=float(np.mean([acc(q).mean() for q in fc['fixed']])),
                frozen_original_directions=[fc['test'][j] for j in ('i2t','t2i')],
                raw_native_vs_frozen=contrast(rawscores['native_direct'],f),adapters={})
        for name,rr in group(c['runs'],'method').items():
            chosen=[r['results']['selected'] for r in rr]
            full=[r['results']['full'] for r in rr]
            score=np.mean([acc(r['test']) for r in chosen],axis=0)
            ex=np.mean([acc(r['external']) for r in chosen],axis=0)
            ci['adapters'][name]=dict(scales=[r['selected_scale'] for r in rr],
                test_r10=float(score.mean()),external_r10=float(ex.mean()),
                fullstep_test_r10=float(np.mean([acc(r['test']).mean() for r in full])),
                fullstep_external_r10=float(np.mean([acc(r['external']).mean() for r in full])),
                median_fit_s=float(np.median([r['cold_fit_after_embeddings_s'] for r in rr])),
                paired_vs_frozen=contrast(score,f),paired_ext_vs_frozen=contrast(ex,ef))
        info['clip']=ci
    args.out.write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':main()
