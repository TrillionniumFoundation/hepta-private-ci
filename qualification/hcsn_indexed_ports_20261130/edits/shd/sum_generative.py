"""Summarize the paired edit runs with the two genuinely held speakers separately."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np

root=Path(sys.argv[1])
data={}
passing=[]
for arm in ('raw','prices','adaptive','attention'):
    runs=json.loads((root/f'gen_{arm}.json').read_text())
    out={}
    for space in ('native','source_logits'):
        for edit in ('lda','predictive'):
            for calibration in ('ordinary','synthetic','oracle'):
                suffix=f'{space}/{edit}/{calibration}'
                rr=[runs[f'{seed}/{space}/{ed}/{edit}/{calibration}'] for seed in (8117,8123) for ed in (17,41,73,107)]
                feasible=[v for v in rr if 'old' in v]
                entry={'trials':len(rr),'scored_trials':len(feasible)}
                entry['trials_meeting_both']=sum(v['old']>=v['base']-.02 and v['new']>=.5 for v in feasible)
                if feasible:
                    for field in ('base','old','new','pooled','old_restricted','new_restricted','stats_update_seconds'):
                        entry[field]=float(np.mean([v[field] for v in feasible]))
                    entry['old_relative_points']=100*(entry['old']-entry['base'])
                    entry['synthetic_old_feasibility']=sum(v['synthetic_feasible_old'] for v in feasible)
                    entry['speaker_diagnostics']={str(s):np.mean([v['subjects'][str(s)] for v in feasible],0).tolist() for s in (4,5)}
                    if entry['old']>=entry['base']-.02 and entry['new']>=.5:passing.append([arm,space,edit,calibration])
                out[suffix]=entry
    data[arm]=out
(root/'gen_summary.json').write_text(json.dumps({'rows':data,'passing':passing},indent=2,allow_nan=False)+'\n')
with ZipFile(root/'gen_evidence.zip','w',compression=ZIP_DEFLATED) as z:
    for arm in data:
        for suffix in ('.json','_pred.npz'):
            p=root/f'gen_{arm}{suffix}'
            z.write(p,p.name)
