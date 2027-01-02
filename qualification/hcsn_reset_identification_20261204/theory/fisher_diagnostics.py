"""Population information in latent reset weights, independent of fit code.

Numerical quadrature, not a simulation or a hardware speed benchmark.
The source first-passage density is written directly; survival is evaluated
using scipy.stats.invgauss, independently of reset_mixture.log_kernel.
"""

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.integrate import quad_vec
from scipy.stats import invgauss


Q = np.array([[1 / np.sqrt(2), 1 / np.sqrt(6)],
              [-1 / np.sqrt(2), 1 / np.sqrt(6)],
              [0, -2 / np.sqrt(6)]])
W = np.array([.25, .5, .25])
SIGMA = .6


def information(support, speed, active_censor):
    r = np.asarray(support, dtype=float)

    def integrand(t):
        if t <= 0:
            return np.zeros((2, 2))
        log_density = (np.log(r) - np.log(SIGMA) - .5 * np.log(2 * np.pi)
                       - 1.5 * np.log(t)
                       - (r - speed * t) ** 2 / (2 * SIGMA ** 2 * t))
        scale = log_density.max()
        relative = np.exp(log_density - scale)
        direction = Q.T @ relative
        return np.exp(scale) * np.outer(direction, direction) / (W @ relative)

    continuous, error = quad_vec(integrand, 0., active_censor,
                                 epsabs=1e-12, epsrel=1e-11)
    dist = invgauss(mu=SIGMA ** 2 / (speed * r), scale=r * r / SIGMA ** 2)
    survival = np.exp(dist.logsf(active_censor))
    event = -np.expm1(dist.logsf(active_censor))
    survival_direction = Q.T @ survival
    total = continuous + np.outer(survival_direction, survival_direction) / (W @ survival)
    event_direction = Q.T @ event
    event_probability = W @ event
    binary = np.outer(event_direction, event_direction) / (event_probability * (1 - event_probability))
    eigenvalues = np.linalg.eigvalsh(total)
    return {
        "speed": speed,
        "active_censor": active_censor,
        "event_probability": float(event_probability),
        "exact_time_information": total.tolist(),
        "binary_information": binary.tolist(),
        "time_eigenvalues": eigenvalues.tolist(),
        "binary_eigenvalues": np.linalg.eigvalsh(binary).tolist(),
        "time_minus_binary_eigenvalues": np.linalg.eigvalsh(total - binary).tolist(),
        "quadrature_error_estimate": float(error),
        "time_condition_number": float(eigenvalues[-1] / eigenvalues[0]),
    }


def collision_coefficient(center=.65, speed=.8, active_censor=1.2):
    def integrand(t):
        if t <= 0:
            return np.zeros(5)
        density = np.exp(np.log(center) - np.log(SIGMA) - .5 * np.log(2 * np.pi)
                         - 1.5 * np.log(t)
                         - (center - speed * t) ** 2 / (2 * SIGMA ** 2 * t))
        l1 = 1 / center - (center - speed * t) / (SIGMA ** 2 * t)
        l2 = -1 / center ** 2 - 1 / (SIGMA ** 2 * t)
        second = l1 * l1 + l2
        return density * np.array([l1, second, l1 * l1, l1 * second, second * second])

    integrals, error = quad_vec(integrand, 0., active_censor, epsabs=1e-11, epsrel=1e-12)
    survival = np.exp(invgauss.logsf(active_censor,
        mu=SIGMA ** 2 / (speed * center), scale=center ** 2 / SIGMA ** 2))
    derivative, second = -integrals[:2]
    aa = integrals[2] + derivative * derivative / survival
    ab = integrals[3] + derivative * second / survival
    bb = integrals[4] + second * second / survival
    return {"density_score_gram": [[float(aa), float(ab)], [float(ab), float(bb)]],
            "lambda_max_divided_by_spacing_squared_limit": float(2 * aa),
            "lambda_min_divided_by_spacing_fourth_limit": float((bb - ab * ab / aa) / 6),
            "quadrature_error_estimate": float(error)}


def main():
    base = [information([.25, .65, 1.3], .8, 1.2),
            information([.25, .65, 1.3], 1.4, .7)]
    combined_time = np.mean([row['exact_time_information'] for row in base], axis=0)
    combined_binary = np.mean([row['binary_information'] for row in base], axis=0)
    rows = []
    for delta in [.4, .2, .1, .05, .025, .0125, .00625]:
        support = [.65 - delta, .65, .65 + delta]
        info = information(support, .8, 1.2)
        rows.append({"spacing": delta, "support": support, **info,
                     "smallest_eigenvalue_divided_by_spacing_fourth":
                         info['time_eigenvalues'][0] / delta ** 4})
    slopes = [np.log(rows[i + 1]['time_eigenvalues'][0] / rows[i]['time_eigenvalues'][0])
              / np.log(rows[i + 1]['spacing'] / rows[i]['spacing'])
              for i in range(len(rows) - 1)]
    output = {
        "kind": "independent population Fisher quadrature; no fitting",
        "assumptions": {
            "known_toward_drift": True, "known_sigma": SIGMA,
            "weights": W.tolist(), "latent_reset_label_observed": False,
            "refractory": .05,
            "censor_note": "censors are active times; wall clocks add the known refractory",
            "basis": Q.tolist(),
        },
        "base_panels": base,
        "half_half_clock_design": {
            "time_eigenvalues": np.linalg.eigvalsh(combined_time).tolist(),
            "binary_eigenvalues": np.linalg.eigvalsh(combined_binary).tolist(),
        },
        "support_collision": rows,
        "collision_asymptotic_coefficient": collision_coefficient(),
        "smallest_eigenvalue_local_power": [float(x) for x in slopes],
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "limits": ["SciPy numerical quadrature, not interval bounds.",
                   "No real observations, model changes, or training speed are measured.",
                   "Population identifiability does not imply small finite-sample error."],
    }
    if any(min(row['time_minus_binary_eigenvalues']) < -1e-10 for row in base + rows):
        raise ArithmeticError('Fisher data-processing check failed')
    path = Path(__file__).with_name('fisher_diagnostics.json')
    path.write_text(json.dumps(output, indent=2, allow_nan=False) + '\n')
    print(json.dumps({"base": [{k: row[k] for k in ['speed', 'active_censor', 'event_probability',
                          'time_eigenvalues', 'binary_eigenvalues']} for row in base],
                       "collision": [{"spacing": row['spacing'],
                                      "eigenvalues": row['time_eigenvalues'],
                                      "condition": row['time_condition_number']}
                                     for row in rows],
                       "powers": output['smallest_eigenvalue_local_power']}, indent=2))


if __name__ == '__main__':
    main()
