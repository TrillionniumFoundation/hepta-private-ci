"""Check fixed subdivision against a saved and a new high-precision diagnostic."""
from pathlib import Path
import json
import math
import sys
import mpmath as mp
import numpy as np
from scipy.linalg import expm, expm_frechet
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qualify as suite


def refined(h, duration, eta):
    z = math.exp(eta)
    a = np.array([[-h, .5], [h*z, -.5]])
    shift = float(np.max(np.linalg.eigvals(a).real))
    b = (a-shift*np.eye(2))*duration
    norm = float(np.linalg.norm(b, 1))
    power = max(0, math.ceil(math.log2(norm))) if norm else 0
    divisor = 2.**power
    matrix = expm(b/divisor)
    dh = expm_frechet(b/divisor, np.array([[-1., 0.], [z, 0.]])*duration/divisor,
                     compute_expm=False)
    de = expm_frechet(b/divisor, np.array([[0., 0.], [h*z, 0.]])*duration/divisor,
                     compute_expm=False)
    for _ in range(power):
        dh, de = dh@matrix+matrix@dh, de@matrix+matrix@de
        matrix = matrix@matrix
    return matrix, dh, a@matrix, de, shift*duration


suite.transition = refined
reference = json.loads(Path(__file__).with_name('REFERENCE_DIAGNOSTIC.json').read_text())
observed = suite.oracle(1., 0., 1000., 8.)[1][0, 3]
with mp.workdps(80):
    exact = mp.mpf(reference['mp80'])
    def sequence_log(last_h):
        v = mp.matrix([0, 1])
        for h, t in zip([mp.mpf(1), mp.mpf(.1), last_h],
                        [mp.mpf(20), mp.mpf(1e-8), mp.mpf(1000)]):
            a = mp.matrix([[-h, mp.mpf('.5')], [h*mp.exp(8), mp.mpf('-.5')]])
            v = mp.expm(a*t)*v
        return mp.log(v[0]+v[1])
    seq_exact = mp.diff(sequence_log, mp.mpf(1))
    seq_observed = suite.matrix_sequence([1., .1, 1.], [20., 1e-8, 1000.], 0., 8.)[1][0, 6]
    report = dict(method='Fixed binary subdivision until scaled matrix 1-norm <= 1; differentiated squaring.',
        constant=dict(observed=float(observed), mp80=reference['mp80'],
                      relative_error=float(abs(mp.mpf(observed)-exact)/abs(exact))),
        sequence=dict(derivative='d total logMGF / d final h', observed=float(seq_observed),
                      mp80=mp.nstr(seq_exact, 85),
                      relative_error=float(abs(mp.mpf(seq_observed)-seq_exact)/abs(seq_exact))))
Path(__file__).with_name('REFINED_REFERENCE_DIAGNOSTIC.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
