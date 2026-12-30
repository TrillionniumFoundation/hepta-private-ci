"""Targeted oracle diagnosis of the already-failed long-segment derivative."""
from pathlib import Path
import json
import math
import mpmath as mp
import numpy as np
from scipy.linalg import expm, expm_frechet


def scipy_value(method):
    h, t, eta = 1., 1000., 8.
    a = np.array([[-h, .5], [h*math.exp(eta), -.5]])
    shift = float(np.max(np.linalg.eigvals(a).real))
    b = (a-shift*np.eye(2))*t
    e = np.array([[0., 0.], [h*math.exp(eta), 0.]])*t
    m = expm(b)
    f = expm_frechet(b, e, method=method, compute_expm=False)
    return float((f@np.array([0., 1.])).sum()/(m@np.array([0., 1.])).sum())


with mp.workdps(80):
    def log_value(eta):
        a = mp.matrix([[-1, mp.mpf('.5')], [mp.exp(eta), mp.mpf('-.5')]])
        v = mp.expm(a*1000)*mp.matrix([0, 1])
        return mp.log(v[0]+v[1])
    derivative = mp.diff(log_value, mp.mpf(8))
    output = dict(parameters=[1., 0., 1000., 8.], derivative='d logMGF / d eta',
                  mp80=mp.nstr(derivative, 85), methods={})
    for method in ['SPS', 'blockEnlarge']:
        observed = scipy_value(method)
        output['methods'][method] = dict(value=observed,
            relative_error=float(abs(mp.mpf(observed)-derivative)/abs(derivative)))
Path(__file__).with_name('REFERENCE_DIAGNOSTIC.json').write_text(json.dumps(output, indent=2)+'\n')
print(json.dumps(output, indent=2))
