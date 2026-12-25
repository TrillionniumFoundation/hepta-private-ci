"""Combine the unchanged original audit with a pinned precision addendum; no refit."""
from copy import deepcopy
import json
from pathlib import Path
import audit_results as audit

HERE = Path(__file__).resolve().parent
ORIGINAL_SHA = '5452841d77880dfd761333e39fb021a31f6624ed700c85a15afcc9c1073112e5'
PRECISION_SHA = '9a0e613d60fb9e8adefc3a40b906f324f69762e71c2d563690d0f116b1728f8f'


def read_pinned(path, expected):
    raw = path.read_bytes()
    if audit.common.sha(raw)!=expected:
        raise ValueError('retained verification evidence changed: '+str(path))
    return audit.base.strict_json(raw)


def main():
    original_path = HERE/'results'/'AUDIT_FIVE_HEAD_REFIT_SEEDS_ORIGINAL_RULE.json'
    precision_path = HERE/'results'/'RESIDUAL_PRECISION_REVIEW.json'
    original = read_pinned(original_path,ORIGINAL_SHA)
    precision = read_pinned(precision_path,PRECISION_SHA)
    if not precision['all_discrepancies_resolved']:
        raise ValueError('precision review has unresolved discrepancies')
    resolutions = {}
    for row in precision['reviews']:
        key = (row['seed'],row['original_error']['check'])
        if key in resolutions or not row['resolved'] or not all(row['checks'].values()) or row['new_threshold_used']:
            raise ValueError('duplicate, incomplete or threshold-altered resolution')
        resolutions[key] = row
    if set(resolutions)!={(row['seed'],error['check']) for row in original['seeds'] for error in row['audit']['errors']}:
        raise ValueError('resolution must cover exactly every retained original error')
    rows = deepcopy(original['seeds'])
    original_checks = sum(row['audit']['checks'] for row in rows)
    for row in rows:
        resolved = []
        for error in row['audit']['errors']:
            record = resolutions[(row['seed'],error['check'])]
            if record['original_error']!=error:
                raise ValueError('original failure record differs')
            if record['artifact_sha256']!=row['artifact_sha256']:
                raise ValueError('resolution concerns a different scientific artifact')
            resolved.append(dict(check=error['check'],iteration=record['iteration'],
                                 precision_report_sha256=PRECISION_SHA,resolved=True))
        row['verification'] = dict(passed=row['status']=='completed' and (
            row['audit']['passed'] or len(resolved)==len(row['audit']['errors'])),
            original_audit_passed=row['audit']['passed'],retained_original_errors=row['audit']['errors'],
            resolved_comparisons=resolved)
        row['eligible_for_complete_aggregate'] = row['verification']['passed']
    aggregate = audit.base.aggregate(rows,audit.ARMS)
    paired = {}
    for reference in ('saved_phase_joint_adam','saved_phase_frozen_ce_newton'):
        paired[reference] = {split:{metric:audit.base.summary({
            row['seed']:row['recomputed_metrics'][audit.NEW_ARM][split][metric]-
                        row['recomputed_metrics'][reference][split][metric] for row in rows
                        if row['eligible_for_complete_aggregate']})
            for metric in ('mean_ce','correct','accuracy')} for split in ('fit','development')}
    costs = {}
    for row in rows:
        old = audit.common.load_seed(row['seed'])['result']
        costs[str(row['seed'])] = dict(original_phase_all_arms_envelope=old['compute_envelope'],
            original_joint_optimization=old['phases']['joint_optimization'],
            incremental_head_refit_envelope=row['result']['compute_envelope'],
            incremental_head_refit_optimization=row['result']['phases']['head_refit_optimization'])
    result = dict(schema='hepta.hcsn.fixed-H.phase-head-refit-combined-verification.v1',
        complete=aggregate['complete_five_seed_aggregate'],
        all_five_stationary=all(row['result']['optimizer_status']=='stationary' for row in rows),
        original_audit=dict(path=str(original_path),sha256=ORIGINAL_SHA),
        precision_addendum=dict(path=str(precision_path),sha256=PRECISION_SHA),
        script_sha256=audit.common.sha(Path(__file__).read_bytes()),
        original_check_count=original_checks,original_comparison_failures_retained=len(resolutions),
        new_precision_checks=sum(len(row['checks']) for row in precision['reviews']),
        protocol_sha256=original['protocol_sha256'],frozen_commit=original['frozen_commit'],
        source_sha256=original['source_sha256'],seeds=rows,aggregate=aggregate,
        paired_refit_minus_reference=paired,cost_context_by_seed=costs,development_exposed=True,
        work=dict(neural_forward=0,neural_reverse=0,optimizer_calls=0,parameter_updates=0),
        interpretation=[
            'Every original audit flag/error remains visible in each seed. Aggregate eligibility also accepts the separately pinned precision resolution.',
            'The comparison of two low-precision residual statistics was resolved by exact source-statistic reproduction and independent 80/120-digit HVPs under the unchanged 1e-10 criterion.',
            'No scientific seed, source, parameter, result or original failed report was rerun or overwritten.',
            'All five fixed seeds are included. Better fit optimization does not ensure better development CE or accuracy.',
            'Cost context separates prior body/joint training, original all-arm experiment overhead, and incremental head cost; these are components, not a newly measured full training pipeline.',
            'No independence from the already exposed development set, neural-BP replacement or architecture/time-to-quality superiority is established.'])
    path = HERE/'results'/'COMBINED_VERIFICATION_FIVE_HEAD_REFIT_SEEDS.json'
    with path.open('x') as target:
        json.dump(result,target,indent=2,sort_keys=True,allow_nan=False)
        target.write('\n')
    digest = audit.common.sha(path.read_bytes())
    ledger_path = HERE/'EXECUTION_LEDGER_ROG.json'
    ledger = audit.base.strict_json(ledger_path.read_bytes())
    for row in rows:
        entry = ledger['seeds'][str(row['seed'])]
        if entry['science_submission_count']!=1 or entry['artifact_sha256']!=row['artifact_sha256']:
            raise ValueError('execution ledger identity differs')
        entry['final_verification_receipt'] = dict(path=str(path),sha256=digest,
            passed=row['verification']['passed'],original_audit_passed=row['audit']['passed'])
    ledger['verification_status'] = 'verified_with_precision_addendum' if result['complete'] else 'incomplete'
    ledger['precision_addendum'] = result['precision_addendum']
    temporary = ledger_path.with_name(ledger_path.name+'.tmp')
    temporary.write_text(json.dumps(ledger,indent=2,sort_keys=True)+'\n')
    temporary.replace(ledger_path)
    print(json.dumps(dict(complete=result['complete'],stationary=result['all_five_stationary'],
        report_sha256=digest,ledger_sha256=audit.common.sha(ledger_path.read_bytes()),
        accuracy=aggregate['arms'][audit.NEW_ARM]['development']['accuracy'],
        mean_ce=aggregate['arms'][audit.NEW_ARM]['development']['mean_ce'],
        paired=paired)))


if __name__ == '__main__':
    main()
