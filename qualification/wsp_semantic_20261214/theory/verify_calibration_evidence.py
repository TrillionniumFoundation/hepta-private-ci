"""Independently check only public aggregate calibration receipts.

This does not rerun the private checkpoint or reconstruct individual margins.
The native producer performed exact Fraction certificates on private rows.
This verifier checks aggregate identities, scope and scalar Brier/KKT algebra.
"""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import math

NATIVE_SHA='9597f09f77d96414666a521ace9e59eddcf6ae12ef2fd9c506a5cc0825bcaa80'
B200_SHA='bc331250b754885ab4c8c8de1d3c08521b2bba96bd00a3d4dc6d8e0d521c4fc6'


def read(path, expected):
    raw=path.read_bytes()
    assert sha256(raw).hexdigest()==expected, str(path)
    return json.loads(raw)


def verify(native_path, b200_path):
    native=read(native_path,NATIVE_SHA)
    b200=read(b200_path,B200_SHA)
    arms=native['arms']
    assert len(arms)==31 and native['candidate_image_identity_checks']==31
    assert native['weight']>0
    assert [a['candidate_index'] for a in arms]==list(range(31))
    assert arms[0]['candidate_sha256']==native['source_adapter_sha256']
    assert all(a['valid_original_profile_source']==(i==0) for i,a in enumerate(arms))
    for a in arms:
        assert a['rows']==a['exact_observed_residual_margin_certified_rows']==935
        assert a['total_direction_flips']==a['exact_raw_threshold_ties']==0
        assert set(a['phase_flips'])=={'B','C','F'} and not any(a['phase_flips'].values())
        assert a['raw_threshold_matches_native_report'] is True
        assert a['raw_threshold_native_report_error']==0
    physical=native['deployment_f32_probability_check']
    assert physical['path_present'] and physical['row_alignment_verified']
    for name in ['original','combined_native_f64_to_calibrated_deployment_f32']:
        a=physical[name]
        assert a['rows']==a['exact_observed_residual_margin_certified_rows']==935
        assert a['total_direction_flips']==a['exact_raw_threshold_ties']==0
    assert physical['original']['native_f64_vs_deployment_f32_raw_partition_flips']==0
    assert native['independent_formula_exact_checks']==31*935+2*935
    assert b200['original_profile_id']==native['calibration_profile_id']
    assert b200['original_profile_canonical_sha256']==native['calibration_profile_canonical_sha256']
    assert b200['candidate_metadata_sha256']==native['candidate_metadata_sha256']
    for key in ['original_production_refit_exact','original_32_apply_exact',
                'profiles_frozen_before_C_F_evaluation','previous_failed_report_profiles_exact',
                'fixed_models_no_new_selection','C_F_is_reused_history',
                'source_files_unchanged','in_memory_original_scorer_restore_exact']:
        assert b200[key] is True,key
    for key in ['C_F_used_for_fit','neural_training_performed','production_profile_modified',
                'production_eligible','full935_encoder_fresh']:
        assert b200[key] is False,key
    assert b200['B_rows']==200 and b200['original_training_rows']==32
    assert set(b200['original_32_numerical_fields_exact'])=={
        'real_target_class_counts','train_prior_probs','mean_training_raw_probs',
        'model_weight','model_weight_max','quadratic_numerator','quadratic_denominator'}
    rows=[]
    for name,a in b200['calibration_statistics'].items():
        weight,maximum,n,d=(a[k] for k in ['model_weight','model_weight_max',
                                          'quadratic_numerator','quadratic_denominator'])
        assert all(math.isfinite(x) for x in [weight,maximum,n,d])
        assert 0<=weight<=maximum<=1 and d>=0
        expected=min(maximum,max(0,n/d)) if d else 0
        assert weight==expected
        derivative=2*(weight*d-n)/200
        violation=max(0,-derivative) if weight==0 else max(0,derivative) if weight==maximum else abs(derivative)
        assert violation<1e-12 and abs(violation-a['KKT_violation'])<1e-12
        polynomial=a['B_brier_prior']+(-2*weight*n+weight*weight*d)/200
        assert abs(polynomial-a['B_brier_calibrated'])<1e-12
        assert a['B_brier_calibrated']<=a['B_brier_prior']+1e-12
        rows.append(dict(model=name,weight=weight,maximum=maximum,
            positive_slope_requirement_satisfied=weight>0,
            scalar_KKT_violation=violation,
            B_brier=a['B_brier_calibrated'],
            F_metrics=b200['models'][name+'_B200_calibrated']['F']))
    assert b200['calibration_statistics']['original']['model_weight']==0
    assert b200['models']['original_B200_calibrated']==b200['models']['B_Laplace1_prior']
    # Keep only whole-partition public scalars, not dated or individual records.
    for row in rows:
        row['F_metrics']={k:row['F_metrics'][k] for k in ['valid_labels','hits','nll_day','brier']}
    return dict(schema='hepta.wsp.calibration-aggregate-independent-check.v1',
        source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        inputs=dict(native_sha256=NATIVE_SHA,B200_sha256=B200_SHA),
        scope='Checks already-produced public aggregate receipts and scalar optimality algebra; no independent private-row or new checkpoint forward.',
        frozen_v8=dict(weight=native['weight'],native_candidates=31,native_rows=31*935,
            certified_rows=sum(a['exact_observed_residual_margin_certified_rows'] for a in arms),
            flips=0,raw_threshold_ties=0,
            largest_observed_residual=max(a['maximum_affine_observed_residual'] for a in arms),
            formula_exact_checks=native['independent_formula_exact_checks'],
            deployment_original=physical['original'],
            native_to_deployment=physical['combined_native_f64_to_calibrated_deployment_f32']),
        B200=dict(rows=200,models=rows,profiles_frozen_before_C_F=True,
            production_eligible=False,original_equals_Laplace1=True,
            F_Laplace1={k:b200['models']['B_Laplace1_prior']['F'][k]
                        for k in ['valid_labels','hits','nll_day','brier']},
            F_Jeffreys05={k:b200['models']['B_Jeffreys05_prior']['F'][k]
                         for k in ['valid_labels','hits','nll_day','brier']}),
        limitations=['The 30 edited native arms use an identity-incompatible fixed original profile only as interventions.',
                     'The 224 native B input rows and the 200 B rows with valid class labels have different roles.',
                     'The exact positive-slope theorem does not cover original B200 lambda=0.',
                     'Brier-family optimality does not imply NLL, market return, or future partition guarantees.',
                     'F has prior exploratory reuse; no model was selected or recalibrated using it here.'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',type=Path,required=True)
    p.add_argument('--b200',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path(__file__).with_suffix('.json'))
    args=p.parse_args();report=verify(args.native,args.b200)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(args.output),native_certified=report['frozen_v8']['certified_rows'],
                         B200_scalar_solutions=len(report['B200']['models'])),allow_nan=False))
