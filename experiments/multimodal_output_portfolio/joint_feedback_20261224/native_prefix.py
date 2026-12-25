"""Use two unsigned HIA reductions to choose among five finite IEEE-754 prices.

Floating point scoring is performed on the host. The exact lexicographic
choice and the settled ledger are checked separately from economic optimality.
"""
from pathlib import Path
import sys
import json
import time
from hashlib import sha256

from native_decision import bind, ELF
from tree_policy import (initialize, Law, Book, K, DESIGN, require, torch, np, utility,
                         inverse, BASE, digest, check_sources, read, indices, codebook)
from tree_safe import (conditional_data, transform_delta, lower, MODELS, grouped)


class Decide:
    def __init__(self, path):
        self.fn = bind(path)
        self.calls = self.rows = self.high_ties = self.low_needed = self.all_invalid = 0

    def minimum(self, x):
        self.calls += len(x)
        return np.fromiter((self.fn(*a) for a in x.tolist()), dtype=np.int64, count=len(x))

    def select(self, values, valid):
        require(values.shape[-1] == 5 and np.isfinite(values).all(), "five finite prices")
        x = values.astype(np.float64).reshape(-1, 5)
        keep = np.broadcast_to(valid, values.shape).reshape(-1, 5)
        x[x == 0.] = 0.
        bits = x.view(np.uint64)
        key = np.where(x < 0., bits, bits ^ np.uint64(2**63-1))
        key[~keep] = np.uint64(2**64-1)
        hi, lo = (key >> 32).astype(np.uint32), key.astype(np.uint32)
        i = np.arange(len(x))
        pivot = self.minimum(hi)
        match = hi == hi[i, pivot, None]
        # Fill all high-word losers with the FIRST high winner's actual low word.
        # A fixed sentinel 0xffffffff would lose the tie rule at that endpoint.
        small = self.minimum(np.where(match, lo, lo[i, pivot, None]))
        choice = np.where(match[i, small], small, pivot)
        possible = keep.any(1)
        reference = np.where(keep, x, -np.inf).argmax(1)
        require(np.array_equal(choice, reference), "lexicographic choice")
        self.rows += len(i)
        self.high_ties += int((possible & (match.sum(1) > 1)).sum())
        self.low_needed += int((possible & (pivot != choice)).sum())
        self.all_invalid += int((~possible).sum())
        shape = values.shape[:-1]
        return (choice.reshape(shape), np.where(possible, x[i, choice], 0.).reshape(shape),
                possible.reshape(shape))

    def report(self):
        return {k:v for k, v in vars(self).items() if k != "fn"}


def challenge(op):
    largest = np.finfo(float).max
    near = np.nextafter(0., 1.)
    suffix = np.array([0xbff00000ffffffff], np.uint64).view(np.float64)[0]
    special = np.array([[0., -0., -near, 0., near], [-3., suffix, -2., -4., -7.],
                        [-largest, largest, largest, 8., near],
                        [-1., -2., np.nextafter(-1., 0.), -4., -5.],
                        [np.nextafter(1., 2.), 1., 1., 1., 1.]])
    rng = np.random.default_rng(19752)
    x = rng.bytes(5*24000*8)
    z = np.frombuffer(x, dtype=np.float64).reshape(-1, 5)
    z = z[np.isfinite(z).all(1)]
    close = 1.+rng.integers(0, 65536, size=(2048, 5))*np.spacing(1.)
    mix = np.vstack((special, close, z))
    flags = rng.integers(0, 2, size=mix.shape).astype(bool)
    flags[:len(special)] = True
    flags[-1] = False
    picks, _, _ = op.select(mix, flags)
    require(picks[:5].tolist() == [4, 1, 1, 2, 0], "host examples")
    for bad in (-np.inf, np.inf, np.nan):
        try:
            op.select(np.array([[bad, 1., 1., 1., 1.]]), np.ones(5, bool))
            raise AssertionError("exceptional input")
        except ValueError:
            pass
    return op.report()


def unpack(law, states, index=0):
    plan = []
    prior = np.zeros(len(law.size[0]), np.int64)
    for t, pick in enumerate(states):
        q = pick[index, prior, np.arange(len(prior))]
        plan.append(q.tolist())
        prior = (5*prior+q)[law.parent[t]]
    return plan


def collapse(op, score, valid):
    n, width, nodes = score.shape
    shape = (n, width//5, 5, nodes)
    flags = valid.reshape(shape[1:]).swapaxes(-1, -2)
    table = score.reshape(shape).swapaxes(-1, -2)
    pick, price, possible = op.select(table, flags)
    require((possible == possible[0]).all(), "common constraints")
    return pick, price, possible[0]


def native_program(op, law, book, y, data):
    # Recombine the two nominal and nine lower games with HIA-selected values.
    rho = np.array([z for k, z in MODELS])
    unknown = np.array([k == "unknown" for k, z in MODELS])
    risk = [np.stack((x, np.full_like(x, BASE))) for x in law.beta]
    states = [None]*3
    price = viable = None
    for t in reversed(range(4)):
        g = law.tree.raw[t]
        w = K//min(K, 5**(1+t))
        ok, avg, pairs, external = data[t]
        active = np.logical_and.reduce(book.good[::w, law.leaf[law.at[t]], :t+1], axis=2)
        b = risk[t]
        moment = np.stack([law.means(utility(y[::w, :, t], beta[g]), t) for beta in b])
        if t != 3:
            p = law.parent[t]
            def group(x, minimum=False):
                return grouped(x, p, law.size[t+1], law.size[t], minimum)
            eligible = active & group(viable, True)
            # Use the same summation order as the frozen policy to isolate the integer choice.
            nxt = utility(price[:2], b[:, None, p])
            kids = law.tree.raw[t+1]
            joint = np.stack([law.means(z[:, kids], t) for z in nxt])
            moment = (moment+(3-t)*joint)/(4.-t)
            k = (3-t)*lower(price[2:], b[0, p], risk[t+1][0])
            nominal = avg+group(k)
            stress = np.where(unknown[:, None, None], external+group(k, True), group(k+pairs, True))
        else:
            eligible = active
            nominal = avg[None]
            stress = np.where(unknown[:, None, None], external, pairs)
        fixed = inverse(moment, b[:, None, :])
        shield = (nominal+rho[:, None, None]*(stress-nominal))/(4.-t)
        values = np.concatenate((fixed, shield), axis=0)
        if t == 3:
            price, viable = values, eligible
        else:
            states[t], price, viable = collapse(op, values, eligible)
    require(viable.all(), "root")
    main = inverse(utility(price[:2, 0], BASE)@law.root, BASE)
    inc = lower(price[2:, 0], BASE, law.beta[0])
    mu = inc@law.root
    delta = mu+rho*(inc.min(-1)-mu)
    return [unpack(law, states, i) for i in range(len(price))], np.r_[main, delta]


@torch.no_grad()
def run(path):
    start = time.monotonic()
    trials = challenge(Decide(path))
    op = Decide(path)
    net, panel, _ = initialize(False)
    law = Law(panel.tree)
    book = Book(net, panel, law)
    nominal, safe = [read(k) for k in ("tree-policy-plans.json", "tree-safe-plans.json")]
    for r in (nominal, safe):
        check_sources(r)
        require(r["codes"] == codebook(panel), "public prefixes")
    err = 0.
    matched = 0
    for i in range(len(DESIGN)):
        book.select(i)
        y = book.all_rewards()
        data, _ = conditional_data(book, transform_delta(y, law))
        policies, values = native_program(op, law, book, y, data)
        refs = [nominal["plans"][i][k] for k in ("recursive", "constant")]+safe["models"][i]["plans"]
        for j, plan in enumerate(refs):
            require(policies[j] == plan["choices"], "same policy")
            matched += sum(map(len, policies[j]))
            err = max(err, abs(values[j]-plan["value" if j < 2 else "lower"]))
        print(i, op.calls, matched, err, flush=True)
    require(err < 3.e-12 and digest(path) == ELF, "values or image")
    names = ("native_prefix.py", "decide.hia", "decision-build.json", "native_decision.py",
             "tree_policy.py", "tree_safe.py", "tree-policy-plans.json", "tree-safe-plans.json")
    dest = Path("native-prefix.json")
    result = dict(challenge=trials, actual=op.report(), policies=len(DESIGN)*(2+len(MODELS)),
                  nodes=matched, error=float(err), elf=ELF, seconds=time.monotonic()-start,
                  sources={k:digest(k) for k in names})
    with dest.open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
