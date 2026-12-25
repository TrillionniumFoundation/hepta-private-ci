"""Budget-conditional entropic derivative at the same 745,196,716-parameter starting point."""
import time
from pathlib import Path
import json
import math
import sys
import torch

from tower import Study, ROOT, TRAIN, file_hash, tree, value, output, peak, assets, check
from risk_value import evaluate


class Budget(Study):
    def __init__(self, *args):
        super().__init__(*args)
        self.residual = 0.
        self.plain = []

    def value(self, x, i):
        check(i in TRAIN, "training only")
        _, logits, r, _ = tree(self.head, x, self.ctx.targets(i))
        ans = value(logits, r, "budget")
        with torch.no_grad():
            law = torch.stack(logits).softmax(1).numpy()
            check_value = evaluate(law, r.detach().numpy(), "budget")[0]
            self.residual = max(self.residual, abs(check_value-float(ans)))
            self.plain.append(float(value(logits, r, "fixed")))
        return ans


def run(store, source, model, dst, fixed_grad, saved_grad, out):
    start = time.monotonic()
    check(not saved_grad.exists() and not out.exists(), "fresh outputs")
    ref = json.loads((store/"tower-aggregate.json").read_bytes())
    pilot = json.loads((store/"tower-first.json").read_bytes())
    for record in (ref, pilot):
        check(all(file_hash(ROOT/k) == v for k, v in record["sources"].items()), "source")
    check(file_hash(fixed_grad) == ref["tensor_file"], "fixed gradient")
    s = Budget(store, source, model, dst)
    check(s.stamp == ref["gradient"]["original"], "initial")
    gradient = s.pull(TRAIN)
    fixed = -math.log(math.fsum(math.exp(-v) for v in s.plain)/len(TRAIN))
    check(s.residual < 1.e-11 and len(s.plain) == len(TRAIN) and abs(fixed-ref["gradient"]["base_ce"]) < 1.e-12,
          "independent price")
    check(gradient["derivative"] != ref["gradient"]["derivative"], "distinguishable gradients")
    for k, v in gradient["groups"].items():
        check(v["connected"] == ref["gradient"]["groups"][k]["connected"] and
              v["n"] == ref["gradient"]["groups"][k]["n"], "same coverage")
    s.ctx.check()
    check(assets(model) == s.revision, "model")
    with saved_grad.open("xb") as f:
        torch.save({k:p.grad for k, p in s.all.items()}, f)
    names = ("TOWER_RISK.md", "tower.py", "tower_budget.py", "risk_value.py", "tower-first.json",
             "tower-aggregate.json", "tower-search.json", "join-freeze.json")
    output(out, dict(gradient=gradient, tensor_file=file_hash(saved_grad), fixed=fixed, residual=s.residual,
                     peak_kib=peak(), seconds=time.monotonic()-start,
                     sources={k: file_hash(ROOT/k) for k in names}))


if __name__ == "__main__":
    run(*(Path(p) for p in sys.argv[1:]))
