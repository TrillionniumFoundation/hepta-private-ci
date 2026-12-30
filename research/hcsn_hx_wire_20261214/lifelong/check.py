"""Offline verification for the continual edit package. No fitting, data fetch or writes."""
import ast
import hashlib
import json
from pathlib import Path

D = Path(__file__).resolve().parent


def load(file):
    def invalid(s):
        raise ValueError(f'Nonfinite JSON value {s} in {file}')
    return json.loads((D/file).read_text(),parse_constant=invalid)


def sha(file):
    return hashlib.sha256((D/file).read_bytes()).hexdigest()


def linked(obj,key,file):
    if obj[key]!=sha(file):
        raise ValueError(f'{key} does not match {file}')


def check():
    for src in D.glob('*.py'):
        ast.parse(src.read_text())
    orig=load('results.json')
    for field,source in [('protocol','PROTOCOL.md'),('code','lifelong.py'),
                         ('active','../active_edit.json'),('check','../checkpoints/SHA256SUMS')]:
        linked(orig,field+'_sha256',source)
    for name,common in [('pilot','lifelong'),('implicit','lifelong'),('packet_replay','implicit'),
                        ('tangent','lifelong'),('fast','lifelong'),('bridge','fast'),
                        ('lift','bridge'),('precision','lift')]:
        obj=load(name+'.json')
        linked(obj,'code',name+'.py')
        linked(obj,'common',common+'.py')
    linked(load('fast.json'),'tangent','tangent.py')
    linked(load('tangent.json'),'route','implicit.py')
    for name in ('tangent','fast'):
        linked(load(name+'.json'),'choice','tangent_loo.json')
    linked(load('bridge.json'),'choice','bridge_train.json')
    assert sha('train_loo.json')=='82c2fcf4809a97ce8617ca436229eb81162aa898074a08ef34a17a1d897609c6'
    assert len(load('packet_replay.json')['0.7']['rows'])==64
    for task in ('audio','digits'):
        pilot=load('pilot.json')[task]
        assert pilot['trials']==1024 and max(pilot['max_error'])<1.e-8
        for model in ('active','adam13'):
            row=orig[task][model]
            stress=row['paired_stress']
            assert stress['count']==1024 and max(stress['final_guard_max'])<1.e-8
            assert len(stress['rejects'])==7 and 'ok' not in stress['rejects'].values()
            assert all(value==0 for _,value in stress['prefix_replay_max'])
            early=row['paired_scores']['methods']
            assert early['hidden2']['local']['flips']==early['least_squares']['local']['flips']==0
            assert pilot[model]['modes']['three_0.0']['raw']['flips']==0
    for m in ('active','adam13'):
        s=orig['audio'][m]['speaker']
        assert s['known_id_old_exact']
        assert s['new']['n']==360 and s['source']['n']==1440
        assert load('implicit.json')['single'][m]['old']['flips']==0
        exact=load('fast.json')[m]
        slow=load('tangent.json')[m]
        assert max(exact['max_error'])<1.e-7
        assert exact['forward_solve']['score']['hits']==slow['recurrent4']['known']['hits']
        for name,oldname in [('recurrent4','recurrent4'),('bp16','bp16'),('head','readout')]:
            assert exact[name]['score']['hits']==s['methods'][oldname]['all']['hits']
        assert load('bridge.json')[m]['old_exact']
        lift=load('lift.json')[m]
        assert lift['old_exact'] and lift['min_slack']>0 and lift['max_residual']<1.e-8
        packed=load('precision.json')[m]['3_2']
        for n in ('6','30'):
            for a,b in zip(lift[n],packed[n],strict=True):
                dense=a['0.0001']['float64']
                assert dense['hits']==b['hits']==a['ridge_hits']
                assert dense['flips']==b['flips']==0
                assert dense['sufficient']==b['sufficient']==360
    print('Checked digests, analytic edits, replay, routing, derivative parity and lifted scores.')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    check()
