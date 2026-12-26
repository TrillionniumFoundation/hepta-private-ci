"""Independent high-precision check of the two-window identification theorem."""
import hashlib
import json
from pathlib import Path
import mpmath as mp

mp.mp.dps = 90
cdf = lambda z: mp.erfc(-z/mp.sqrt(2))/2
mills = lambda z: mp.sqrt(mp.pi/2)*mp.exp(z*z/2)*mp.erfc(z/mp.sqrt(2))
records = []
for distance in [".05", ".2", ".5", "1", "3"]:
    for drift in ["-3", "-1", "0", "1", "3"]:
        x, nu = mp.mpf(distance), mp.mpf(drift)
        rows, ratios = [], []
        for tau in [".3", ".7", "1.8", "3"]:
            t = mp.mpf(tau)
            def hit(a, b):
                z, u = a/mp.sqrt(t), b*mp.sqrt(t)
                return cdf(-z-u)+mp.exp(-2*z*u)*cdf(u-z)
            px, pn = mp.diff(lambda a: hit(a, nu), x), mp.diff(lambda b: hit(x, b), nu)
            rows.append((px, pn))
            ratios.append(pn/px)
        assert all(ratios[j+1] > ratios[j] for j in range(3))
        sines = [(rows[j][0]*rows[j+1][1]-rows[j][1]*rows[j+1][0]) /
                 mp.sqrt(sum(a*a for a in rows[j])*sum(a*a for a in rows[j+1])) for j in range(3)]
        assert all(s > 0 for s in sines)
        records.append(dict(distance=distance, drift=drift, score_ratios=list(map(float,ratios)),
                            adjacent_determinant_sines=list(map(float,sines))))
inverse_mills = []
for z in [-20, -12, -8, -2, 0, 2, 8, 12, 20]:
    derivative = mp.diff(lambda c: 1/mills(c), mp.mpf(z))
    assert 0 < derivative < 1
    inverse_mills.append(dict(z=z, derivative=float(derivative)))
result = dict(status="passed", scalar_derivative_points=100, positive_jacobian_pairs=75,
              records=records, inverse_mills_derivatives=inverse_mills,
              source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              min_determinant_sine=min(min(r["adjacent_determinant_sines"]) for r in records),
              precision_digits=mp.mp.dps, mpmath=mp.__version__)
path = Path(__file__).with_name("IDENTIFICATION_GENERAL.json")
if path.exists():
    raise FileExistsError("use a fresh evidence destination")
path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps({k:v for k,v in result.items() if k not in ("records","inverse_mills_derivatives")}))
