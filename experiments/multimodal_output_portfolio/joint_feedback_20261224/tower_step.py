"""Reset to the same starting weights, then take a clipped Euclidean step."""
import json
import math
from pathlib import Path
import time
import torch

from tower import Study, ROOT, check, TRAIN, TEST, chunks, fingerprint, identity, seal, value, tree, RADII
from tower import file_hash, assets, peak, output

ARMS = ("tail", "prefix", "full")


def allowed(group, arm):
    tail = group in ("hepta", "suffix")
    return arm == "full" or (arm == "tail" and tail) or (arm == "prefix" and not tail)


class Update:
    def __init__(self, store, source, model, dst, grad, result):
        self.study = s = Study(store, source, model, dst)
        self.manifest = result
        r = json.loads(result.read_bytes())
        check(all(file_hash(ROOT/k) == v for k, v in r["sources"].items()), "source")
        check(r["gradient"]["original"] == s.stamp and r["tensor_file"] == file_hash(grad), "same weights")
        d = torch.load(grad, weights_only=True, mmap=True, map_location="cpu")
        check(list(d) == list(s.all), "order")
        for k, p in s.all.items():
            p.grad = d[k]
        check(fingerprint(s.all, True) == r["gradient"]["derivative"], "same gradients")
        self.g = r["gradient"]
        self.before = {k: p.detach().clone() for k, p in s.all.items()}
        self.family = s.families()
        self.current = set()
        print("baseline and gradients", peak(), flush=True)

    def norm(self, arm):
        return math.sqrt(math.fsum(v["norm"]**2 for k, v in self.g["groups"].items() if allowed(k, arm)))

    @torch.no_grad()
    def set(self, arm, radius):
        s = self.study
        check(arm in ARMS and radius in (0., *RADII), "treatment")
        step_norm = self.norm(arm)
        active = {j for j in self.family if radius and allowed(j, arm)}
        count, dx, slope, clamped = {}, [], [], 0
        for family, params in self.family.items():
            if family not in self.current | active:
                continue
            moved = 0
            for k, p in params.items():
                p.copy_(self.before[k])
                if family not in active or p.grad is None:
                    continue
                p.add_(p.grad, alpha=-radius/step_norm)
                if family == "hepta":
                    key = k.removeprefix("hepta.")
                    cap = 1. if key.startswith("phase.U_") or key == "projection.weight" else 4.
                    clamped += int(torch.count_nonzero(abs(p) > cap))
                    p.clamp_(-cap, cap)
                for u, v, g in zip(chunks(p), chunks(self.before[k]), chunks(p.grad), strict=True):
                    delta = u.double()-v.double()
                    moved += int(torch.count_nonzero(delta))
                    dx.append(float(delta.square().sum()))
                    slope.append(float((delta*g.double()).sum()))
            if family in active:
                count[family] = moved
        self.current = active
        change = math.sqrt(math.fsum(dx))
        estimate = -math.fsum(slope)
        stamp = fingerprint(s.all)
        check((radius == 0. and stamp == s.stamp) or
              (radius > 0. and estimate > 0. and change > 0. and stamp != s.stamp), "descent")
        return dict(radius=radius, movement=change, changed=count, clamps=clamped, norm=step_norm,
                    predicted=estimate, weights=stamp, hepta=identity(s.head), suffix=seal(s.live))

    def close(self):
        s = self.study
        self.set("full", 0.)
        s.ctx.check()
        check(fingerprint(s.all, True) == self.g["derivative"] and assets(s.model) == s.revision, "restore")


@torch.no_grad()
def objective(t, arm, radius):
    s = t.study
    start = time.monotonic()
    report = t.set(arm, radius)
    values = []
    for i in TRAIN:
        if arm == "tail":
            # The prefix is unchanged. Compare the first updated case with a raw rerun.
            a = s.ctx.features(s.live, i)
            if i == TRAIN[0]:
                check(torch.equal(s.feature(i), a), "suffix equivalence")
        else:
            a = s.feature(i)
        values.append(s.value(a, i).item())
        print(arm, radius, len(values), round(time.monotonic()-start, 2), flush=True)
    report["ce"] = -math.log(math.fsum(math.exp(-v) for v in values)/len(values))
    report["gain"] = report["ce"]-t.g["base_ce"]
    report["seconds"] = time.monotonic()-start
    print("comparison", arm, radius, report["predicted"], report["gain"], flush=True)
    return report


def train(store, source, model, dst, grad, result, private, out):
    begin = time.monotonic()
    check(not out.exists(), "new freeze")
    private.mkdir(mode=0o700)
    t = Update(store, source, model, dst, grad, result)
    rows = {}
    for arm in ARMS:
        base = t.set(arm, 0.)
        base.update(ce=t.g["base_ce"], gain=0., seconds=0.)
        points = [base]
        for j, radius in enumerate(RADII):
            item = objective(t, arm, radius)
            output(private/f"{arm}-{j}.json", item)
            points.append(item)
        selected = max(points, key=lambda p: (p["ce"], -p["radius"]))
        rows[arm] = dict(points=points, best=selected)
    t.close()
    names = ("tower.py", "tower_batch.py", "tower_step.py", "tower-aggregate.json", "TOWER.md", "join-freeze.json")
    output(out, dict(arms=rows, n=len(TRAIN), sources={k: file_hash(ROOT/k) for k in names},
                     restored=True, seconds=time.monotonic()-begin, peak_kib=peak()))


if __name__ == "__main__":
    import sys
    train(*(Path(k) for k in sys.argv[1:]))
