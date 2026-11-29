"""Read-only training diagnostics after round 2; never selects another head."""
import json
from pathlib import Path
import numpy as np
import core
import round2
from run_study import arrays, save, SEEDS


def main():
    here = Path(__file__).resolve().parent
    protocol = json.loads((here / 'ROUND2_PROTOCOL.json').read_text())
    records = {}
    for seed in SEEDS:
        data = arrays(seed, 'basis.npz', protocol)
        x, t, w = (data[key].astype('float64') for key in ('train', 'text', 'W0'))
        y = data['train_y']; new = y < 36
        z = core.scores(x, t, w); p = core.softmax(z)
        _, gradient = core.objective_gradient(x, t, y, w, w, p)
        q, _, _ = round2.full_directions(x, t, y, w)
        nq, _, _, _ = core.directions(x, t, y, w)
        u, singular, vt = np.linalg.svd(gradient, full_matrices=False)
        gq = np.einsum('ir,rj->rij', u[:, :16], vt[:16])
        ratios = {name: float(np.sum(np.einsum('rij,ij->r', basis, gradient)**2) /
                              np.sum(gradient**2))
                  for name, basis in [('full_embedding_basis', q),
                                      ('text_null_embedding_basis', nq),
                                      ('exact_gradient_svd16', gq)]}
        j, _ = core.forward_probe(x, t, w, q)
        a = j[new].reshape(-1, len(q))
        common = a.T @ (-2*p[new]).ravel() / len(a)
        correct = a.T @ (2*np.eye(72)[y[new]]).ravel() / len(a)
        wrong_y = 6*(y[new]//6)+(y[new] % 6+1) % 6
        wrong = a.T @ (2*np.eye(72)[wrong_y]).ravel() / len(a)
        rhs = common+correct; wrong_rhs = common+wrong
        def cosine(a, b):
            return float(np.sum(a*b)/(np.linalg.norm(a)*np.linalg.norm(b)))
        protected = core.secant_delta(j, z, y, q, 'secant')
        unprotected = core.secant_delta(j, z, y, q, 'unprotected')
        records[str(seed)] = {
            'gradient_projection_energy': ratios,
            'new_gradient_Fnorm': float(np.linalg.norm(gradient)),
            'new_gradient_singular_values': singular.tolist(),
            'rhs_correct_wrong_cosine': cosine(rhs, wrong_rhs),
            'rhs_common_norm': float(np.linalg.norm(common)),
            'rhs_true_label_term_norm': float(np.linalg.norm(correct)),
            'rhs_wrong_label_term_norm': float(np.linalg.norm(wrong)),
            'correct_rhs_norm': float(np.linalg.norm(rhs)),
            'wrong_rhs_norm': float(np.linalg.norm(wrong_rhs)),
            'protected_unprotected_direction_cosine': cosine(protected, unprotected),
            'protected_raw_norm': float(np.linalg.norm(protected)),
            'radius': .20*float(np.linalg.norm(w)),
            'additional_training_head_forward_probes': 32,
        }
    save(here/'results_v2'/'TRAIN_DIAGNOSIS.json', {
        'purpose': 'diagnostic only; all held selections remain immutable',
        'held_read': False, 'new_fit': False, 'rows': records})
    print(json.dumps(records, indent=1))


if __name__ == '__main__':
    main()
