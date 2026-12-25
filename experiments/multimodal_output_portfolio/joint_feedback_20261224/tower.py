"""Exact feature cut for the registered E64 and 73-leaf joint value. No media writer."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import resource
import sys
import time

import torch

from join_base import Context, TRAIN, TEST, tree, value, identity, seal, check
from tail_cache import stage, Tail, input_bytes, pool, preprocess, output, assets

ARM = "fixed_update"
ROOT = Path(__file__).resolve().parent
RADII = (2.**-10, 2.**-8, 2.**-6)
LIM = 1048576


def file_hash(path):
    with Path(path).open("rb") as h:
        return __import__("hashlib").file_digest(h, "sha256").hexdigest()


def chunks(tensor):
    check(tensor.layout == torch.strided and tensor.is_contiguous(), "dense layout")
    return tensor.detach().view(-1).split(LIM)


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def fingerprint(pairs, train=False):
    h = sha256()
    for k, p in pairs.items():
        b = p.grad if train else p
        h.update((k+"\0").encode())
        if b is None:
            h.update(b"absent")
        else:
            for x in chunks(b):
                h.update(memoryview(x.numpy()).cast("B"))
    return h.hexdigest()


class Study:
    def __init__(self, store, source, model, dst):
        t0 = time.monotonic()
        self.ctx = Context(store, source/"bank_01", model, dst)
        self.pin = store/"join-freeze.json"
        receipt = json.loads(self.pin.read_bytes())
        self.meta = receipt["fit"][ARM]
        checkpoint = store/"join-weights1"/(ARM+".pt")
        self.cold, self.head = self.ctx.restore(checkpoint, self.meta)
        rows, bank, codec, revision, processor, enc = stage(model, source)
        self.rows, self.bank, self.codec = rows, bank, codec
        self.revision, self.processor, self.enc = revision, processor, enc
        self.model = model
        self.live = Tail(enc)
        check(seal(self.live) == self.ctx.initial_suffix == receipt["encoder"], "model baseline")
        self.live.load_state_dict(self.cold.state_dict(), strict=True)
        check(seal(self.live) == self.meta["encoder"], "suffix installation")
        self.ency = dict(enc.named_parameters())
        self.hepta = dict(self.head[0].named_optimizer_tensors(*self.head[1:]))
        check(len(self.hepta) == 18 and sum(t.numel() for t in self.hepta.values()) == 825228, "hepta")
        self.suffix = {id(p) for p in self.live.parameters()}
        check(len(self.suffix) == 5 and self.suffix <= {id(p) for p in self.ency.values()}, "coverage")
        self.all = {**self.ency, **{"hepta."+k: p for k, p in self.hepta.items()}}
        self.stamp = fingerprint(self.all)
        self.prepared = {}
        print("model ready", time.monotonic()-t0, peak(), flush=True)

    def inputs(self, i, t):
        key = (i, t)
        if key not in self.prepared:
            ref = self.rows[i]["inputs"][t]
            b = preprocess(t, input_bytes(self.bank, ref), self.codec, self.processor)
            self.prepared[key] = b
        return self.prepared[key]

    def embed(self, i, t, compare=False):
        batch = self.inputs(i, t)
        z = self.enc(**batch).last_hidden_state
        mask = batch["attention_mask"].unsqueeze(-1).float()
        if compare:
            h, l, v, _ = self.ctx.rows[4*i+t]
            with torch.no_grad():
                check(torch.equal(v, mask) and torch.equal(z, self.cold(h, l)), "input or token drift")
        return pool(z, mask)

    def feature(self, i):
        return torch.cat([self.embed(i, t) for t in range(4)], 0)

    def value(self, x, i):
        _, logits, r, _ = tree(self.head, x, self.ctx.targets(i))
        return value(logits, r, "fixed")

    def part(self, k, p):
        if k.startswith("hepta."):
            return "hepta"
        return "suffix" if id(p) in self.suffix else k.split(".")[0]

    def families(self):
        family = defaultdict(dict)
        for k, p in self.all.items():
            family[self.part(k, p)][k] = p
        return dict(family)

    def pull(self, ids):
        self.enc.requires_grad_(True)
        self.cold.requires_grad_(True)
        check(not self.enc.training and all(p.requires_grad and p.grad is None for p in self.all.values()),
              "new gradients only")
        terms = []
        absolute = relative = 0.
        times = [0.]*4
        cotangent = [0.]*4
        start = time.monotonic()
        for i in ids:
            check(i in TRAIN, "gradient set")
            a = self.ctx.features(self.cold, i)
            a.retain_grad()
            loss = torch.exp(-self.value(a, i))
            loss.backward()
            terms.append(loss.item())
            check(torch.isfinite(a.grad).all(), "joint cotangent")
            for t in range(4):
                clock = time.monotonic()
                x = self.embed(i, t, True)
                check(torch.equal(x, a[t:t+1]), "forward cut")
                v = a.grad[t:t+1]
                cotangent[t] += float(v.double().square().sum())
                x.backward(v)
                del x, v
                times[t] += time.monotonic()-clock
                print("tower", len(terms), t, round(times[t], 2), peak(), flush=True)
            del loss, a
            for k, p in self.live.named_parameters():
                ref = self.cold.get_parameter(k).grad
                diff = p.grad-ref
                absolute = max(absolute, float(diff.abs().max()))
                relative = max(relative, float(diff.double().norm()/(1.e-15+ref.double().norm())))
            print("cut", len(terms), absolute, relative, peak(), flush=True)
        check(absolute < 2.e-6 and relative < 1.e-5, "suffix cotangent")
        z = math.fsum(terms)
        for p in self.all.values():
            if p.grad is not None:
                p.grad.div_(z)
        report = {}
        for group, params in self.families().items():
            absent, zero = [], []
            active = size = connected = 0
            norms = []
            for k, p in params.items():
                size += p.numel()
                if p.grad is None:
                    absent.append(k)
                    continue
                connected += p.numel()
                nz = 0
                for c in chunks(p.grad):
                    nz += int(torch.count_nonzero(c))
                    norms.append(float(c.double().square().sum()))
                if not nz:
                    zero.append(k)
                active += nz
            report[group] = dict(n=size, tensors=len(params), norm=math.sqrt(math.fsum(norms)),
                                 connected=connected, nonzero=active, absent=absent, zero=zero)
            print("grad", group, size, connected, active, report[group]["norm"], flush=True)
        check(all(math.isfinite(v["norm"]) for v in report.values()), "finite")
        check(fingerprint(self.all) == self.stamp and identity(self.head) == self.meta["hepta"], "parameters")
        return dict(samples=len(ids), encoders=4*len(ids), groups=report, base_ce=-math.log(z/len(ids)),
                    original=self.stamp, derivative=fingerprint(self.all, True), absolute=absolute,
                    relative=relative, revision=self.revision, checkpoint=self.meta["file"],
                    manifest=file_hash(self.pin), cotangent_l2=[math.sqrt(s)/z for s in cotangent],
                    timings=times, seconds=time.monotonic()-start, peak_kib=peak())


def first(store, source, model, dst, out):
    begin = time.monotonic()
    s = Study(store, source, model, dst)
    r = s.pull(TRAIN[:1])
    s.ctx.check()
    check(assets(model) == s.revision, "assets")
    names = ("tower.py", "join_base.py", "tail_cache.py", "retrieval.py", "encoder-assets.json", "join-freeze.json")
    output(out, dict(gradient=r, seconds=time.monotonic()-begin, sources={k: file_hash(ROOT/k) for k in names}))


if __name__ == "__main__":
    first(*(Path(k) for k in sys.argv[1:]))
