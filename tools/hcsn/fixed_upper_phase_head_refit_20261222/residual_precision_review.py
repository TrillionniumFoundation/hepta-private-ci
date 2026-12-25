"""Reconcile retained normal-residual statistics with independent 80/120-digit HVPs."""
import json
from pathlib import Path
import re
import sys
import time
import numpy as np
import mpmath as mp
import audit_results as audit

HERE = Path(__file__).resolve().parent
RAW_AUDIT_SHA = '5452841d77880dfd761333e39fb021a31f6624ed700c85a15afcc9c1073112e5'
AUDITOR_SHA = '576de4a98522a9d7a05fc9879be244ddc705b5d64f082503a5a6889bbef6a8e5'
READOUT_SHA = '23fd628d9e8e73eece05e0e10ce29e973a1609721947f8eb211c200959725410'
PROTOCOL_SHA = 'ecf44ce81311a12d29033d421e213a8f7128c8bae00d46f5fff509daf39c7ecf'
COMMIT = 'e55140041978c97454b0ba0d66f7b6b833e97850'


def precise(z, labels, weights, prior, direction, digits):
    with mp.workdps(digits):
        zz = [[mp.mpf(float(v)) for v in row] for row in z]
        ww = [[mp.mpf(float(v)) for v in row] for row in weights]
        pp = [[mp.mpf(float(v)) for v in row] for row in prior]
        dd = [[mp.mpf(float(v)) for v in row] for row in direction]
        gradient = [[ww[i][a]-pp[i][a] for a in range(10)] for i in range(7)]
        product = [[dd[i][a] for a in range(10)] for i in range(7)]
        for row,label in zip(zz,labels):
            scores = [mp.fsum(row[i]*ww[i][a] for i in range(7)) for a in range(10)]
            peak = max(scores)
            exps = [mp.exp(value-peak) for value in scores]
            total = mp.fsum(exps)
            probability = [value/total for value in exps]
            projected = [mp.fsum(row[i]*dd[i][a] for i in range(7)) for a in range(10)]
            average = mp.fsum(probability[a]*projected[a] for a in range(10))
            for i in range(7):
                for a in range(10):
                    gradient[i][a] += row[i]*(probability[a]-(1 if a==int(label) else 0))
                    product[i][a] += row[i]*probability[a]*(projected[a]-average)
        residual = [[product[i][a]+gradient[i][a] for a in range(10)] for i in range(7)]
        gradient_inf = max(abs(v) for row in gradient for v in row)
        residual_inf = max(abs(v) for row in residual for v in row)
        scaled = residual_inf/(1+gradient_inf)
        return dict(digits=digits,gradient_inf=mp.nstr(gradient_inf,digits),
            residual_inf=mp.nstr(residual_inf,digits),scaled_residual=mp.nstr(scaled,digits),
            residual_vector=[[mp.nstr(v,digits) for v in row] for row in residual])


def review_error(seed, error, result_row):
    match = re.fullmatch(r'newton/state_(\d+)/saved_residual',error['check'])
    if match is None:
        raise ValueError('unrelated audit failures cannot be resolved by this review')
    iteration = int(match.group(1))
    path = HERE/'results'/('PHASE_HEAD_REFIT_SEED_'+str(seed)+'.zip')
    raw = path.read_bytes()
    if audit.common.sha(raw)!=result_row['artifact_sha256']:
        raise ValueError('retained scientific archive changed')
    members = audit.base.read_zip(raw)
    parameters = audit.base.read_npz(members['PARAMETERS.npz'])
    outputs = audit.base.read_npz(members['OUTPUTS.npz'])
    trace = audit.base.strict_json(members['TRACE.json'])[audit.NEW_ARM]
    state = next(row for row in trace['states'] if row['iteration']==iteration)
    solve = next(row for row in trace['solves'] if row['iteration']==iteration)
    weights, direction = np.array(state['weights']),np.array(solve['direction'])
    z = audit.problem_design(parameters,outputs,'phase_joint','fit')
    labels,prior = outputs['fit_y'],parameters['head0']
    sys.path.insert(0,str(audit.BASE/'fixed_upper_pilot_20261222'))
    from readout import Head
    head = Head(z,labels,prior,1.)
    _,probability = head.value(weights)
    source_gradient = head.gradient(weights,probability)
    source_hessian = head.hessian(probability)
    source_residual = float(np.max(np.abs(source_hessian@direction.ravel()+source_gradient.ravel()))/
                            (1+np.max(np.abs(source_gradient))))
    _,p,independent_gradient = audit.base.ce_values(z,labels,weights,prior)
    independent_hessian = np.eye(prior.size)
    for row,probability in zip(z,p):
        independent_hessian += np.kron(np.outer(row,row),np.diag(probability)-np.outer(probability,probability))
    independent_residual = float(np.max(np.abs(independent_hessian@direction.ravel()+independent_gradient.ravel()))/
                                 (1+np.max(np.abs(independent_gradient))))
    reference80 = precise(z,labels,weights,prior,direction,80)
    reference120 = precise(z,labels,weights,prior,direction,120)
    with mp.workdps(150):
        convergence = abs(mp.mpf(reference80['scaled_residual'])-mp.mpf(reference120['scaled_residual']))
        high_precision_pass = all(mp.mpf(reference['scaled_residual'])<mp.mpf('1e-10')
                                  for reference in (reference80,reference120))
        converged = convergence<mp.mpf('1e-50')
        convergence_text = mp.nstr(convergence,40)
    recorded = solve['scaled_residual']
    checks = dict(
        source_gradient_bitwise_matches_saved=bool(np.array_equal(source_gradient,np.array(state['gradient']))),
        source_residual_bitwise_matches_saved=source_residual==recorded,
        source_residual_below_original_threshold=source_residual<1e-10,
        independent_residual_below_original_threshold=independent_residual<1e-10,
        high_precision_below_original_threshold=high_precision_pass,
        high_precision_80_120_converged=converged,
        original_discrepancy_reproduced=abs(abs(independent_residual-recorded)-error['detail']['absolute'])<1e-22)
    return dict(seed=seed,iteration=iteration,original_error=error,
        artifact_sha256=audit.common.sha(raw),input_array_identity={
            name:audit.identity(value) for name,value in dict(design=z,labels=labels,weights=weights,
                                                            prior=prior,direction=direction).items()},
        stored_scaled_residual=recorded,source_reproduced_scaled_residual=source_residual,
        independent_kron_scaled_residual=independent_residual,reference80=reference80,reference120=reference120,
        precision_80_120_difference=convergence_text,checks=checks,resolved=all(checks.values()),
        new_threshold_used=False)


def main():
    wall,cpu = time.perf_counter(),time.process_time()
    raw_path = HERE/'results'/'AUDIT_FIVE_HEAD_REFIT_SEEDS_ORIGINAL_RULE.json'
    raw = raw_path.read_bytes()
    if audit.common.sha(raw)!=RAW_AUDIT_SHA or audit.common.sha(Path(audit.__file__).read_bytes())!=AUDITOR_SHA:
        raise ValueError('original failed audit identity changed')
    readout_path = audit.BASE/'fixed_upper_pilot_20261222'/'readout.py'
    if audit.common.sha(readout_path.read_bytes())!=READOUT_SHA:
        raise ValueError('frozen reported-residual implementation changed')
    _,sources = audit.inspect_context(PROTOCOL_SHA,COMMIT)
    original = audit.base.strict_json(raw)
    if original['source_sha256']!=sources or original['audit_source_sha256']!=AUDITOR_SHA:
        raise ValueError('original report source map differs')
    if [row['seed'] for row in original['seeds']]!=list(audit.common.SEEDS):
        raise ValueError('all original fixed seeds required')
    reviews = []
    for row in original['seeds']:
        for error in row['audit']['errors']:
            reviews.append(review_error(row['seed'],error,row))
    if not reviews:
        raise ValueError('no retained discrepancy requires this review')
    report = dict(schema='hepta.hcsn.fixed-H.head-refit-residual-precision-review.v1',
        all_discrepancies_resolved=all(row['resolved'] for row in reviews),reviews=reviews,
        original_failed_audit=dict(path=str(raw_path),sha256=RAW_AUDIT_SHA),
        source_sha256=dict(script=audit.common.sha(Path(__file__).read_bytes()),
                           auditor=AUDITOR_SHA,readout=READOUT_SHA,**sources),
        environment=dict(numpy=np.__version__,mpmath=mp.__version__),
        work=dict(neural_forward=0,neural_reverse=0,optimizer_calls=0,parameter_updates=0,
                  high_precision_hessian_vector_products=2*len(reviews),matrix_solves=0),
        interpretation=[
            'Original failed audits, scientific artifacts and frozen source bytes are retained unchanged.',
            'Source reproduction tests the exact reported binary64 statistic; the independent high-precision covariance HVP tests the unchanged 1e-10 criterion.',
            'The full binary64 design and stored directions are the fixed inputs. No linear solve or optimization is repeated.',
            '80/120-digit agreement is numerical precision evidence, not an outward-rounded interval certificate.',
            'This report resolves only named saved_residual comparison discrepancies; unrelated errors are rejected.'],
        timing=dict(wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu))
    path = HERE/'results'/'RESIDUAL_PRECISION_REVIEW.json'
    with path.open('x') as target:
        json.dump(report,target,indent=2,sort_keys=True,allow_nan=False)
        target.write('\n')
    print(json.dumps(dict(resolved=report['all_discrepancies_resolved'],sha256=audit.common.sha(path.read_bytes()),
        reviews=[{key:row[key] for key in ('seed','iteration','stored_scaled_residual',
             'source_reproduced_scaled_residual','independent_kron_scaled_residual','checks','resolved')}
             for row in reviews],
        high_precision=[dict(seed=row['seed'],r80=row['reference80']['scaled_residual'],
            r120=row['reference120']['scaled_residual'],difference=row['precision_80_120_difference']) for row in reviews])))
    if not report['all_discrepancies_resolved']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
