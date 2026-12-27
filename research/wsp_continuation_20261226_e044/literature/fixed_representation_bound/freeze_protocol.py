"""Freeze fixed source/input identities; never read or execute the checkpoint."""
import argparse
import ast
import datetime
import hashlib
import json
from pathlib import Path


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-root',type=Path,required=True)
    args=parser.parse_args()
    here=Path(__file__).resolve().parent
    for name in ('qualify_alias_bound.py','bounded_run.py','freeze_protocol.py'):
        ast.parse((here/name).read_bytes(),filename=name)
    sources={name:pin((args.source_root/name).read_bytes()) for name in ('joint_deploy.py','joint_task.py','legacy_task.py')}
    protocol={'schema':'hepta-fixed-representation-global-upper-bound-protocol-v1',
        'frozen_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'qualification_source':pin((here/'qualify_alias_bound.py').read_bytes()),
        'launcher_source':pin((here/'bounded_run.py').read_bytes()),
        'preparation_source':pin(Path(__file__).read_bytes()),
        'fixture':pin((here/'FIXTURE.json').read_bytes()),'upstream_sources':sources,
        'method_document':pin((here/'METHOD.zh.md').read_bytes()),
        'checkpoint':{'bytes':172222,'sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'},
        'checkpoint_access':'one read of existing pinned full E6, static parameter arithmetic only; no checkpoint copy published',
        'qualification_budget':{'attempts':1,'CPU_seconds':[8,8],'whole_child_wall_seconds':15,'AS_bytes':256<<20,'FSIZE_bytes':2<<20},
        'fixed_qualification_cases':{
            'two_root_alias_example':'mu=(1/2,1/2), rewards=((1,0),(0,1)), one alias class, one inclusive call',
            'risk':'beta=1/4, tail=1/20, cost=1/100; global loss support {-1,0}',
            'policies':'enumerate the 4 fixed state-action choices, of which 2 are alias-constant',
            'expected_alias_J':'49/100','expected_full_state_J':'31/25','expected_gap':'3/4',
            'LP_certificates':'for each eta use exact explicit primal/dual witnesses at M=(1/2,1/2) and M=(1,1); no LP/MILP solver',
            'negative_controls':['missing dual class term rejected','eta=0 alone fails as a global upper bound','baseline occupancy on a two-node DAG excludes a legal newly reached state'],
            'M_verification':'exact reverse hitting-probability DP on the fixed toy DAGs, not baseline occupancy',
            'E6_checks':['exact zero fee column 3','nonzero belief-row coefficients','all-head zero-column scan','exact rational rank and nonzero minor witness','all 1128 hidden affine row pairs equal/opposite scan','constant-row scan'],
            'E6_rank':'computed rather than assumed; finite binary64 coefficients interpreted exactly as rationals; minor determinant verified both by elimination and Leibniz sum'},
        'prohibited_actions':['read v6 TRAIN/selection/TEST','generate random worlds','fit/edit weights','Actor forward','LP/MILP solver','broker/network/production action','install dependencies'],
        'allowed_imports':'Python standard library only; no numpy/scipy/torch or scientific Actor modules',
        'claims':'finite synthetic certificate qualification and pinned static structure; no numerical real-E6 global upper bound, policy improvement, or full network irreducibility claim',
        'model_bytes_read_during_preparation':0,'new_worlds_during_preparation':0,'scientific_execution_during_preparation':0}
    raw=(json.dumps(protocol,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    with (here/'PROTOCOL.json').open('xb') as stream:stream.write(raw)
    print(json.dumps({'protocol':pin(raw),'qualifier':protocol['qualification_source'],'model_read':0,'new_science':0}))


if __name__=='__main__':main()
