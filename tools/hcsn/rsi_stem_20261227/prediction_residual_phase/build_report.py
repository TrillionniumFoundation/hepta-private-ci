"""Aggregate already frozen results; never reads records, features or test data."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def run(args):
    source,destination=Path(args.input),Path(args.output)
    destination.mkdir(parents=True,exist_ok=True)
    def read(name):
        return json.loads((source/name).read_text())
    plan=read('plan.json')
    reports={arm:read('report_'+arm+'.json') for arm in ('all','initial_body')}
    selections={arm:read('selection_'+arm+'.json') for arm in ('all','initial_body')}
    selections['raw_input8']=read('raw_selection.json')
    raw=read('raw_report.json')
    runtime=read('runtime_verification.json')
    metrics={key:reports['all']['external_development']['metrics'][name] for key,name in
        [('persistence','zero_residual_persistence'),('training_mean','training_mean_residual')]}
    metrics['raw_input8']=raw['metrics']['development']
    for arm in ('all','initial_body'):
        metrics[arm+'_residual']=runtime['arms'][arm]['actual_runtime_metrics']
        metrics[arm+'_old_level_head']=reports[arm]['external_development']['metrics']['parent_level_head']
    def compare(left,right):
        return {key:dict(absolute_difference=metrics[left][key]-metrics[right][key],
            relative_change_percent=100*(metrics[left][key]/metrics[right][key]-1)) for key in ('mse','raw_mse','mae')}
    rankings=[]
    for arm,selection in selections.items():
        for rank,(candidate,row) in enumerate(sorted(selection['candidate_scores'].items(),key=lambda item:item[1]['mse']),1):
            rankings.append(dict(arm=arm,rank=rank,candidate=candidate,selected=candidate==selection['selected'],
                cv_mse=row['mse'],validation_transition_presentations=row['rows'],
                fold_1_mse=selection['folds'][0]['scores'][candidate],
                fold_2_mse=selection['folds'][1]['scores'][candidate],
                fold_3_mse=selection['folds'][2]['scores'][candidate]))
    result=dict(schema=plan['schema'],dataset_sha256=plan['dataset_sha256'],normalization_digest=plan['normalization_digest'],
        bases=plan['bases'],partitions=plan['partitions'],folds=plan['folds'],
        parent_exposed_windows=plan['parent_exposed_windows'],parent_exposed_unique_pairs=plan['parent_exposed_unique_pairs'],
        reference_body_initial_tensors_verified=plan['reference_body_initial_tensors_verified'],
        external_development_metrics=metrics,comparisons={
            'all_vs_persistence':compare('all_residual','persistence'),
            'initial_body_vs_persistence':compare('initial_body_residual','persistence'),
            'all_vs_initial_body':compare('all_residual','initial_body_residual'),
            'all_vs_raw_input8':compare('all_residual','raw_input8')},
        candidates=rankings,
        costs={arm:dict(feature_forward_and_chunk_storage_seconds=reports[arm]['feature_seconds'],
            fit_and_cpu_evaluate_seconds=reports[arm]['elapsed_fit_and_evaluate_seconds']) for arm in reports},
        raw_input8_fit_and_evaluate_seconds=raw['seconds'],
        finish_materialization_and_full_runtime_verification_seconds=runtime['total_materialization_and_verification_seconds'],
        cost_scope='Recorded stage wall times; excludes interpreter/device initialization. Concurrent host load differs; not a throughput benchmark.',
        materializations={arm:read('materialization_'+arm+'.json') for arm in reports},
        runtime_numeric_profile=runtime,
        claims=dict(external_development_used_for_selection=False,external_test_used=False,
            foundation_quality_established=False,robust_learned_body_advantage_established=False,
            hcsn_specific_advantage_established=False,last_window_position_forecast_validated=False,
            raw_input8_coefficients_nominal=36,raw_input8_action_columns_zero_at_supervised_positions=True),
        qualifications=['Shared parent normalization and representations make CV conditional retrospective selection.',
            'Repeated windows and timestamp pairs are correlated; no independence or significance claim.',
            'No matched historical-lag, random-MLP or other SSM architecture baseline was evaluated.',
            'Prediction objective is squared error; MAE and per-coordinate regressions are retained in the report.',
            'Only observed transitions at positions 0..22 are supervised; no target after the last event.'])
    text=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    (destination/'COMPARISON.json').write_text(text)
    with open(destination/'candidate_rankings.csv','w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rankings[0]))
        writer.writeheader()
        writer.writerows(rankings)
    print(json.dumps(dict(output=str(destination),candidate_rows=len(rankings),comparisons=result['comparisons']),ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True)
    parser.add_argument('--output',required=True)
    run(parser.parse_args())
