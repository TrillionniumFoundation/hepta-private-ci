"""Evaluate the proved symbolic bounds; F64 values are not interval certificates."""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from .model import Stem
from .task import authored_seed


def evaluate(model):
    config = model.config
    rho = math.exp(-config.dt_min/2)
    rms_bound = math.sqrt(config.width/config.rms_eps)
    layers = []
    for i in range(config.layers):
        prefix = "blocks."+str(i)+"."
        norms = {site: float(np.max(np.sum(np.abs(
            model.core[prefix+site+".weight"].astype(np.float64)), axis=1)))
            for site in ("drive", "time", "gate", "out")}
        a = rms_bound*((81/32)*norms["drive"]
                       +(config.dt_max-config.dt_min)*norms["time"]/4)
        b = (15/16)*rms_bound*norms["gate"]
        scale = abs(config.effective_residual_scale)*norms["out"]
        layers.append(dict(matrix_linf=norms, A=a, B=b, T=1+scale*(b+6*a),
                           V=6*scale*rho))
    cross = np.zeros((config.layers, config.layers))
    for i in range(config.layers):
        for j in range(i):
            cross[i, j] = layers[i]["A"]*layers[j]["V"]*math.prod(
                layers[k]["T"] for k in range(j+1, i))
    k = float(np.max(np.sum(cross, axis=1)))
    epsilon = min(1., (1-rho)/(2*k)) if k else 1.
    return dict(
        model=model.identity, core=model.core_id, runtime=model.runtime,
        exact_receipt=model.exact_receipt, layers=config.layers, width=config.width,
        dt_min=config.dt_min, dt_max=config.dt_max, rms_eps=config.rms_eps,
        residual_scale=config.effective_residual_scale, R=rms_bound, rho=rho,
        layer_bounds=layers, cross_lipschitz=cross.tolist(), K=k, epsilon=epsilon,
        q=rho+epsilon*k, weights=[epsilon**i for i in range(config.layers)],
        norm_equivalence_factor=epsilon**(-(config.layers-1)))


def main():
    directory = Path(__file__).parent
    sources = [directory/name for name in ("model.py", "task.py", Path(__file__).name)]
    fingerprints = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    alpha, beta, gamma = Fraction(469, 2474), Fraction(2944, 11133), Fraction(640, 3711)
    call_bound = (3*alpha+6*beta)/2+Fraction(4, 27)*(alpha+4*beta)+2*gamma
    result = dict(
        schema="hepta.hcsn.network-stability-symbolic-bound-evaluation.v1",
        source_sha256=fingerprints, numpy=np.__version__,
        scope="Renewal-only symbolic formulas evaluated at two actual stored-weight models.",
        arithmetic="ordinary F64 evaluation; not outward-rounded interval arithmetic",
        certified_numerical_upper_bounds=False,
        call_derivative_rational=dict(numerator=call_bound.numerator,
                                      denominator=call_bound.denominator,
                                      strictly_less_than_two=call_bound < 2),
        profiles=dict(default_smoke=evaluate(Stem.direct()),
                      authored_seed=evaluate(authored_seed())),
        limitations=[
            "The symbolic proof is separate from these approximate formula values.",
            "No empirical runtime recovery time or semantic capability follows.",
            "Theta and exact-receipt directions are not included in these norms.",
            "No model parameter, runtime or previous diagnostic receipt is changed.",
        ])
    assert fingerprints == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    path = directory/"NETWORK_STABILITY_BOUNDS.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)+"\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
