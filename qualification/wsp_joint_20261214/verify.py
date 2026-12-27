"""Check all released bytes and re-evaluate non-private tests.
With all three optional archives, rebuild the screening and key analytic decisions too.
No request for data, deployment or live machine access occurs.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
ENV={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
ENV.pop('PRICE_INPUT',None)
ENV.pop('PYTHONOPTIMIZE',None)


def obj(name):
    return json.loads((ROOT/name).read_bytes())


def run(*cmd):
    return subprocess.check_output([sys.executable,'-B',*map(str,cmd)],cwd=ROOT,env=ENV)


def check(args):
    checks=0
    seen=set()
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split('  ',1)
        absolute=(ROOT/name).resolve()
        if ROOT not in absolute.parents or absolute in seen:
            raise ValueError('unexpected manifest entry')
        seen.add(absolute)
        if hashlib.sha256(absolute.read_bytes()).hexdigest()!=expected:
            raise ValueError('digest drift in '+name)
        checks+=1
    print('SHA256',checks,flush=True)
    assert json.loads(run('replication/verify.py'))==obj('replication/summary.json')
    print('blind and table checks passed')
    print('local vs Colab',run('cloud/check_seeds.py').decode().strip())
    print('archived SCAN validation candidates',json.loads(run('cloud/check_scan.py'))['validations'])
    run('frontier/test_planner.py')
    run('price/test_price.py')
    assert json.loads(run('cloud/scan_extension.py'))==obj('cloud/scan_out.json')
    assert json.loads(run('cloud/scan_update.py','cloud/scan_masked_receipts.json'))==obj('cloud/scan_masked_comparison.json')
    assert json.loads(run('cloud/scan_pairs.py','cloud/scan_receipts.json','cloud/scan_masked_receipts.json'))==obj('cloud/scan_margins.json')
    assert json.loads(run('cloud/scan_fixed.py','cloud/scan_masked_receipts.json'))==obj('cloud/scan_fixed_C.json')
    assert json.loads(run('cloud/scan_timing.py'))==obj('cloud/scan_timing_summary.json')
    assert json.loads(run('frontier/offsets.py'))['tests']==obj('frontier/offsets.json')['tests']
    off=obj('frontier/offset_check.json')['trials']['selected']['unrounded']['CF']
    assert off['passes']==12 and off['puts']==4 and off['calls']==0 and max(off['remove_1'])<0
    assert all(x['mask']==[15,15] for x in obj('frontier/offset_native.json')['scenarios'])
    for command,report in [('scan_update','comparison'),('scan_fixed','fixed'),('scan_match','matched')]:
        assert json.loads(run('cloud/'+command+'.py','cloud/scan_extended_receipts.json'))==obj('cloud/scan_extended_'+report+'.json')
    assert json.loads(run('cloud/scan_pairs.py','cloud/scan_receipts.json','cloud/scan_extended_receipts.json'))==obj('cloud/scan_extended_bounds.json')
    state=obj('frontier/state_offset.json')
    assert state['validation']==dict(scalar_paths=800,payment_panels=320)
    assert sum(v['representative_points'] for v in state['arms'].values())==2536632
    assert all(v['CF_joint_all_clocks']==0 for v in state['arms'].values())
    assert [b['zero_upper'] for b in obj('price/reachable.json')['bounds']]==[24,24,24,24,0,0]
    r=obj('frontier/rights.json')
    assert json.loads(run('frontier/rights.py'))['checks']==r['test_checks']
    joint=obj('frontier/joint.json')
    assert r['shared_subset_sizes']==[joint['C']['robust'],joint['F_oracle']['globally_distinct']]
    assert r['F_from_C']['nominal_complete']==0 and r['F_oracle']['joint']>0
    native=obj('frontier/agent.json')
    price=obj('price/results/summary.json')
    geom=obj('family/geometry.json')
    pre=obj('preflight.json')
    assert native['data_binding']['source_sha256']==price['final_source']==geom['source']
    circuit=obj('price/circuit.json')
    assert circuit['source_sha256']==geom['source'] and circuit['previews']==circuit['reverted']==12
    comp=circuit['raw']['direct_both_minus_adam_pair_both']
    assert max(comp['max_losses_after_removing_2'])<0
    assert min(circuit['raw']['direct_both_minus_prior76']['min_all'][:2])>0
    assert geom['inverse'] and geom['n']==obj('family/ceiling.json')['n']
    assert price['rollbacks']==price['n_previews'] and not price['eligible']
    assert (native['decision']=='retain_original' and native['native_empty_patch']
            and native['native_common_count']==0 and native['source_verified']
            and not native['deployment_authorized'] and native['live_writes']==0)
    assert len(native['review'])==native['proposal_count']==21
    assert all(x['reverted'] and x['all_condition_mask']!=0 for x in native['review'])
    assert not pre['live_permission'] and not pre['training_jobs_launched']
    assert [c['decision'].startswith('skip_') for c in pre['cases']]==[True]*7+[False]*6
    assert pre['evidence']['completed_margin']==price['completed_min']
    assert pre['evidence']['raw_oracle_nll_gap']==obj('family/ceiling.json')['raw']['oracle_minus_prior_all_rows_worst']
    print('identity, preflight, state, inverse and no-promotion checks passed',flush=True)
    if args.replay:
        r14,r15,host=[p.resolve(strict=True) for p in args.replay]
        assert json.loads(run('preflight.py',r14,r15,host))==pre
        print(run('price/calibrated_check.py',r14).decode().strip(),flush=True)
        assert json.loads(run('price/circuit.py',r14/'WSP12/review/source'))==circuit
        packet=native['data_binding']['packet_sha256']
        assert json.loads(run('frontier/agent.py',r14/'R13',host/'target/wsp19-forward','--pin',packet))==native
        assert json.loads(run('frontier/rights.py',r14/'R13'))==r
        for n in ['offsets','offset_check','offset_panels','offset_timing','walk','state_offset','offset_native']:
            extra=[host/'target/wsp19'] if n=='offset_native' else []
            assert json.loads(run('frontier/'+n+'.py',r14/'R13',*extra))==obj('frontier/'+n+'.json'),n
        print('controlled replay matched including native packet, rights and offset interventions')


if __name__=='__main__':
    if not __debug__: raise SystemExit('Run with assertions enabled')
    parser=argparse.ArgumentParser()
    parser.add_argument('--replay',type=Path,nargs=3,metavar=('R14','R15','WSP19'))
    check(parser.parse_args())
