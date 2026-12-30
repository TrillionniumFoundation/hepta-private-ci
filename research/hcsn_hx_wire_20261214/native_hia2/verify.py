"""Check retained HIA evidence offline. Optionally replay real native grids."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import statistics

from .bounds import certify
from .generate import ROOT, Q, build, workload, wire
from .loop import training_program


def content(name):
    return json.loads((ROOT/(name+'.json')).read_text())


def check():
    if not __debug__:
        raise RuntimeError('run with assertions enabled')
    svc,images = content('service'),content('build')
    for key,path in [('assembly','hx2.hia'), ('workload','workload.json'),
                     ('objective','../hia/objective.json'),('cost_policy','../hia/cost_policy.json')]:
        assert sha256((ROOT/path).read_bytes()).hexdigest()==svc[key+'_sha256']
    assert svc['admission']['claim']=='core_admission' and svc['admission']['status']=='proved'
    assert not svc['emit']['adopted']
    primary=images['hx2']
    assert svc['core_sha256']==primary['core_sha256']
    assert svc['emit']['native_sha256']==primary['artifact_sha256']
    assert svc['assembly_sha256']==primary['assembly_sha256']
    for record in images.values():
        assert record['claims']['direct_machine_code'] and not record['claims']['fallback_used']
    poly=content('fit')
    certify(poly)
    asm=build(poly)
    assert asm==(ROOT/'hx2.hia').read_text()
    assert wire(workload(asm))==(ROOT/'workload.json').read_text()
    assert {c['function'] for c in workload(asm)['cases']}==set(primary['exports'])
    for name,s in [('loop',8),('unscaled',1)]:
        assert sha256(training_program(s).encode()).hexdigest()==images[name]['assembly_sha256']
    m=content('memory')
    assert m['program_sha256']==images['loop']['artifact_sha256']
    assert [r['seed'] for r in m['runs']]==[0,1,2]
    for row,error in zip(m['runs'],[189,117,None],strict=True):
        if error is None:
            assert row['unscaled_failure'] is None
        else:
            assert row['unscaled_failure']['category']=='adjoint'
            assert row['unscaled_failure']['step_zero_based']==error
        assert [c['steps'] for c in row['trace']]==[0,1,16,64,128,256]
        assert all(c['prediction_changes']==0 and c['max_logit_diff']<5e-6 for c in row['trace'])
        assert row['trace'][-1]['train_correct']==row['trace'][-1]['heldout_correct']==8
    a,b,f = map(content,['native','control','float'])
    assert a['matched_control'] and a['native_sha256']==primary['artifact_sha256']
    assert a['grid']==b['grid'] and a['grid']['contact']==[0,Q,0,0]
    assert max(a['grid']['call_panic_dc_dp'])<2e-6
    assert a['backend']=='hia_direct' and b['backend']=='cpp_control' and f['backend']=='flow_fp64'
    count=0
    expected=[(name,s) for name in ('digits','audio') for s in [13,41,97,211,373]]
    for ra,rb,rf,e in zip(a['runs'],b['runs'],f['runs'],expected,strict=True):
        for r in (ra,rb,rf):
            assert (r['dataset'],r['seed'])==e
            assert r['epochs']==len(r['train_curve'])==30
            assert r['test']['correct']/r['test']['n']==r['test']['accuracy']
            assert r['chosen']==ra['chosen'] and r['test']['correct']==ra['test']['correct']
        for key in ('steps_sha256','outputs_sha256','gradients','train_curve','test','dev'):
            assert ra[key]==rb[key]
        assert len(ra['gradients'])==3
        for g in ra['gradients']:
            assert g['params']['max']<3e-6 and g['inputs']['max']<2e-7
            assert g['q27_fd_error']<3e-7 and g['float_fd_error']<3e-11
        count+=(23 if e[0]=='digits' else 10)*30
    assert count==4950
    for dataset in ('digits','audio'):
        rows=lambda obj:[r for r in obj['runs'] if r['dataset']==dataset]
        print(dataset, 'accuracy', statistics.mean(r['test']['accuracy'] for r in rows(a)),
              'CPU seconds, HIA/C++/FP64',
              [statistics.median(r['cpu_seconds'] for r in rows(o)) for o in (a,b,f)])
    print('verified',count,'recorded optimization steps, 17 exports and two-cell loop')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--images',type=Path)
    args=parser.parse_args()
    check()
    if args.images:
        from .adapter import Engine
        from .benchmark import HASH,grids
        from .memory import run
        e=Engine(args.images/'hx2.so',HASH)
        assert grids(e)['digest']==content('native')['grid']['digest']
        actual=run(args.images)
        for old,new in zip(content('memory')['runs'],actual['runs'],strict=True):
            assert old['unscaled_failure']==new['unscaled_failure']
            assert [x['hash'] for x in old['trace']]==[x['hash'] for x in new['trace']]
        print('verified retained hashes against three local HIA images')
