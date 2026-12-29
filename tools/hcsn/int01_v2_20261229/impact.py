"""Apply the exact previous research patch separately before integrating the live adapter."""
from pathlib import Path
import argparse
import json
from v2_job import selection,apply_in_temp,job,NEXT,checked,sha,need

SIX='9bcf63c7aa66d1aeb2de920bf9de4d99cf135366821fefd35bd080e8178bb8d1'


def impact(repo,old,later):
    root=repo/'research/hcsn_main_delta9_20261229'
    source=json.loads((root/'REBASE.json').read_bytes())
    body=checked(root/'SUCCESSOR.patch',SIX)
    base,provided,tree,delta=selection(repo,old,later)
    _,_,prior,old_delta=job.selection(repo,old)
    upstream=set(tree['upstream_blobs'])
    six=set(source['files'])
    need(len(six)==6 and not six.intersection(upstream),'path independence')
    stages={}
    for name,meta,diff in [('previous_six',source,body),('previous_live',prior,old_delta),('adapted_live',tree,delta)]:
        physical=apply_in_temp(old,base,meta,diff)
        stamp={**base,**{k:item['tree'] for k,item in meta['files'].items()}}
        stages[name]=dict(files=len(stamp),index=job.index_id(stamp),patch_sha256=sha(diff))
        if name=='previous_six':
            need('match &mut b.native' in physical[NEXT] and 'CellMixedKernelV1::TemporalV2(' not in physical[NEXT],
                 'V1-only next snapshot')
        if name=='previous_live':
            need('match &mut def.native' in physical[job.NEW] and 'CellMixedKernelV1::TemporalV2(' not in physical[job.NEW],
                 'V1-only adapter')
        if name=='adapted_live':
            for k in [job.NEW,NEXT]:
                need('CellMixedKernelV1::TemporalV2(' in physical[k],'explicit dispatch')
    need(stages['previous_live']['index']==tree['unadapted'] and stages['adapted_live']['index']==tree['index_sha256'],
         'ordered patch revisions')
    current=provided['hepta-neuron/src/cell_mixed.rs']
    need('TemporalV2(TemporalTraceConfigV2)' in current and 'TemporalV2(Box<TemporalTraceCheckpointV2>)' in current,
         'new variants')
    upstream_record={k:dict(git_blob=base[k],sha256=sha(provided[k].encode())) for k in sorted(upstream)}
    return dict(main=tree['main'],overlay=upstream_record,phases=stages,baseline_verified_paths=25,
                upstream_overlaps=[],direct_compile_of_old_patch=False,
                explicit_dispatch_updates=[NEXT,job.NEW],observation_update=job.LIVE,
                unchanged_since_previous_live=sorted(set(prior['files'])-{job.NEW,job.LIVE,NEXT}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','old','later'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    print(json.dumps(impact(a.repo,a.old,a.later),indent=2))
