"""Archive and conditional synthetic scaling. Never count repeated donors as new users."""
import argparse
import json
from pathlib import Path

import numpy as np

from student.retail import check
from ...transport import PIN, registration
from ..schedules import DELTA, EPS, REPEATS, distance
from ..study import evaluate
from ..utility import Proxy
from .mechanisms import (MESSAGES, METHODS, PENALTIES, clean, encode, hypothetical, latest,
                         logical_bytes, sensitivity)
from .population import SEED, moments, populations, survivors

NOISE_SEED = 24122802
ORIGINAL = dict(completed=752, approved=376, wrong_proposals=1404)


def run(repo, binary):
    registration()
    donors = survivors(repo)
    proxy = Proxy(repo)
    rng = np.random.default_rng(NOISE_SEED)
    controls, grid, verified = [], [], {}
    for origin, n, weights in populations(donors):
        for width in (64, 8):
            g, b = moments(donors, weights, width)
            for penalty in PENALTIES:
                exact = clean(g, b, penalty)
                heads, _ = encode(exact, width)
                baseline = proxy.score(heads)
                profile = dict(origin=origin, slots=n, features=width, penalty=penalty)
                controls.append(dict(**profile, scores=baseline))
                key = f"clean_{width}"
                if key not in verified:
                    verified[key] = proxy.verify(heads.tolist(), binary)
                for releases in MESSAGES:
                    for method in METHODS:
                        delta = sensitivity(method, penalty, n, releases)
                        for copies in (10, 100):
                            check(delta == sensitivity(method, penalty, n, releases, copies),
                                  "replay sensitivity drift")
                        for eps in EPS:
                            sigma = delta / distance(eps)
                            draws = []
                            for _ in range(REPEATS):
                                w = latest(g, b, exact, penalty, method, sigma, rng)
                                heads, scaled = encode(w, width)
                                scores = proxy.score(heads)
                                check(scores["out_of_range"] == 0, "invalid native range")
                                draws.append(dict(**scores, scaled=scaled))
                                key = f"{method}_{width}"
                                if key not in verified:
                                    verified[key] = proxy.verify(heads.tolist(), binary)
                            summary = evaluate(draws, proxy, ORIGINAL)
                            reduced = {field: [values["mean"], values["sd"]]
                                       for field, values in summary.items() if field in ORIGINAL}
                            grid.append(dict(**profile, method=method, releases=releases, epsilon=eps,
                                             sensitivity=delta, sigma=sigma,
                                             total_bytes=logical_bytes(method, width, releases),
                                             mean_sd=reduced, mean_scaled=summary["scaled"]["mean"],
                                             utility_pass=summary["pass"],
                                             completion_change=reduced["completed"][0]-baseline["completed"]))
    check(len(verified) == 6 and len(grid) == 128, "incomplete verification")
    return dict(pin=PIN, donors=len(donors), archive_rows=sum(map(len, donors)),
                bootstrap_seed=SEED, noise_seed=NOISE_SEED, repeats=REPEATS, delta=DELTA,
                hypothetical=hypothetical(grid), checked_copy_factors=[10, 100],
                native_checks=verified, controls=controls, grid=grid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tau_root", type=Path)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.tau_root, args.binary), indent=2, sort_keys=True))
