"""Validate compact and full receipts without model or train.csv."""
from pathlib import Path
import hashlib
import json
import sys
import probe

HERE=Path(__file__).resolve().parent
BASE=[f'{p}_{v}_raw' for p in ('bf16','fp16') for v in ('original','shift','common36')]
EXTRA=[f'{p}_{v}_addmm' for p in ('bf16','fp16') for v in ('shift','common36')]


def check(receipt):
    if not __debug__:
        raise RuntimeError('checks require assertions')
    raw=receipt.read_bytes()
    assert len(raw)<14000
    record=json.loads(raw)
    oracle=json.loads((HERE/'oracle.json').read_bytes())
    assert record['script']==probe.hashfile(HERE/'probe.py')
    assert oracle['source']==probe.hashfile(HERE/'oracle.py')
    assert record['train_prefix_sha']==oracle['train_prefix_sha']==probe.TRAIN_THREE
    assert record['compact_input']==(record['train_sha']==probe.TRAIN_THREE)
    assert record['train_sha'] in (probe.TRAIN,probe.TRAIN_THREE)
    assert record['weight_sha']==probe.WEIGHTS and record['split']=='train'
    assert record['n']==3 and record['queries']==3600 and record['cap']==1800
    assert record['status']=='finished' and 1<=record['threads']<=4
    assert record['backend'] in ('torch_cpu','numpy_storage_emulator')
    if record['backend']=='torch_cpu':
        assert record['torch'] and record['interop']==1
    runs=record['runs']
    assert set(runs) in (set(BASE),set(BASE+EXTRA))
    summary={}
    for name,item in runs.items():
        x=summary[name]=dict(status=item['status'])
        if item['status']=='operator_error':
            x['kind']=item['kind']
            continue
        geo=item['geo']
        assert sum(geo[c] for c in ('unique','wrong','tie','invalid'))==3600
        x['unique']=geo['unique']
        if item['status']=='nonfinite_softmax':
            assert geo['invalid']>0
            x['invalid']=geo['invalid']
            continue
        if item['status']!='fixed':
            continue
        assert item['fixed_replay'] and all(1<=t<=1800 for t in item['loops'])
        assert 0<=item['tie_rule']<=item['shortest']<=item['valid']<=3
        assert (item['exact']==3)==(item['answer_sha']==oracle['answer_sha'])
        x.update(exact=item['exact'],steps=item['loops'])
        if 'common36' in name:
            x['trajectory_match']=item['trajectory_sha']==oracle['trajectory_sha']
            x['steps_match']=item['loops']==oracle['loops']
            x['finite_scores']=geo['pos_inf']==geo['neg_inf']==0
    common=[v for k,v in summary.items() if 'common36' in k]
    passed=all(v.get('finite_scores') and v.get('steps_match') and v.get('trajectory_match')
               and v.get('exact')==3 and v.get('unique')==3600 for v in common)
    return dict(backend=record['backend'],common36_verified=passed,
                probe_version=record['script'],runs=summary)


if __name__=='__main__':
    path=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'smoke.json'
    print(json.dumps(check(path),sort_keys=True,separators=(',',':')))
