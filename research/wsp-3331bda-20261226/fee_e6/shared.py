"""Public archived E6 only. Imports check the underlying source and model."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from collections import Counter, defaultdict
import sys
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT/'neuron_evidence'))
sys.path.insert(0, str(ROOT/'risk_e6'))
for file, expected in [
    (HERE/'PROTOCOL.md', '0808b5797cf4075375e1fd024a878f70a85d39cc9dbd241006be40ad935f5421'),
    (ROOT/'risk_e6/oracle.py', 'd51c28fd46a1176db0c115a48a80023bc6cb5d9db07a2f54f0c338aa0516a5d8'),
    (ROOT/'risk_e6/run.py', '4af85424c5f9867f7dafafc5eb4acfb89aa4ddcb3829cde3db7127ae9b014b62'),
    (ROOT/'neuron_evidence/guard.py', 'f35f47bdecad65bb6a4527669503d0fa047e2c342858d63200cc0e8fe3ad9ec2')]:
    assert sha256(file.read_bytes()).hexdigest() == expected
import guard
import oracle as o
import run as r
from guard import ex, BASE, CTX, OWN, MODEL, E6, np, context, worlds, children, TERMINAL
from experiment import codec, risk, ENUM


SEEDS = dict(train=902756311, test=902756493, bootstrap=902756745)
READOUT = ('q147', 'q147_adam', 'q150', 'q150_adam')
GATES = ('h49', 'proxy50', 'fee50', 'fee50_adam')


def digest(x):
    return sha256(context.canonical(x).encode()).hexdigest()


def pins(*names):
    return {name: sha256((HERE/name).read_bytes()).hexdigest() for name in ('shared.py', *names)}


def training():
    return worlds.sample(SEEDS['train'], 64, 'fee_train')


def tests():
    trial = worlds.sample(SEEDS['test'], 512, 'fee_test')
    sig = lambda p: digest({k:p[k] for k in worlds.DOMAIN})
    previous = [p for seed, n in ((451928171,128), (451928519,512), (764110423,2048))
                for p in worlds.sample(seed, n, 'previous')]
    panels = {'iid': trial, 'stress': [r.stress(p) for p in trial]}
    all_worlds = previous + training() + panels['iid'] + panels['stress']
    assert len(set(map(sig, all_worlds))) == len(all_worlds)
    return panels


def tail_atom(rows):
    payoff = defaultdict(F)
    for r0 in rows:
        for reward, weight in r0['payoff'].items():
            payoff[reward] += weight/len(rows)
    assert sum(payoff.values()) == 1
    remaining = F(1,20)
    for reward, mass in sorted(payoff.items()):
        remaining -= mass
        if remaining <= 0:
            eta = -reward
            assert worlds.pool(rows, eta)['eta_gap'] == 0
            return eta
    raise AssertionError


def feature(c, eta):
    return float(max(F(0), c + 1 - eta))


def proxy(p, s):
    return F(float(s['elapsed']*p['latency_price'] + (3-s['budget'])*.05))


def graph(p, law):
    states, lawdata, posterior, _ = worlds.graph(CTX, BASE, law, ENUM, p, MODEL)
    aug = risk.augment(lawdata, states, Counter())
    return states, lawdata, posterior, aug


def attached(states, lawdata, posterior, aug):
    return o.Graph([states[i]['tick'] for i, _ in aug['keys']], lawdata, posterior, aug,
                   b'', bytes(4 if 2*posterior[i] <= 1 else 5 for i, _ in aug['keys']), b'', b'')


def policy_rows(g, eta, mandatory):
    """Exact current-action support and root optimum. Future actions use real costs."""
    values, rows = [None]*len(g.tick), [None]*len(g.tick)
    act = bytearray(len(g.tick))
    for n in reversed(range(len(g.tick))):
        i, fee = g.aug['keys'][n]
        p = g.p[i]
        u = lambda reward: reward-5*max(-reward-eta, F(0))
        good, bad = u(1-fee), u(-1-fee)
        q = {4: good-p*(good-bad), 5: bad+p*(good-bad)}
        if not mandatory:
            q[0] = u(-fee)
        for a in (1,2,3):
            edges = g.aug['edges'][n][a]
            if edges:
                q[a] = sum(w*values[j] for w,j,_ in edges)
        act[n] = min(q, key=lambda a: (-q[a], a))
        values[n] = q[act[n]] - F(1,100)
        rows[n] = q
    return rows, bytes(act), values[0]-eta/4
