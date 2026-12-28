"""Choose a peer or wait from visible flags and cross-fitted symbolic rollouts."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = HERE.parents[1] / "decentralized-cell-learning-r13-20261212" / "organic"
sys.path.insert(0, str(D))
from train import (C, F, K, N, X, Y, active, binary, bits, evaluate, expanded, f,
                   lag, norm, np, readout, srcbit, teachers, test_overlap)
from sklearn.ensemble import ExtraTreesRegressor
from fallback import rank, interpret, program


def reward(y, replied):
    """Integer increments of 1/64. Local waiting requires no peer."""
    return 64 * y[:, 0].astype(int) - 4 * y[:, 2] - np.asarray(replied, int)


def packet(ids):
    flags = np.column_stack([binary[ids], lag[ids, 9:]]).astype('u1')
    return np.column_stack([f['now'][ids].view('u1'), f['past'][ids].view('u1'),
                            np.packbits(flags, axis=1)]).tobytes()


def forward(payload, weights):
    """Unpack features, apply the R13 normalization and send 40 Q14 scores."""
    rows = np.frombuffer(payload, 'u1').reshape(-1, 1039)
    now = rows[:, :512].view('i1').astype(float)
    past = rows[:, 512:1024].view('i1').astype(float)
    flags = np.unpackbits(rows[:, 1024:], axis=1)
    x = norm(np.column_stack([norm(now), norm(past) * 0.65, flags[:, :61] * 0.5,
                              flags[:, 61:113] * 0.25, np.ones(len(rows))]))
    return encode(x @ weights)


def encode(scores):
    return np.rint(scores[:, :-1] * 16384).clip(-32768, 32767).astype('<i2')


def decode(values):
    # Last column is the non-executable catch-all.
    return np.pad(values.astype(float), ((0, 0), (0, 1)))


def fit(experts, h, tr, te):
    payoff = np.zeros((N, 2 * len(experts)), dtype=int)
    weights = []
    for z, mask in enumerate(experts):
        for fold in range(5):
            rows = tr[(K[tr] != fold) & (srcbit[tr] & mask > 0)]
            ids = tr[K[tr] == fold]
            head = readout(rows)
            if fold == h:
                assert not len(ids)
                weights.append(head)
                continue
            score = decode(encode(X[ids] @ head))
            for mode in range(2):
                if mode:
                    score[:, 0] = -65536
                payoff[ids, 2*z+mode] = reward(evaluate(ids, score), 1) - 64 * (~active[ids])
    tree = ExtraTreesRegressor(n_estimators=32, min_samples_leaf=16, random_state=1700+h)
    tree.fit(expanded[tr], payoff[tr])
    return tree.predict(expanded[te]), weights


def choose(pred, selected):
    cols = np.flatnonzero(np.repeat(selected, 2))
    scores = pred[:, cols]
    return np.where(scores.max(1) > 0, cols[scores.argmax(1)], -1)


def play(te, scores, choice):
    scores[(choice >= 0) & (choice % 2 == 1), 0] = -65536
    return np.column_stack([evaluate(te, scores), choice])


def sparse(te, weights, choice, local=None):
    # Group selected requests by peer. Responses never depend on dialogue memory.
    scores = np.zeros((len(te), C))
    if local is not None:
        scores[:] = local
    wire = 0
    for i, head in enumerate(weights):
        selected = choice // 2 == i
        if not selected.any():
            continue
        payload = packet(te[selected])
        reply = forward(payload, head).tobytes()
        wire += len(payload) + len(reply)
        scores[selected] = decode(np.frombuffer(reply, '<i2').reshape(-1, C-1))
    assert wire == 1119 * int((choice >= 0).sum())
    return play(te, scores, choice)


def local_gate(h, tr, te):
    # Output classes follow training prevalence only. Wait outranks a missing macro.
    common = 1 + np.argsort(-np.bincount(Y[tr], minlength=C)[1:-1], kind='stable')[:6]
    payoff = np.zeros((len(tr), 6), dtype=int)
    for j, code in enumerate(common):
        table = np.zeros((len(tr), C))
        table[:, code] = 1
        payoff[:, j] = reward(evaluate(tr, table), 0) - 64 * (~active[tr])
    tree = ExtraTreesRegressor(n_estimators=32, min_samples_leaf=16, random_state=1700+h)
    tree.fit(expanded[tr], payoff)
    pred = tree.predict(expanded[te])
    scores = np.zeros((len(te), C))
    scores[:, common] = pred
    return scores


def fold(source, h, tr, te):
    available = bits[bits != srcbit[te[0]]]
    pred, weights = fit(available, h, tr, te)
    route = choose(pred, [True] * 3)
    out = {'7': sparse(te, weights, route)}

    # Independently materialize all peers for ablations, then verify sparse replay.
    table = np.array([decode(encode(X[te] @ head)) for head in weights])

    def replay(choice):
        issued = choice >= 0
        scores = np.zeros((len(te), C))
        scores[issued] = table[choice[issued] // 2, np.flatnonzero(issued)]
        return play(te, scores, choice)

    assert np.array_equal(replay(route), out['7'])
    packed = rank(pred)
    local = local_gate(h, tr, te)
    out['local'] = play(te, local.copy(), np.full(len(te), -1, int))
    for mask in range(8):
        selected = np.array([1, 2, 4]) & mask > 0
        fallback = interpret(program(), packed | mask).astype(int) - 1
        if not mask:
            assert np.all(fallback == -1)
            continue
        assert np.array_equal(fallback, choose(pred, selected))
        if mask != 7:
            out[str(mask)] = replay(fallback)
        if mask in (1, 2, 4, 7):
            # Consult only if the predicted surplus exceeds that of every local option.
            ask = choose(pred - local.max(axis=1, keepdims=True), selected)
            out[f'hybrid{mask}'] = sparse(te, weights, ask, local)
    for j in range(3):
        out[f'copy{j}'] = replay(np.where(route < 0, -1, j * 2 + route % 2))
    for seed in range(12):
        alt = route.copy()
        rng = np.random.default_rng(1000*teachers.index(source) + 100*h + seed)
        for mode in range(2):
            sel = (route >= 0) & (route % 2 == mode)
            alt[sel] = rng.permutation(route[sel])
        assert sorted(route) == sorted(alt)
        out[f'r{seed}'] = replay(alt)
    p, pooled = fit([sum(available)], h, tr, te)
    out['pool'] = sparse(te, pooled, choose(p, [True]))
    return out


def run():
    test_overlap()
    results = {}
    for source, h, tr, te in F:
        print(source, h, file=sys.stderr, flush=True)
        for name, y in fold(source, h, tr, te).items():
            if name not in results:
                results[name] = np.empty((N, 5), int)
            results[name][te] = y
    return results
