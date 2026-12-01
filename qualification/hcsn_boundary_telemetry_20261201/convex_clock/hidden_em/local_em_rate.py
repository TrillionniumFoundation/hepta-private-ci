"""Post hoc local-rate diagnostic; no refit, new data, or changed EM result."""
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.linalg import solve_triangular
from threadpoolctl import threadpool_limits

import study
from louis_geometry import LouisEvaluator


if __name__=='__main__':
    before=perf_counter()
    here=Path(__file__).resolve().parent
    archive=here/'results.json'
    original=json.loads(archive.read_text())
    native=here.parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct'
    sys.path.insert(0,str(native))
    from native_graph import prices,BASE_LOSS
    rows=[]
    with threadpool_limits(limits=1):
        for row in original['runs']:
            data=np.asarray(row['train_observations'])
            assert study.digest(data)==row['train_metadata']['data_sha256']
            theta=np.asarray(row['weights']['direct'])
            evaluator=LouisEvaluator(data,prices,BASE_LOSS,strict=True)
            first=evaluator.evaluate(theta)
            geometry=evaluator.louis(theta)
            gram=first['gram']
            hessian=geometry['hessian']
            lower=np.linalg.cholesky(gram)
            left=solve_triangular(lower,hessian,lower=True)
            whitened=solve_triangular(lower,left.T,lower=True).T
            eigen=np.linalg.eigvalsh(.5*(whitened+whitened.T))
            radius=float(np.max(abs(1-eigen)))
            errors=[]
            for entry in row['fits']['em']['trace']:
                delta=np.asarray(entry['weights'])-theta
                errors.append(float(np.sqrt(max(0,delta@gram@delta))))
            ratios=[after/prior for prior,after in zip(errors[:-1],errors[1:]) if min(prior,after)>0]
            tail=ratios[-10:]
            rows.append(dict(seed=row['seed'],reference='archived final L-BFGS-B weights; approximate stationary point',
                reference_score_max=float(abs(first['gradient']).max()),
                louis_vs_original_score_max_error=float(abs(first['gradient']-geometry['gradient']).max()),
                observed_hessian_min_eigenvalue=float(np.linalg.eigvalsh(hessian)[0]),
                complete_gram_min_eigenvalue=float(np.linalg.eigvalsh(gram)[0]),
                missing_information_min_eigenvalue=float(np.linalg.eigvalsh(gram-hessian)[0]),
                whitened_observed_eigenvalues=eigen.tolist(),stationary_em_rate_spectral_radius=radius,
                slow_linear_mode_factor_after_80_steps=radius**80,
                archived_em_status=row['fits']['em']['status'],archived_em_iterations=len(errors)-1,
                archived_em_final_score=row['fits']['em']['final_score_max'],archived_quality_pass=row['quality_pass'],
                final_g_norm_distance_to_reference=errors[-1],last_ten_g_norm_error_ratios=tail,
                geometric_mean_tail_ratio=float(np.exp(np.mean(np.log(tail)))) if tail else None,
                diagnostics=evaluator.diagnostics()))
    report=dict(scope='local linearization at approximate stationary points; not a global iteration bound',
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                frozen_result_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                formulas=dict(stationary_jacobian='I-G^{-1}H=G^{-1} missing_information',
                              normalization='G and H both use mean negative log likelihood plus identical ridge'),
                caveat='Reference gradients are nonzero numerically; exact off-stationary EM Jacobian also has derivative-of-G terms.',
                elapsed_seconds=perf_counter()-before,runs=rows)
    (here/'local_em_rate_results.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(seconds=report['elapsed_seconds'],runs=[{k:r[k] for k in
          ('seed','reference_score_max','stationary_em_rate_spectral_radius','geometric_mean_tail_ratio','archived_em_final_score')} for r in rows]),indent=2))
