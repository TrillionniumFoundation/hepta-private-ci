"""Read-only post-result diagnosis; no candidate fitting, selection, or deployment."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np

import core
from run_study import arrays, SEEDS

HERE = Path(__file__).resolve().parent


def exact_direction(x, text, w, q):
    z, (u, v, an, bn) = core.scores(x, text, w, cache=True)
    da, db = x @ q, text @ q
    du = (da - u * np.sum(da * u, axis=1, keepdims=True)) / an
    dv = (db - v * np.sum(db * v, axis=1, keepdims=True)) / bn
    response = 12 * (du @ v.T + u @ dv.T)
    return response - response.mean(axis=1, keepdims=True)


def main():
    started = time.perf_counter()
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    out = HERE / 'results_v1'
    seal = json.loads((out / 'SELECTION.json').read_text())
    results = {}
    with np.load(out / 'ALL_HEADS.npz', allow_pickle=False) as weights:
        for seed in SEEDS:
            data = arrays(seed, 'basis.npz', protocol)
            x, t, w, y = [data[k] for k in ('train', 'text', 'W0', 'train_y')]
            x, t, w = [v.astype('float64') for v in (x, t, w)]
            basis, _, null, spectrum = core.directions(x, t, y, w)
            exact = np.stack([exact_direction(x, t, w, q) for q in basis], axis=-1)
            numeric, eps = core.forward_probe(x, t, w, basis)
            new = y < 36
            jn, jo = numeric[new].reshape(-1, 16), numeric[~new].reshape(-1, 16)
            gram = jn.T @ jn / len(jn) + jo.T @ jo / len(jo)
            eig = np.linalg.eigvalsh(gram)
            parent = core.scores(x, t, w)
            probability = core.softmax(parent[new])
            correct = 2 * (np.eye(72)[y[new]] - probability)
            shifted = 6 * (y[new] // 6) + (y[new] % 6 + 1) % 6
            wrong = 2 * (np.eye(72)[shifted] - probability)
            bc, bw = jn.T @ correct.ravel() / len(jn), jn.T @ wrong.ravel() / len(jn)
            grouped = exact.reshape(len(x), 12, 6, 16)
            within = grouped - grouped.mean(axis=2, keepdims=True)
            delta = weights[f'{seed}/secant'].astype('float64') - w
            coefficients = np.einsum('rij,ij->r', basis, delta)
            predicted = np.einsum('ncr,r->nc', numeric, coefficients)
            actual = core.scores(x, t, w + delta) - parent
            actual -= actual.mean(axis=1, keepdims=True)
            original = parent - parent.mean(axis=1, keepdims=True)
            temperature_component = np.sum(actual * original) / np.sum(original * original)
            explained = np.sum((temperature_component * original)**2) / np.sum(actual**2)
            results[str(seed)] = {
                'full_forward_secant_vs_exact_jvp_relative_error': float(np.linalg.norm(numeric-exact)/np.linalg.norm(exact)),
                'response_gram_spectrum': eig.tolist(),
                'response_gram_min_max': [float(eig.min()), float(eig.max())],
                'ridge_damping_eigen_factors': (eig/(eig+.001)).tolist(),
                'new_fit_correct_wrong_rhs_cosine': float(bc@bw/(np.linalg.norm(bc)*np.linalg.norm(bw))),
                'wrong_minus_correct_rhs_relative_norm': float(np.linalg.norm(bw-bc)/np.linalg.norm(bc)),
                'jacobian_within_emotion_fraction_of_squared_energy': float(np.sum(within*within)/np.sum(exact*exact)),
                'text_null_av_feature_squared_energy_fraction': float(np.sum((x@null)**2)/np.sum(x*x)),
                'selected_coefficient_norm': float(np.linalg.norm(coefficients)),
                'trust_radius': float(.20*np.linalg.norm(w)),
                'selected_nonlinear_response_vs_secant_relative_error': float(np.linalg.norm(actual-predicted)/np.linalg.norm(actual)),
                'global_temperature_component_coefficient': float(temperature_component),
                'global_temperature_component_squared_energy_fraction': float(explained),
                'selected_rounded_weight_outside_basis_norm': float(np.linalg.norm(delta-np.einsum('r,rij->ij',coefficients,basis))),
                'source_parent_sha256': protocol['inputs'][str(seed)]['parent.pt'],
                'probe_epsilon': eps,
            }
    result = {'mode':'post-result read-only failure diagnosis','new_candidates':0,'new_fitting':False,
              'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'selection_sha256':hashlib.sha256((out/'SELECTION.json').read_bytes()).hexdigest(),
              'models':results,'wall_s':time.perf_counter()-started}
    with (out/'RESPONSE_DIAGNOSIS.json').open('x') as stream:
        json.dump(result,stream,indent=1,sort_keys=True,allow_nan=False)
    print(json.dumps(result,indent=1))


if __name__=='__main__':
    main()
