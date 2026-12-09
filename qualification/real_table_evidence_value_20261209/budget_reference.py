"""Exact descriptive finite-cohort law under uniformly chosen eight reads."""
import json
import math
import sys
from collections import Counter
from pathlib import Path

scores = Path(sys.argv[1])
panel = json.loads((scores / "summary.json").read_text())["test"]
n = panel["cases"]
k = n // 4
helped = panel["opportunities"]
hurt = panel["harmful_if_look"]
stable = n - helped - hurt
counts = Counter()
for h in range(min(helped, k) + 1):
    for d in range(min(hurt, k - h) + 1):
        unaffected = k - h - d
        if 0 <= unaffected <= stable:
            counts[h - d] += (math.comb(helped, h) * math.comb(hurt, d)
                              * math.comb(stable, unaffected))
denominator = math.comb(n, k)
assert sum(counts.values()) == denominator
mean = sum(v * f for v, f in counts.items()) / denominator
assert math.isclose(mean, k * (helped - hurt) / n, abs_tol=1e-12)
result = {
    "n":n, "k":k, "correction_opportunities":helped, "harm_opportunities":hurt,
    "possible_subsets":denominator, "net_corrections_numerators":dict(sorted(counts.items())),
    "uniform_expected_net_corrections":mean,
    "fully_informed_upper_bound":max(counts),
    "fully_informed_lower_bound":min(counts),
    "interpretation":"Finite-cohort uniform selection reference and oracle bounds. It conditions on this panel's two potential answers. No new model calls or benchmark significance claim."
}
(scores / "uniform_budget_reference.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result))
