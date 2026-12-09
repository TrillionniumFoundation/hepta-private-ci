#!/usr/bin/env python3
"""Independent exact boundary checks; no model, user sample or optimizer."""
from fractions import Fraction as F
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
SOURCE=HERE/'source_v1_b6ab7330'

def sha(raw):return hashlib.sha256(raw).hexdigest()
def write(out,name,value):
    with (out/name).open('x') as stream:stream.write(json.dumps(value,indent=2,allow_nan=False)+'\n')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True,help='New create-only review output directory')
    args=parser.parse_args();out=args.out.absolute();out.mkdir(parents=True,exist_ok=False)
    watched={n:(SOURCE/n).read_bytes() for n in ('contract.py','test_contract.py','DERIVATION_AND_INTEGRATION.zh-CN.md')}
    assert sha(watched['contract.py'])=='b6ab7330f9a6f7ee96ad1499b04a718799b3c82ac9b4422f6023582c70a34fb3'
    spec=importlib.util.spec_from_file_location('reviewed_sufficient_contract',SOURCE/'contract.py')
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    exec(compile(watched['contract.py'],str(SOURCE/'contract.py'),'exec'),module.__dict__)
    c=module.coordinate_contract(encoder_sha256='1'*64,feature_schema_sha256='2'*64,
        output_schema_sha256='3'*64,scope='independent-exact-control-only',
        feature_dim=1,output_dim=1,ridge_lambda=1)
    impossible=module.Batch(module.digest(c),'rank-too-high',('one-declared-id',),1,
        ((F(1),),),((F(0),),),((F(1),),))
    a=module.Ledger(c);accepted=a.add(impossible)
    assert accepted=='ADDED'
    # A one-row [x,y] moment has rank at most one and determinant zero.
    # [[1,0],[0,1]] instead has determinant one, despite being PSD.
    row_claim={'n_declared_rows':1,'joint_matrix':[['1','0'],['0','1']],
        'joint_determinant':'1','joint_rank':2,'maximum_rank_for_one_real_row':1,
        'accepted_by_psd_only_validator':True,
        'returned_certificate':a.certificate(a.fit()),
        'not_a_counterexample_to_abstract_quadratic_residual_bound':True}
    limit=10**18
    c2=module.coordinate_contract(encoder_sha256='1'*64,feature_schema_sha256='2'*64,
        output_schema_sha256='3'*64,scope='independent-exact-control-only',
        feature_dim=1,output_dim=1,ridge_lambda=F(1,limit))
    b=module.Ledger(c2)
    b.add(module.from_rows(c2,'bounded-real-rows',('actual-control-row',),[[F(1,limit)]],[[1]]))
    optimum=b.fit();expected=F(limit,limit+1)
    assert optimum==((expected,),)
    A,B=b.normal_equation()
    residual=module.add(module.mul(A,optimum),module.scale(B,F(-1)))
    assert residual==((F(0),),)
    rejected=None
    try:b.certificate(optimum)
    except ValueError as exc:rejected=str(exc)
    assert rejected=='INPUT_RATIONAL_BOUND'
    candidate_bound={'x':str(F(1,limit)),'y':'1','lambda':str(F(1,limit)),
        'exact_optimum':str(expected),'normal_equation_residual':'0',
        'all_original_inputs_within_declared_bound':True,
        'fit_succeeds_but_certificate_fit_rejected':rejected,
        'classification':'Completeness restriction from reusing row-input bounds for candidate weights.'}
    test=subprocess.run([sys.executable,'-B','test_contract.py','-v'],cwd=SOURCE,capture_output=True,text=True)
    (out/'ORIGINAL_TEN_TESTS_INDEPENDENT_LOG.txt').write_text(test.stdout+test.stderr)
    assert test.returncode==0
    assert all((SOURCE/n).read_bytes()==raw for n,raw in watched.items())
    result={'schema':'hepta-fixed-statistics-independent-boundary-review-v1',
        'reviewed_source_sha256':{name:sha(raw) for name,raw in watched.items()},
        'original_ten_exact_controls_passed':True,
        'residual_gap_derivation_correct_under_A_psd_plus_positive_lambda':True,
        'psd_only_does_not_certify_row_realizability':row_claim,
        'bounded_weight_validator_is_not_complete_for_all_admitted_rows':candidate_bound,
        'new_model_calls':0,'bp_calls':0,'user_or_fresh_task_samples':0,
        'source_modified':False,'production_security_or_consensus_claim':False}
    write(out,'INDEPENDENT_BOUNDARY_RESULT.json',result)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
