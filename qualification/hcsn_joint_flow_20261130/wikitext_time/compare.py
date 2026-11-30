"""Replay observed, non-interpolated time-quality choices from a sealed T4 result."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
ARMS=('full','off','lif','lif_residual','hybrid','transformer')
SEEDS=(38071,38113,38287)
THRESH=(3.,2.75,2.5,2.35,2.25)
BUDGET=(45.,120.,320.,650.)
def simplify(r,cold):
    return dict(step=r['step'],targets=r['targets'],seconds=r['fit_seconds'],seconds_cold_min=r['fit_seconds']+cold,
                validation=r['validation']['bpb'],panel=r['test']['bpb'],bp_steps=r['bp_steps'])
def main(input_path,dest):
    payload=input_path.read_bytes(); actual=sha256(payload).hexdigest()
    if actual!='8e4d62ecd15313553eef7d3505c65deeb4f462e2256f47b0fd36226e03072ad2':raise ValueError('unexpected archive')
    source=json.loads(payload);out={'source_sha256':actual,'per_seed':{},'aggregate':{},'common_target_cost':{}}
    for model in ARMS:
        records=[]
        for seed in SEEDS:
            s=source['arms'][f'{model}-{seed}'];meta=s['training_metadata'];cold=meta['initial_setup_seconds']+meta['initial_to_device_seconds']
            pts=sorted([simplify(r,cold) for r in s['points'].values()],key=lambda r:r['step'])
            assert [v['step'] for v in pts]==[256,1024,3121,6242,12483,24966] and np.all(np.diff([r['seconds'] for r in pts])>0)
            med={}
            for clock in ('seconds','seconds_cold_min'):
                med[clock]={}
                for budget in BUDGET:
                    cand=[r for r in pts if r[clock]<=budget]
                    med[clock][budget]=min(cand,key=lambda r:(r['validation'],r[clock])) if cand else None
            first={q:next((r for r in pts if r['validation']<=q),None) for q in THRESH}
            full_precision=s['points']['24966']['whole_test']; deploy=s['deploy']['cold_whole_test']
            records.append(dict(seed=seed,points=pts,first=first,budgets=med,final_corpus=full_precision,final_deployed_corpus=deploy,
                end_to_end_components=dict(initial=cold,restore=meta['restore_time'],checkpoint_io=meta['checkpoint_io_seconds'],
                    all_checkpoint_scoring=sum(x['scoring_seconds'] for x in s['points'].values())),
                parameter_count=s['parameters']))
        out['per_seed'][model]=records
        def coll(l,key):
            present=[s[key] for s in l if s is not None]
            return dict(n=len(present),mean=(sum(present)/len(present) if present else None),per_seed=[s[key] if s else None for s in l])
        out['aggregate'][model]={'first_seconds':{q:coll([v['first'][q] for v in records],'seconds') for q in THRESH},
            'fixed_fit_panel':{b:coll([s['budgets']['seconds'][b] for s in records],'panel') for b in BUDGET},
            'fixed_cold_panel':{b:coll([s['budgets']['seconds_cold_min'][b] for s in records],'panel') for b in BUDGET}}
    for q in THRESH:
        if all(out['aggregate'][arm]['first_seconds'][q]['n']==3 for arm in ('transformer','full')):
            x=np.asarray(out['aggregate']['full']['first_seconds'][q]['per_seed']);y=np.asarray(out['aggregate']['transformer']['first_seconds'][q]['per_seed'])
            out['common_target_cost'][q]=dict(full_over_attention_by_seed=(x/y).tolist(),ratio_of_means=float(x.mean()/y.mean()))
    (dest/'timing.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('out',type=Path);args=p.parse_args();main(args.archive,args.out)
