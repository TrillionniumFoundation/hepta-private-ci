"""Run from the research tree with the three physical checkpoints, drive and native patches."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import time
import resource

from assets import np,extract,reference,original,held,digest,require,MAIN,MERGE,DIRECT,ORIGINAL,SIZES,U
from readout import tag,audit,quantized,TRAIN
from codebook import dictionary,identify


def experiment(tmp):
    report=dict(upstream=MAIN,merge=MERGE,direct=DIRECT,native=ORIGINAL,prefix=TRAIN,
                evaluation='later numerical rows of a historical panel',benefit_claim=False,
                permission=False,physical_tensors_changed=0,panels=[])
    for rec,prior in zip(original()['results'],held()['profiles'],strict=True):
        size=rec['size']
        d=SIZES[size][0]
        ref=reference(size)
        with np.load(tmp/(size+'.npz'),allow_pickle=False) as stage:
            h,w,rows,raw=[stage[a] for a in ['h','w','rows','observed']]
        require(digest(h.tobytes())==ref['hidden_q24'] and np.array_equal(quantized(h,w),raw),'Q24 projection')
        require(digest(w[0].tobytes())==prior['prior'] and rec['base']==prior['base'],'physical parent')
        require(rows.shape==(5,d+1) and w.dtype==rows.dtype==np.dtype('<f4'),'shape')
        base=dict(size=size,stream=rec['base'],head_sha256=digest(w.tobytes()),hidden=ref['hidden_q24'],
                  basis='frozen Q24 hidden, then constant',order='heads.PRED 0 1 2 3, reference 1',
                  fit_indices=[1,12],summary=MERGE)
        header=dict(**base,states=ref['state_sha256'],words=ref['words'],parent_logits=ref['logits_q24'],
                    width=d,protected_bytes=prior['protected_bytes'],tensors=prior['tensors'],
                    dictionary=dictionary(w,rows),cases=[])
        scopes=[tag([base,r['patch'],r['weight_sha256']]) for r in rec['rows']]
        for i,case in enumerate(rec['rows']):
            row=rows[i]
            require(digest(row.tobytes())==case['patch'] and i==case['successes'],'wrong target')
            source=quantized(h[:TRAIN],row[None,:])[:,0]/U
            finite=identify(h[:TRAIN],w,rows,source,tag([base,digest(rows.tobytes())]))
            result=audit(h,w,row,scopes[i],scopes[(i+1)%5])
            require(finite['qr_id']==finite['first_id']==i,'dictionary')
            require(result['two_coordinates']['linear']['row']['row_digest']==case['patch'],'linear reconstruction')
            header['cases'].append(dict(s=i,patch=case['patch'],full_parameter_stream=case['weight_sha256'],
                                        dictionary=finite,**result))
        report['panels'].append(header)
    return report


def run(models,supplement,patches):
    with tempfile.TemporaryDirectory() as folder:
        extract(models,supplement,patches,Path(folder))
        return experiment(Path(folder))


def summary(report):
    totals=[]
    for p in report['panels']:
        cases=p['cases']
        modes={m:[a['two_coordinates'][m] for a in cases] for m in ['linear','f32','q24']}
        all_fits=[mode for a in cases for mode in [a['open'],a['protected'],*a['two_coordinates'].values()]]
        def tab(values):
            return dict(exact=sum(a['row']['different_words']==0 for a in values),
                  differing_f32_words=sum(a['row']['different_words'] for a in values),
                  later_q24_max=max(a['row']['later_q24_max'] for a in values),
                  later_q24_mismatches=sum(a['row']['later_q24_mismatch'] for a in values),
                  max_prefix_affine_error=max(a['prefix_score_max'] for a in values),
                  root_residual_min=min(a['root_residual_squared'] for a in values),
                  root_residual_max=max(a['root_residual_squared'] for a in values),
                  rank_when_truncated=sorted(set(a['truncated']['rank'] for a in values)),
                  max_when_truncated=max(a['truncated']['max_error'] for a in values))
        one=cases[0]
        totals.append(dict(size=p['size'],hidden_width=p['width'],dictionary=p['dictionary'],
                      raw_rank=one['open']['rank'],raw_unobserved=one['open']['unobserved'],
                      raw_summary=one['open']['summary_bytes'],
                      prefix_centered_max=max(a['open']['prefix_centered_max'] for a in cases),
                      later_centered_max=max(a['open']['later_centered_max'] for a in cases),
                      max_raw_common_shift=max(a['open']['common_shift_raw_max'] for a in cases),
                      protected_change_range=[fn(a['open']['protected_words_changed'] for a in cases) for fn in [min,max]],
                      anchored_free_directions=p['width']+1-one['protected']['rank'],
                      anchored_later_max=max(a['protected']['later_null_max'] for a in cases),
                      compact_summary=one['two_coordinates']['linear']['summary_bytes'],
                      compact_condition=one['two_coordinates']['linear']['condition'],
                      blended_max=max(max(a['central_max'],a['fold_max']) for a in all_fits),
                      objective_gap_max=max(a['objective_gap'] for a in all_fits),
                      qr_first_id_matches=sum(a['dictionary']['qr_id']==a['dictionary']['first_id']==a['s'] for a in cases),
                      **{m:tab(vals) for m,vals in modes.items()}))
    return totals


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['models','supplement','patches']:
        parser.add_argument(name,type=Path)
    parser.add_argument('--summary',type=Path)
    parser.add_argument('--resources',type=Path)
    args=parser.parse_args()
    start=time.monotonic()
    report=run(args.models,args.supplement,args.patches)
    if args.summary:
        with args.summary.open('x') as f:
            print(json.dumps(summary(report),indent=2,allow_nan=False),file=f)
    print(json.dumps(report,indent=2,allow_nan=False))
    if args.resources:
        meta=dict(seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  child_max_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                  python=sys.version.split()[0],numpy=np.__version__,blas_threads=1)
        with args.resources.open('x') as f:
            print(json.dumps(meta,indent=2),file=f)
