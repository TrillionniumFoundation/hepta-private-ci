"""Verify A-contract enclosures, deterministic programs and retained evidence."""
import argparse
from hashlib import sha256
from pathlib import Path
import json

from native_hia2.generate import Q, ROOT as BASE, build,wire,workload
from native_hia2.bounds import certify
from native_hia2.loop import training_program
from .certificate import proof,ROOT


def get(name):
    return json.loads((ROOT/(name+'.json')).read_text())


def check():
    if not __debug__:
        raise RuntimeError('use assertions')
    d,m,meta,poly,c=[get(n) for n in ('train','memory','build','fit','certificate')]
    assert c==proof()
    assert meta['contract']['invariant']==json.loads(json.dumps(certify(poly),default=float))
    assert meta['contract']['panel']=='A'
    assert abs(meta['contract']['q']-meta['contract']['contact_slope_coefficient'])<1e-14
    assert meta['bridge_sha256']==sha256((BASE/'bridge.cpp').read_bytes()).hexdigest()
    images=meta['images']
    assert d['cell_sha256']==images['cell']['artifact_sha256']
    assert m['loop_sha256']==images['loop']['artifact_sha256']
    for name,scale in [('cell',0),('loop',8),('unscaled',1)]:
        cell=build(poly).splitlines()
        if scale:
            cell[0]='hia-asm.v1 hepta.hia.program.v8 debt_A_memory'
            cell[1]='exports(hx2_train)'
            src=training_program(scale)
            asm='\n'.join(cell)+'\n'+src[src.index('fn hx2_train('):]
        else:
            cell[0]='hia-asm.v1 hepta.hia.program.v8 debt_A_cell'
            asm='\n'.join(cell)+'\n'
            assert sha256(wire(workload(asm)).encode()).hexdigest()==meta['workload_sha256']
        props=images[name]
        assert props['assembly_sha256']==sha256(asm.encode()).hexdigest()
        assert props['claims']['direct_machine_code'] and not props['claims']['fallback_used']
        assert props['artifact_sha256']!=json.loads((BASE/'build.json').read_text())['hx2']['artifact_sha256']
    assert d['grid']['contact']==[0,Q,0,0] and d['grid']['n']==131139
    for k,typ in enumerate(('call','panic')):
        assert d['grid']['maxima'][k]<=float(c['channels'][typ]['q27_value'])
        assert d['grid']['maxima'][k+2]<=float(c['channels'][typ]['q27_derivative'])
    assert d['grid']['loss_errors_vs_double_hit']>.06
    assert d['grid']['price_error']<5.1e-9 and d['grid']['wrong_slope_signs']==0
    pairs=[(name,seed) for name in ('digits','audio') for seed in (13,41,97,211,373)]
    count=n=0
    for row,pair in zip(d['runs'],pairs,strict=True):
        assert pair==(row['task'],row['seed'])
        a,b=row['hia'],row['fp64']
        assert a['chosen']==b['chosen'] and len(a['train_curve'])==len(b['train_curve'])==30
        assert a['steps']==b['steps'] and a['test']['correct']==b['test']['correct']
        assert a['predictions_sha256']==b['predictions_sha256'] and row['changed']==0
        assert len(a['gradients'])==3 and row['logit_delta']['max']<.0006
        for grad in a['gradients']:
            assert grad['gradients']['max']<2.06e-6 and grad['inputs']['max']<1.43e-7
            assert grad['fd_error']<3.1e-7 and grad['fp64_fd_error']<4.1e-11
        count+=a['steps']
        n+=a['test']['n']
    assert (count,n)==(4950,9000)
    for row,t in zip(m['runs'],(165,101,None),strict=True):
        if t is not None:
            failure=row['unscaled_failure']
            assert failure['step_zero_based']==t and failure['category']=='adjoint'
        else:
            assert row['unscaled_failure'] is None
        assert [r['steps'] for r in row['trace']]==[0,1,16,64,128,256]
        assert all(r['changed']==0 and r['weight_max']<8e-7 for r in row['trace'])
        assert row['trace'][-1]['heldout_correct']==row['trace'][-1]['train_correct']==8
    print('Contract A verified: analytic bounds, three program hashes, 4950 steps, 9000 classifications.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--images',type=Path)
    opts=parser.parse_args()
    check()
    if opts.images:
        from .train import DebtEngine,grid
        from .memory import run
        from .model import fit,sources
        assert get('fit')==fit()
        for name,code in sources(get('fit')).items():
            assert sha256(code.encode()).hexdigest()==get('build')['images'][name]['assembly_sha256']
        assert grid(DebtEngine(opts.images))['sha256']==get('train')['grid']['sha256']
        orig=get('memory')['runs']
        replay=run(opts.images)['runs']
        for a,b in zip(orig,replay,strict=True):
            assert a['unscaled_failure']==b['unscaled_failure']
            assert [r['hash'] for r in a['trace']]==[r['hash'] for r in b['trace']]
        print('Native grid and 756 scalar projections reproduced.')
