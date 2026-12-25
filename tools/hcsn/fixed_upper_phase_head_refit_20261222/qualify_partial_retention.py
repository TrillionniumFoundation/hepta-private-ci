"""Synthetic interruption exactly after a Newton acceptance, before its next state."""
import json
from pathlib import Path
import numpy as np
import run_seed as candidate

HERE = Path(__file__).resolve().parent


def main():
    rng = np.random.Generator(np.random.PCG64(902))
    parameters = dict(phase_mean=np.linspace(-.2,.3,6), phase_scale=np.linspace(.2,1.1,6),
                      head0=.05*rng.normal(size=(7,10)))
    outputs = dict(phase_joint_fit_features=rng.normal(size=(128,6)),
                   fit_y=np.arange(128,dtype=np.int64)%10)
    settings = dict(strength=1., max_iterations=30, stationarity_relative=1e-10,
                    armijo_c=1e-4, shrink=.5, max_backtracks=20, **{'lambda':1.})
    model = candidate.fit_problem(parameters, outputs, settings)
    trace, interrupted = {}, False
    def stop_after_acceptance():
        if any(row.get('accepted') for row in trace.get('trials', [])):
            raise candidate.BudgetExpired('synthetic accepted-trial boundary interruption')
    try:
        candidate.newton(model, settings, trace, stop_after_acceptance)
    except candidate.BudgetExpired:
        interrupted = True
    accepted = [row for row in trace['trials'] if row.get('accepted')]
    newest = np.asarray(accepted[-1]['weights'])
    old_state = np.asarray(trace['states'][-1]['weights'])
    direction = np.asarray(trace['solves'][-1]['direction'])
    reconstructed = old_state+accepted[-1]['alpha']*direction
    retained = candidate.last_retained_head(trace)
    checks = [
        dict(label='budget_interruption_triggered', passed=interrupted),
        dict(label='one_acceptance_before_next_state', passed=len(accepted)==1 and len(trace['states'])==1),
        dict(label='failed_trace_preserved', passed=trace['status']=='failed' and trace['error']['type']=='BudgetExpired'),
        dict(label='latest_accepted_head_retained', passed=bool(np.array_equal(retained,newest))),
        dict(label='independent_trial_reconstruction', passed=bool(np.array_equal(retained,reconstructed))),
        dict(label='old_state_would_be_stale', passed=float(np.linalg.norm(newest-old_state))>1e-8),
        dict(label='state_fallback', passed=bool(np.array_equal(candidate.last_retained_head(
            dict(states=trace['states'],trials=[])),old_state))),
        dict(label='empty_trace', passed=candidate.last_retained_head({}) is None)
    ]
    report = dict(schema='hepta.hcsn.fixed-H.phase-head-refit-partial-retention-qualification.v1',
        passed=all(row['passed'] for row in checks), checks=checks, partial_trace=trace,
        retained_head=retained.tolist(), stale_state_distance=float(np.linalg.norm(newest-old_state)),
        source_sha256={name:candidate.common.sha((HERE/name).read_bytes()) for name in
            ('run_seed.py','run_seed_candidate_v1.py.txt','qualify_partial_retention.py','PROTOCOL.json')},
        work=dict(synthetic_newton_calls=1, synthetic_accepted_head_updates=len(accepted),
                  real_fits=0, original_artifact_reads=0, real_data_reads=0,
                  neural_forward=0, neural_reverse=0),
        note='No real execute call. The prior candidate qualification is retained unchanged and pins its v1 runner snapshot.')
    path = HERE/'PARTIAL_RETENTION_QUALIFICATION.json'
    with path.open('x') as target:
        json.dump(report,target,indent=2,allow_nan=False)
        target.write('\n')
    print(json.dumps(dict(passed=report['passed'],checks=len(checks),sha256=candidate.common.sha(path.read_bytes()))))
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
