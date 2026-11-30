"""Exact sufficiency and Monte Carlo checks for the free-boundary inter-layer port."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.special import ndtr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, default=Path("carrier_sufficiency_results.json"))
    args = ap.parse_args()
    cells = np.array([(1.0, 0.25), (1.0, 0.50), (2.0, 0.25), (2.0, 0.50)])
    boundaries, gaps = cells.T
    ports = {"both": np.arange(4), "absolute_boundary": boundaries,
             "absolute_margin": gaps, "log_relative_margin": np.log1p(gaps / boundaries)}
    rng = np.random.default_rng(20261130)
    # Endpoints and bridge crossings give continuous-time path events with no grid bias.
    sigma, drift, horizon = 0.45, -0.07125, 0.50
    counts = 250000
    normal, uniform = rng.normal(size=(4, counts)), rng.uniform(size=(4, counts))
    doc = {"source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "seed": 20261130, "trials_per_cell": counts, "sigma": sigma, "drift": drift,
           "horizon": horizon, "states_B_gap": cells.tolist(), "runs": {}}
    for d in (0.0, 0.20):
        x = np.log1p((gaps - d)/boundaries)
        vol = sigma * np.sqrt(horizon)
        p = ndtr((-x - drift*horizon)/vol) + np.exp(-2*drift*x/sigma**2)*ndtr((-x + drift*horizon)/vol)
        terminal = x[:,None] + drift*horizon + vol*normal
        bridge_prob = np.exp(-2*x[:,None]*np.maximum(terminal, 0)/(vol**2))
        hit = (terminal <= 0) | (uniform < bridge_prob)
        pp = {}
        for name, keys in ports.items():
            forecast = np.array([p[keys==k].mean() for k in keys])
            pair_difference = ((hit - forecast[:,None])**2 - (hit - p[:,None])**2)
            # Stratified SE for paired loss, conditional on the specified four equiprobable cells.
            se = np.sqrt(pair_difference.var(axis=1, ddof=1).sum() / counts) / len(cells)
            pp[name] = {"forecasts": forecast.tolist(),
                        "exact_excess_brier": float(np.mean((p-forecast)**2)),
                        "simulated_excess_brier": float(pair_difference.mean()),
                        "simulated_standard_error": float(se)}
        doc["runs"][str(d)] = {"conditional_probabilities": p.tolist(),
                               "empirical_probabilities": hit.mean(axis=1).tolist(), "ports": pp}
    args.output.write_text(json.dumps(doc, indent=2)+"\n")

if __name__ == "__main__":
    main()
