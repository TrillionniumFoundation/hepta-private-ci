#!/usr/bin/env python3
"""Independent exact verification of two v1 findings against frozen v2.

No model, optimizer, new user sample or native invocation is used.
"""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent.parent/'sufficient_statistics'
PINS={
    'contract.py':'730e8d0cfdec38ca185e851796d03b63c6a41f3cc4ccde877294897570b3a88a',
    'test_contract.py':'4195b7114ca8914e62dd80b41072e45babc0ea60af6ec392ba2b667cf52ba33f',
    'DERIVATION_AND_INTEGRATION.zh-CN.md':'464b4396d1d8bccde784ddad0fd34933dc434da2302366272f4fa56bafebe7ca',
}


def sha(raw):return hashlib.sha256(raw).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();out=args.out.absolute();out.mkdir(parents=True,exist_ok=False)
    original={name:(SOURCE/name).read_bytes() for name in PINS}
    assert {name:sha(raw) for name,raw in original.items()}==PINS
    spec=importlib.util.spec_from_file_location('independently_reviewed_statistics_v2',SOURCE/'contract.py')
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m
    exec(compile(original['contract.py'],str(SOURCE/'contract.py'),'exec'),m.__dict__)
    def contract(lam=1):
        return m.coordinate_contract(encoder_sha256='1'*64,feature_schema_sha256='2'*64,
            output_schema_sha256='3'*64,scope='independent-original-boundaries-only',
            feature_dim=1,output_dim=1,ridge_lambda=lam)
    c=contract()
    impossible=m.Batch(m.digest(c),'same-original-rank-counterexample',('one-declared-id',),1,
        ((F(1),),),((F(0),),),((F(1),),))
    rejected=None
    try:m.Ledger(c).add(impossible)
    except ValueError as exc:rejected=str(exc)
    assert rejected=='MOMENT_RANK_EXCEEDS_DECLARED_ROWS'
    assert m.psd_rank(((F(1),F(0)),(F(0),F(1))))==2
    # This remains a necessary real-moment check, not rational-row provenance.
    rational_boundary=replace(impossible,batch_key='real-not-rational-boundary',g=((F(2),),),yy=((F(0),),))
    real=m.Ledger(c);assert real.add(rational_boundary)=='ADDED'
    certificate=real.certificate(real.fit())
    assert certificate['rational_row_realizability_claim'] is False
    # Re-run the original independently found example, distinct from the
    # producer's additional lambda=10**18, x=y=1 example.
    limit=10**18;c2=contract(F(1,limit));ledger=m.Ledger(c2)
    ledger.add(m.from_rows(c2,'same-original-derived-denominator',('bounded-row',),[[F(1,limit)]],[[1]]))
    optimum=ledger.fit();assert optimum==((F(limit,limit+1),),)
    fixed_certificate=ledger.certificate(optimum)
    assert fixed_certificate['exact_normal_equation'] is True
    assert fixed_certificate['empirical_objective_gap_upper_bound']=='0'
    bounded=False
    try:m.from_rows(c2,'must-remain-rejected',('oversized-input',),[[F(1,limit+1)]],[[1]])
    except ValueError as exc:bounded=str(exc)=='INPUT_RATIONAL_BOUND'
    assert bounded
    test=subprocess.run([sys.executable,'-B','test_contract.py','-v'],cwd=SOURCE,capture_output=True,text=True)
    (out/'TWELVE_CONTROLS_INDEPENDENT_LOG.txt').write_text(test.stdout+test.stderr)
    assert test.returncode==0 and 'Ran 12 tests' in test.stderr
    assert all((SOURCE/name).read_bytes()==raw for name,raw in original.items())
    result={
        'schema':'hepta-fixed-statistics-independent-v2-repair-review',
        'source_sha256':PINS,'reviewer_sha256':sha(Path(__file__).read_bytes()),
        'original_rank_counterexample_rejected':rejected,
        'joint_rank':2,'declared_rows':1,
        'original_derived_weight_counterexample':{
            'x':str(F(1,limit)),'y':'1','lambda':str(F(1,limit)),
            'exact_optimum':str(optimum[0][0]),'v2_certificate':fixed_certificate,
            'original_row_bounds_still_enforced':bounded},
        'real_but_not_rational_one_row_boundary_preserved':{
            'n':1,'G':'2','H':'0','C':'0','necessary_checks_accepted':True,
            'rational_row_realizability_claim':False},
        'original_twelve_controls_passed':True,'source_unchanged_before_after':True,
        'residual_gap_bound_valid_for_declared_PSD_quadratic_and_positive_lambda':True,
        'independent_authenticity_privacy_native_or_generalization_proof':False,
        'new_model_calls':0,'bp_calls':0,'native_calls':0,'new_task_samples':0,
    }
    with (out/'INDEPENDENT_V2_REPAIR_RESULT.json').open('x') as f:
        json.dump(result,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n')
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':main()
