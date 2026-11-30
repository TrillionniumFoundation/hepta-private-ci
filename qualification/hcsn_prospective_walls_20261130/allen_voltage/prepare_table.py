"""Rebuild and validate the bounded equity value/derivative table from the paper implementation."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.interpolate import CubicHermiteSpline, CubicSpline

HERE = Path(__file__).resolve().parent
EXPECTED = 'fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35'


def main(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == EXPECTED
    spec = importlib.util.spec_from_file_location('financial_pricing', path)
    module = importlib.util.module_from_spec(spec); sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    prices = module.Prices(module.Contract())
    x = np.linspace(0., 4., 2049)
    def equity(value):
        return prices.equity(float(value)) / prices.boundary
    y = np.array([equity(v) for v in x]); y[0] = 0.
    upper_slope = (equity(4.00001) - equity(3.99999)) / .00002
    s = CubicSpline(x, y, bc_type=((1, 0.), (1, upper_slope))).derivative()(x)
    hermite = CubicHermiteSpline(x, y, s)
    mids = (x[:-1] + x[1:]) / 2
    err = max(abs(hermite(mids) - np.array([equity(v) for v in mids])))
    np.savez(HERE/'prices.npz', equity=y, slope=s, gamma=prices.gamma)
    result = dict(original_code_sha256=EXPECTED, grid_knots=len(x), right=4., gamma=prices.gamma,
                  boundary=prices.boundary, mid_absolute_error=float(err), table_sha256=hashlib.sha256((HERE/'prices.npz').read_bytes()).hexdigest())
    (HERE/'prices.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('pricer',type=Path); main(p.parse_args().pricer)
