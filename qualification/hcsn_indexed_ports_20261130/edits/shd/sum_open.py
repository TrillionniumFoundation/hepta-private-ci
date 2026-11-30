"""Summarize joint twenty-class edits without treating supports or repeats as new speakers."""
import json
from pathlib import Path
import sys
import numpy as np

root=Path(sys.argv[1]);allout={};passing=[]
for arm in ('raw','prices','adaptive','attention'):
  d=json.loads((root/f'open_{arm}.json').read_text());out={}
  for space in ('native','source_logits'):
   for shot in (1,4,16):
    for method in ('updated','woodbury','new_columns','exact','approximate'):
     rows=[d[f'{s}/{space}/{e}/{shot}/{method}'] for s in (8117,8123) for e in (17,41,73,107)]
     keys=['old_open','german_open','old_restricted','german_restricted','open_score','balanced_languages','old_open_class_changed',
           'old_train_rms_all_scores','update_seconds','reference_replay_seconds','initial_cholesky_seconds','dimension','key_rank',
           'exact_edit_dimensions','approximate_edit_dimensions','initial_old_open']
     v={k:float(np.mean([r[k] for r in rows])) for k in keys}
     v['max_old_training_score_drift']=float(max(r['old_train_max_all_scores'] for r in rows))
     v['max_replay_score_error']=float(max(r['replay_score_error'] for r in rows))
     v['subject_scores']={str(s):np.mean([r['subjects'][str(s)] for r in rows],axis=0).tolist() for s in (4,5)}
     v['gate']=v['german_open']>=.5 and v['old_open']>=v['initial_old_open']-.02
     out[f'{space}/{shot}/{method}']=v
     if shot==16 and v['gate']:passing.append([arm,space,method])
  allout[arm]=out
(root/'open_summary.json').write_text(json.dumps({'arms':allout,'passing_16_shot':passing},indent=2,allow_nan=False)+'\n')
