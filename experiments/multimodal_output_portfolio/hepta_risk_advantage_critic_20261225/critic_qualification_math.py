"""Independent linear solve, risk-order and finite-regret qualification fixtures."""
import math
import numpy as np
import risk_critic as critic


def ridge_checks():
    rng = np.random.default_rng(2026122581)
    z = rng.normal(size=(24, 15))
    z[:, 12], z[:, 13], z[:, 14] = z[:, 0], 0., 37/38
    checks = []
    for kind in critic.KINDS:
        y = rng.normal(0, .03, (24, 6))
        model, stats = critic.fit(z, y, kind)
        x = (z-model.mean)/model.scale
        design = np.column_stack((x, np.ones(24)))
        penalty = np.column_stack((np.sqrt(24*critic.RIDGE)*np.eye(15), np.zeros(15)))
        expected = np.linalg.lstsq(np.vstack((design, penalty)),
                                  np.vstack((y, np.zeros((15, 6)))), rcond=None)[0]
        actual = np.vstack((model.coefficient, model.intercept))
        error = float(np.max(np.abs(actual-expected)))
        residual = design @ actual-y
        gradient = design.T @ residual/24
        gradient[:15] += critic.RIDGE*model.coefficient
        if error > 2e-12 or np.max(np.abs(gradient)) > 2e-13:
            raise AssertionError('Linear fit differs from independent augmented least squares')
        if np.any(model.coefficient[13:] != 0):
            raise AssertionError('Constant features acquired fitted coefficients')
        lower, upper = critic.bounds(kind)
        predicted = critic.predict(model, z)
        if np.any(predicted[:, 1:] < lower) or np.any(predicted[:, 1:] > upper):
            raise AssertionError('Prediction clipping range differs')
        checks.append({'kind': kind, 'coefficient_error': error,
                       'maximum_joint_gradient': float(2*np.max(np.abs(gradient))), 'fit': stats})
    return checks


def complete_law_checks():
    rng = np.random.default_rng(2026122583)
    p = rng.uniform(.01, 1., (3, 7, 10))
    p /= p.sum(axis=-1, keepdims=True)
    p[0, 0] = 0.
    p[0, 0, 4] = 1.
    quality = rng.uniform(0., 1., p.shape)
    targets, moments, losses = critic.paired_targets(p, quality)
    expected_m = np.empty((3, 7))
    expected_l = np.empty((3, 7))
    for row in range(3):
        for route, path in enumerate(critic.PATHS):
            fee = .0005*(3+16*len(path))
            terms = [(float(p[row, route, k]), float(quality[row, route, k])-fee)
                     for k in range(10)]
            expected_m[row, route] = math.fsum(prob*math.exp(-4*net) for prob, net in terms)
            expected_l[row, route] = -math.fsum(prob*net for prob, net in terms)
    errors = {'complete_moment': float(np.max(abs(moments-expected_m))),
              'complete_mean_loss': float(np.max(abs(losses-expected_l))),
              'paired_risk': float(np.max(abs(targets['risk']-(expected_m[:, 1:]-expected_m[:, :1])))),
              'paired_mean_loss': float(np.max(abs(targets['mean_loss']-(expected_l[:, 1:]-expected_l[:, :1]))))}
    if max(errors.values()) > 5e-15:
        raise AssertionError('Complete token laws differ from independent scalar finite sums')
    return {'contexts': 3, 'routes': 7, 'token_atoms': 210,
            'zero_probability_tokens_included': True, 'maximum_errors': errors,
            'absolute_tolerance': 5e-15}


def opposite_order():
    p = np.full((8, 7, 10), .1, dtype=np.float64)
    quality = np.full_like(p, .4)
    quality[:, 0] = .6
    p[:, 1] = 0.
    p[:, 1, 0], p[:, 1, 1] = .3, .7
    quality[:, 1, 0], quality[:, 1, 1] = 0., 1.
    targets, moments, mean_loss = critic.paired_targets(p, quality)
    z = np.zeros((8, 15), dtype=np.float64)
    models = {k: critic.fit(z, targets[k], k)[0] for k in critic.KINDS}
    risk_choice = critic.choose(models['risk'], z)[0]
    mean_choice = critic.choose(models['mean_loss'], z)[0]
    if not np.all(risk_choice == 0) or not np.all(mean_choice == 1):
        raise AssertionError('Matched critics failed the risk-versus-mean opposite ranking')
    return {'risk_route': 0, 'mean_route': 1,
            'emit_ce': critic.ce(moments[:, 0])-4*critic.PRICE,
            'risky_ce': critic.ce(moments[:, 1])-4*critic.PRICE,
            'emit_mean_net': float(-mean_loss[:, 0].mean())-4*critic.PRICE,
            'risky_mean_net': float(-mean_loss[:, 1].mean())-4*critic.PRICE}


def regret_checks():
    rng = np.random.default_rng(2026122582)
    moment = rng.uniform(.08, .7, (13, 7))
    advantage = moment-moment[:, :1]
    predicted = advantage+rng.uniform(-.05, .05, advantage.shape)
    predicted[:, 0] = 0.
    best, selected = moment.argmin(axis=1), predicted.argmin(axis=1)
    rows = np.arange(len(moment))
    error = np.max(np.abs(predicted-advantage), axis=1)
    regret = moment[rows, selected]-moment[rows, best]
    if np.any(regret > 2*error+2e-15):
        raise AssertionError('Finite pointwise risk-moment regret bound failed')
    actual = critic.ce(moment[rows, best])-critic.ce(moment[rows, selected])
    upper = float(np.log1p(2*error.mean()/moment[rows, best].mean())/critic.ETA)
    if actual > upper+2e-15:
        raise AssertionError('Finite CE regret transfer failed')
    shift = np.exp(critic.ETA*critic.PRICE*critic.CRITIC_WORK)
    fee_error = abs(critic.ce(moment[:, 0]*shift)-(critic.ce(moment[:, 0])-4*critic.PRICE))
    if fee_error > 2e-15:
        raise AssertionError('Constant root fee was not included before CE')
    extreme = np.array([np.finfo(np.float64).max]*3, dtype=np.float64)
    extreme_error = abs(critic.ce(extreme)+np.log(extreme[0])/critic.ETA)
    if extreme_error > 2e-13:
        raise AssertionError('Positive finite moment mean overflowed')
    return {'contexts': len(moment), 'maximum_moment_regret': float(regret.max()),
            'ce_regret': actual, 'ce_regret_upper': upper, 'common_fee_error': fee_error,
            'overflow_fixture_error': extreme_error, 'population_calibration_established': False}
