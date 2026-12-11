"""Independent dense-matrix, price-ODE and renewal-reward verification."""
import json
from pathlib import Path

import numpy as np
from scipy.linalg import expm

import study


def main():
    cell, _ = study.smooth_contract(.6, premium=.08)
    grid = study.make_grid(130,1.3,cell)
    n = len(grid['x'])
    full = np.zeros((n+1,n+1))
    dense_q = grid['q'].toarray()
    full[1:,1:] = dense_q
    full[1:,0] = -dense_q.sum(axis=1)
    errors = []
    for active_time in [.3,1.,3.,6.]:
        transition = expm(full*active_time)
        dense_active = transition[grid['indices']+1,1:].T
        sparse_active = grid['states'][int(round(active_time/study.BIN_WIDTH))]
        errors.append({'active_time':active_time,
                       'max_active_probability_error':float(np.max(abs(dense_active-sparse_active))),
                       'max_row_mass_error':float(np.max(abs(transition.sum(axis=1)-1))),
                       'minimum_probability':float(transition.min())})
    dense_mean = np.linalg.solve(-dense_q,np.ones(n))
    dense_second = np.linalg.solve(-dense_q,2*dense_mean)
    mean_error = float(np.max(abs(dense_mean-grid['means'])))
    second_error = float(np.max(abs(dense_second-grid['seconds'])))
    ode_errors = []
    for x in [.03,.10,.20,.40,.65,1.00]:
        step = 1e-5
        e = cell.equity(x)
        ex = cell.equity_gradient(x)
        exx = (cell.equity_gradient(x+step)-cell.equity_gradient(x-step))/(2*step)
        residual = cell.params.rate*e-cell.drift*ex-.5*cell.variance*exx-cell.source(x)
        ode_errors.append({'margin':x,'absolute_original_equity_ode_residual':abs(residual)})
    result = json.loads((study.HERE/'results.json').read_text())
    arrays = np.load(study.HERE/'kernels.npz')
    m, s2, rewards = arrays['reset_means'], arrays['reset_second_moments'], arrays['price_rewards']
    oracle = np.array(result['oracle_rate_matched_control']['weights'])
    delta = oracle-study.TRUTH
    mean = result['truth_renewal']['cycle_mean']
    fano_change = float(delta@s2/mean**2)
    reward_change = delta@rewards/mean
    actual_fano_change = (result['oracle_rate_matched_control']['renewal']['limiting_count_fano']-
                          result['truth_renewal']['limiting_count_fano'])
    actual_reward_change = np.array([result['oracle_rate_matched_control']['renewal']['stationary_equity']-
                                     result['truth_renewal']['stationary_equity'],
                                     result['oracle_rate_matched_control']['renewal']['stationary_loss']-
                                     result['truth_renewal']['stationary_loss']])
    force = grid['x']+.1*grid['channels'][:,0]+.6*grid['channels'][:,1]**2/(grid['channels'][:,1]**2+.03**2)
    generator_drift = grid['q']@grid['x']
    interior_drift_error = float(np.max(abs(generator_drift[:-1]-(study.INPUT-force[:-1]))))
    generator_variance = grid['q']@(grid['x']**2)-2*grid['x']*generator_drift
    out = {'kind':'independent numerical verification of the frozen original-price bridge',
           'dense_exponential_comparison':errors,
           'dense_sparse_mean_error':mean_error,'dense_sparse_second_moment_error':second_error,
           'original_equity_ode_checks':ode_errors,
           'ctmc_interior_drift_error':interior_drift_error,
           'ctmc_interior_effective_variance_range':
               [float(generator_variance[:-1].min()),float(generator_variance[:-1].max())],
           'target_diffusion_variance':2*study.DIFFUSION,
           'rate_preserving_direction':{'weights_difference':delta.tolist(),
                 'simplex_sum_residual':abs(float(delta.sum())),
                 'mean_residual':abs(float(delta@m)),
                 'second_moment_change':float(delta@s2),
                 'fano_change_from_linear_identity':fano_change,
                 'fano_identity_error':abs(fano_change-actual_fano_change),
                 'price_reward_change_from_linear_identity':reward_change.tolist(),
                 'reward_identity_error':float(np.max(abs(reward_change-actual_reward_change)))}}
    checks = {'dense_sparse_transitions':all(e['max_active_probability_error']<1e-10 and e['max_row_mass_error']<1e-10 for e in errors),
              'dense_sparse_cycle_moments':max(mean_error,second_error)<1e-9,
              'original_equity_ode':max(e['absolute_original_equity_ode_residual'] for e in ode_errors)<1e-8,
              'ctmc_drift_consistency':interior_drift_error<1e-10,
              'rate_preserving_fano_identity':out['rate_preserving_direction']['fano_identity_error']<1e-10,
              'rate_preserving_price_identity':out['rate_preserving_direction']['reward_identity_error']<1e-10}
    out['checks']=checks;out['all_checks_pass']=all(checks.values())
    (study.HERE/'verification.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
