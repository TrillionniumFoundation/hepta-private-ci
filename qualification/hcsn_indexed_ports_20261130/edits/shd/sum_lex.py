"""Aggregate within each held speaker before comparing exposure-matched lexical edits."""
import json
import sys
from pathlib import Path
import numpy as np
root=Path(sys.argv[1]);rows={};metadata={}
for arm in ('raw','prices','adaptive','attention'):
    item=json.loads((root/f'lex_{arm}.json').read_text())
    metadata.update({k:item[k] for k in ['n_source_training','n_source_test','n_target_candidate','n_target_test']})
    source=item['source'];target=item['target']
    out={'source_english':{stage:float(np.mean([v['english_unseen_accuracy'] for k,v in source.items() if k.endswith(stage)])) for stage in ('initial','trained')}}
    out['source_parameters']=source['8117_trained']['parameters']
    out['mean_source_train_seconds']=float(np.mean([v['train_seconds'] for k,v in source.items() if k.endswith('trained')]))
    for stage in ('initial','trained'):
        for space in ('native','source_logits'):
            for norm in ('english','support'):
                for shot in (1,4,16):
                    a=[target[f'{sd}_{stage}_{space}_{es}_{shot}_{norm}'] for sd in (8117,8123) for es in (17,41,73,107)]
                    out[f'{stage}_{space}_{norm}_{shot}']={'score':float(np.mean([v['accuracy'] for v in a])),
                        's4':float(np.mean([v['subject']['4'] for v in a])),'s5':float(np.mean([v['subject']['5'] for v in a])),
                        'mean_direct_seconds':float(np.mean([v['seconds'] for v in a])),
                        'min_max_across_seed_support_pairs':[float(np.min([v['accuracy'] for v in a])),float(np.max([v['accuracy'] for v in a]))]}
    rows[arm]=out
deltas={shot:rows['prices'][f'trained_native_english_{shot}']['score']-rows['prices'][f'initial_native_english_{shot}']['score'] for shot in (1,4,16)}
passed=all(deltas[q]>.02 for q in (4,16)) and rows['prices']['trained_native_english_16']['score']>=rows['raw']['trained_native_english_16']['score']
(root/'lex_summary.json').write_text(json.dumps({'n':metadata,'arms':rows,'financial_pretrain_delta':deltas,'primary_pass':passed},indent=2,allow_nan=False)+'\n')
