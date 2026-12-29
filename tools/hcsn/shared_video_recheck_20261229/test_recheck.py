"""CPU-only synthetic checks and mutation tests. No checkpoint or DAVIS subset needed."""
from copy import deepcopy
import json
import math
from pathlib import Path

import numpy as np

from exact import C, N, P, Q, SIZES, TAGS, check, compare, lift, measure, pair, read
from controls import local_features, motions, rollout
from recheck import DOCS, publication_sanity


def main():
    artifact = json.loads(read(Path(DOCS)/"CHECK.json", 40000))["rechecked"]
    publication_sanity(artifact)
    rejected = 0

    def expect_failure(op):
        nonlocal rejected
        try:
            op()
        except ValueError:
            rejected += 1
            return
        raise AssertionError("accepted mutation")

    for name in TAGS:
        for field in ("mse", "q32_sse"):
            alt = deepcopy(artifact)
            alt["scores"][name][field] = "5" if field == "q32_sse" else 1.
            expect_failure(lambda: publication_sanity(alt))
    for name in SIZES:
        for kind in ("placement", "passed", "scaling"):
            alt = deepcopy(artifact)
            alt["gates"][name][kind] = not alt["gates"][name][kind]
            expect_failure(lambda: publication_sanity(alt))
        for ctrl in artifact["gates"][name]["compares"]:
            for key in ("wins", "horizons", "relative_gain", "nonworse_captures", "passed"):
                alt = deepcopy(artifact)
                p = alt["gates"][name]["compares"][ctrl]
                p[key] = not p[key] if key == "passed" else p[key]+1
                expect_failure(lambda: publication_sanity(alt))
    for i in (0, 16, 17, 33):
        d = dict(windows=[0.]*34)
        d["windows"][i] = 1e-10
        expect_failure(lambda: compare(dict(windows=[0.]*34), d, {}))
    rgb = np.zeros((N, 4, 32, 32, 3), dtype="<f4")
    truth = lift(rgb)
    rgb[:,::2] = 1.
    score, ints = measure(rgb, truth)
    check(score["mse"] == .5 and score["shared_bias"] == .25 and score["difference_mse"] == 1. and
          score["p90"] == .5 and ints["total"] == (P//2)*Q*Q, "large integer sum")
    rgb[0,0,0,0,0] = 2.**-33
    expect_failure(lambda: lift(rgb))
    origin = np.zeros((4, 32, 32, 3), dtype="<f4")
    expect_failure(lambda: local_features(origin[:3]))
    check(not local_features(origin).any(), "stationary evidence")
    u, n = motions(np.zeros((N, 4, 8, 8, 13)))
    check(n == N*4*64*13 and not u.any(), "zero motion")
    start = np.linspace(0.,1.,C*N, dtype="<f4").reshape(N,32,32,3)
    check(np.array_equal(rollout(start,u),np.repeat(start[:,None],4,axis=1)), "identity map")
    # Exact threshold and one-unit failure, independent of float64 rounding.
    den = 100*10**27
    cmp = dict(total=den, caps=[2,2], horizons=[2]*4, windows=[2]*34)
    test = dict(total=99*10**27, caps=[1,2], horizons=[1,1,1,2], windows=[1]*18+[2]*16)
    check(pair(test,cmp)["passed"], "inclusive one percent")
    for k, v in (("total", test["total"]+1), ("caps",[1,3]), ("horizons",[1,1,2,2]),
                 ("windows",[1]*17+[2]*17)):
        check(not pair(dict(test,**{k:v}),cmp)["passed"], "strict gate")
    check(rejected == 129, "count")
    print(json.dumps(dict(rejected=rejected, boundary_cases=5, zero_motion=True,
                          exact_large_integer=True),sort_keys=True))


if __name__ == "__main__":
    main()
