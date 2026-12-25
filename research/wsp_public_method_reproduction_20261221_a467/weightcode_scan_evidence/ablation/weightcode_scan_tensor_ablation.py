#!/usr/bin/env python3
"""Preregistered six tensor-subset ablations of a reproduced SCAN program.

Every subset is fixed before any ablation outcome is read. No parameter fitting,
selection, model generation, or external request occurs. This is a mechanism
analysis on a public checkpoint, not a new held-out model-selection trial.
"""
from __future__ import annotations
import argparse
import itertools
import json
import os
from pathlib import Path
import sys
import time


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--reproduction',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    result=json.loads((a.reproduction/'result.json').read_text())
    if result.get('matches_paper') is not True:
        raise ValueError('Require verified exact reproduction before ablation')
    a.out.mkdir(parents=True,exist_ok=False)
    for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[k]='1'
    sys.path.insert(0,str(a.reproduction/'upstream'))
    import numpy as np
    from weightcode.examples import scan as S
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.evalkit import scanskill as K
    start=time.monotonic()
    source=load_instance(a.reproduction/'downloads'/'hf'/'weights'/'instances'/S.INSTANCE_ID)
    with np.load(a.reproduction/'reproduced_model.npz',allow_pickle=False) as z:
        full={k:z[k] for k in z.files}
    if params_sha256(full)!=S.CHILD_SHA256 or source.params_sha256!=result['base_params_sha256']:
        raise ValueError('Checkpoint identity mismatch')
    new,old=S.test_rows(a.reproduction/'downloads'/'scan',source.private)
    changed=tuple(k for k in source.params if not np.array_equal(source.params[k],full[k]))
    if set(changed)!={'tok_emb.weight','head.weight','head.bias'}:
        raise ValueError(f'Unexpected edited tensors: {changed}')
    groups=[tuple(c) for n in (1,2) for c in itertools.combinations(changed,n)]
    plan={'source_commit':result['source_commit'],'base_params_sha256':source.params_sha256,
          'full_child_sha256':S.CHILD_SHA256,'test_sha256':S.TEST_SHA256,
          'arms':[list(c) for c in groups],'selection_rule':'none; report all preregistered arms',
          'purpose':'public-checkpoint mechanism analysis; not HeptaTrader performance'}
    (a.out/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    calls=[]
    phase='base'
    part='new'
    def forward(params,x):
        t=time.monotonic()
        value=source.forward(params,x)
        calls.append({'phase':phase,'part':part,'rows':len(x),'seconds':time.monotonic()-t})
        return value
    bases={}
    for part,arrays in (('new',new),('old',old)):
        bases[part]=K.predict(forward,source.params,arrays['x'],K.EVALUATION_BATCH)
    np.savez(a.out/'base_predictions.npz',**bases)
    rows=[]
    for index,group in enumerate(groups):
        phase='arm_'+str(index)
        child=dict(source.params)
        child.update({k:full[k] for k in group})
        arm={'id':phase,'tensors':list(group),'child_sha256':params_sha256(child),
             'changed_parameters':sum(int(np.count_nonzero(full[k]!=source.params[k])) for k in group)}
        correct={}
        began=time.monotonic()
        for part,arrays in (('new',new),('old',old)):
            pred=K.predict(forward,child,arrays['x'],K.EVALUATION_BATCH)
            arm[part]=K.part_summary(np.asarray(arrays['y']),bases[part],pred)
            correct[part]=np.all((pred==arrays['y'])|(arrays['y']<0),axis=1)
            if abs(float(correct[part].mean())-arm[part]['em_child'])>1e-12:
                raise ValueError('Per-example correctness and official summary disagree')
        arm['seconds']=time.monotonic()-began
        rows.append(arm)
        np.savez(a.out/(phase+'_correctness.npz'),**correct)
        (a.out/(phase+'.json')).write_text(json.dumps(arm,indent=2)+'\n')
        print(json.dumps(arm),flush=True)
    report={'status':'complete','plan':plan,'arms':rows,'official_full':result,
            'forward_calls':calls,'forward_rows':sum(x['rows'] for x in calls),
            'wall_seconds':time.monotonic()-start,'llm_calls':0,'gradient_steps':0}
    (a.out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'status':'complete','arms':len(rows),'forward_rows':report['forward_rows'],'wall_seconds':report['wall_seconds']}),flush=True)


if __name__=='__main__':
    main()
