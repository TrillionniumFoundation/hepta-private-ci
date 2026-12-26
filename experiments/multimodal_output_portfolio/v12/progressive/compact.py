"""Compile the four-attempt controller into a 360-byte bit array."""
from base64 import b64encode, b64decode
from hashlib import sha256
from itertools import product
import json
from portable import load, train, torch, np, DEFAULT
from online import ROOT_NODE, evaluate, checked, S, MIN_MOMENT, TOL
from plan import CAP, PROB, MODES, IDX
from experiment import qualities, delta
from check_native import oracle

N = 64
WIDTH = (1 << CAP) - 1
SIZE = (3 * N * WIDTH) // 8
MAX_ONE_HOT_EXCESS = 4*CAP/S


def bellman(graph, terminal):
    """Minimize positive exponential moments. Prefer stopping at equal cost."""
    actions, values = {}, {}
    for node, edges in graph.items():
        best = terminal[IDX[node[0]]].copy()
        choice = np.zeros(len(best), np.uint8)
        for m, p, yes, no in edges:
            alt = p*values[yes] + (1-p)*values[no]
            take = alt < best
            choice[take] = m+1
            best[take] = alt[take]
        actions[node], values[node] = choice, best
    return actions, values[ROOT_NODE]


def compile_tree(graph, actions):
    """Heap-order history slots. 0 means STOP. Low bit first across bytes."""
    word = nodes = decisions = 0

    def visit(k, pos, node):
        nonlocal word, nodes, decisions
        if pos >= WIDTH:
            return
        nodes += 1
        a = int(actions[node][k])
        if not a:
            return
        edge = next((e for e in graph[node] if e[0]+1 == a), None)
        if edge is None:
            raise ValueError("infeasible table entry")
        decisions += 1
        word |= a << (3*(WIDTH*k+pos))
        visit(k, 2*pos+1, edge[3])
        visit(k, 2*pos+2, edge[2])

    for k in range(N):
        visit(k, 0, ROOT_NODE)
    packed = word.to_bytes(SIZE, "little")
    return packed, dict(visited=nodes, nonzero=decisions, bytes=len(packed),
                        sha256=sha256(packed).hexdigest(), packed=b64encode(packed).decode())


def read(blob, code, pos):
    if (type(code) is not int or not 0 <= code < N or type(pos) is not int
            or not 0 <= pos < WIDTH or type(blob) is not bytes or len(blob) != SIZE):
        raise ValueError("invalid compact state")
    start, shift = divmod(3*(WIDTH*code+pos), 8)
    a = (int.from_bytes(blob[start:start+2], "little") >> shift) & 7
    if a > 4:
        raise ValueError("reserved action")
    return a


def restore(record):
    blob = b64decode(record["packed"], validate=True)
    if len(blob) != SIZE or sha256(blob).hexdigest() != record["sha256"]:
        raise ValueError("invalid controller digest or size")
    return blob


def deliver(decoder, blob, code, attempt, call=oracle):
    """Only the decoder, bit array, code and observed completion bits are needed."""
    read(blob, code, 0)  # Reject malformed inputs before the decoder indexes a table.
    pos = 0
    events = []

    def decide(x, f):
        action = read(blob, code, pos)
        remaining = CAP-sum(x)-sum(f)
        mask = sum(1 << m for m in MODES if x[m] < 2)
        # An ordinal command for the existing action guard, not a value estimate.
        row = (remaining, 0, 0, mask, 1, 1, 1, 1, *(int(action == k) for k in range(5)))
        if checked(call, row)[1] != action:
            raise ValueError("ineligible compiled decision")
        events.append(action)
        return action-1

    def dispatch(m):
        nonlocal pos
        bit = attempt(m)
        if type(bit) is not bool:
            raise ValueError("expected a boolean completion bit")
        pos = 2*pos+1+int(bit)
        return bit

    return (*decoder.run(code, decide, dispatch), events)


def training_moments(g, code, targets, ids):
    """Charge the original joint loss against actual training targets, by predicted code."""
    seen, first, labels = np.unique(ids, return_index=True, return_inverse=True)
    if len(seen) != 60:
        raise ValueError("training support")
    for t in targets:
        np.testing.assert_array_equal(t[first][labels], t)
    ref = [v[first] for v in targets]
    verified = np.exp(-2*qualities(list(g.decoder.tiers()), ref)[0])
    count = np.zeros((N, len(seen)), np.int64)
    np.add.at(count, (code,labels), 1)
    size = count.sum(1)
    diagonal = g.cost[:,np.arange(N),np.arange(N)]
    empirical = np.einsum("tij,ij->ti", verified, count)/np.maximum(size, 1)[None]
    empirical[:,size == 0] = diagonal[:,size == 0]
    return empirical, size


def check_paths(g, blob, actions):
    """Replay every bit string through live media calls, including padded early exits."""
    tiers = list(g.decoder.tiers())
    checks = invoked = 0
    for k in range(N):
        for bits in product((False, True), repeat=CAP):
            stream = iter(bits)
            out, x, f, events = deliver(g.decoder, blob, k, lambda m:next(stream), g.call)
            node = ROOT_NODE
            expected = []
            for bit in bits:
                a = int(actions[node][k])
                expected.append(a)
                if a == 0:
                    break
                edge = next(e for e in g.graph[node] if e[0]+1 == a)
                node = edge[2 if bit else 3]
                invoked += 1
            assert events == expected and node == (x, f)
            for m in MODES:
                assert np.array_equal(out[m], tiers[m][x[m], k])
            checks += 1
    return dict(paths=checks, attempted=invoked, media_arrays=4*checks)


def enumerate_law(selectors, actual, posterior):
    """Sum the two persistent regimes separately over all 16 possible bit sequences."""
    n = actual.shape[1]
    source = np.arange(n)
    mass = np.zeros(n)
    outcome = np.zeros(n)
    predicted = np.zeros(n)
    debits = np.zeros(n)
    for bits in product((False, True), repeat=CAP):
        node = np.zeros((n, 2, 4), np.int8)
        live = np.ones(n, bool)
        law = np.full((2,n), .5)
        for h, success in enumerate(bits):
            acts = selectors(bits[:h])
            if (acts.shape != (n,) or acts.dtype.kind not in "iu" or
                    np.any((acts < 0) | (acts > 4))):
                raise ValueError("invalid decision vector")
            live &= acts != 0
            ix = source[live]
            m = acts[live].astype(int)-1
            if (node[ix,0,m] >= 2).any():
                raise ValueError("no third refinement")
            node[ix,int(not success),m] += 1
            p = PROB[:,m]
            law[:,ix] *= p if success else 1-p
            # After STOP, every trailing filler bit receives probability 1/2.
            law[:,~live] *= .5
        weight = law.sum(0)
        exit_id = node[:,0,:].astype(int) @ [27, 9, 3, 1]
        mass += weight
        outcome += weight*actual[exit_id,source]
        predicted += weight*posterior[exit_id,source]
        debits += weight*node.sum((1,2))
    assert np.max(abs(mass-1)) < 1.e-12
    return outcome, predicted, debits


def unpack(blob):
    return np.array([[read(blob,k,i) for k in range(N)] for i in range(WIDTH)],np.uint8)


def full_history(graph, actions):
    """Keep one posterior-specific tree per request for evaluation."""
    n = len(actions[ROOT_NODE])
    out = np.zeros((WIDTH,n),np.uint8)

    def fill(node, pos, ix):
        if pos >= WIDTH or not len(ix):
            return
        out[pos,ix] = actions[node][ix]
        for m, _, yes, no in graph[node]:
            chosen = ix[out[pos,ix] == m+1]
            fill(no, 2*pos+1, chosen)
            fill(yes, 2*pos+2, chosen)
    fill(ROOT_NODE, 0, np.arange(n))
    return out


def index(bits):
    i = 0
    for bit in bits:
        i = i*2+1+int(bit)
    return i


def ce(x):
    return float(-.5*np.log(np.mean(x)))


def certify(g, blob):
    """Check the initial common bound once, using just a bit array and the cost model."""
    if not np.isfinite(g.cost).all() or (g.cost < MIN_MOMENT).any() or (g.cost > 1).any():
        raise ValueError("terminal moment outside certified range")
    table = unpack(blob)
    diagonal = g.cost[:, np.arange(N), np.arange(N)]
    _, best = bellman(g.graph, diagonal)
    live, _, _ = enumerate_law(lambda bits:table[index(bits)],diagonal,diagonal)
    gap = float(np.max(live-best))
    if gap > MAX_ONE_HOT_EXCESS:
        raise ValueError("one-hot excess exceeds the common bound")
    return gap


def guarded(g, certified_blob, p):
    """Use the compact one-hot tree only when its posterior regret is bounded."""
    if (p.ndim != 2 or p.shape[1] != N or not np.isfinite(p).all() or
            np.any(p < 0) or np.any(np.abs(p.sum(1)-1) > 1.e-12)):
        raise ValueError("posterior")
    code = p.argmax(1)
    mass = p.max(1)
    bound = .5*np.log1p((mass*MAX_ONE_HOT_EXCESS + (1-mass)*(1-MIN_MOMENT))/MIN_MOMENT)
    cheap = bound <= TOL
    history = unpack(certified_blob)[:,code]
    hard = ~cheap
    if hard.any():
        actions, _ = bellman(g.graph, g.moments(code[hard], p[hard]))
        history[:,hard] = full_history(g.graph,actions)
    return history, cheap, bound


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    g = load(oracle)
    training, targets, ids = train.make("train")
    code = g.network.net(training,g.network.tables).argmax(1).numpy()
    target = [t.double().numpy() for t in targets]
    fitted, counts = training_moments(g,code,target,ids.numpy())
    empirical, opt = bellman(g.graph, fitted)
    base = {node:q.argmax(0) for node,q in g.lookup.items()}
    quote_bytes = sum(v.nbytes for v in g.lookup.values())
    del g.lookup
    for node in empirical:
        empirical[node][counts == 0] = base[node][counts == 0]
    policies = {"one_hot":base,"empirical":empirical}
    replay = evaluate(g.graph, fitted, lambda node:empirical[node])
    np.testing.assert_allclose(replay[counts>0],opt[counts>0],rtol=0,atol=1.e-13)
    out = dict(model=train.checksum(g.network.net.state_dict().values()),
               bundle_sha256=sha256(DEFAULT.read_bytes()).hexdigest(),
               states=len(g.graph), slots=WIDTH, budget=CAP, probabilities=PROB.tolist(),
               training=dict(n=len(ids), correct=int((code==ids.numpy()).sum()), counts=counts.tolist(),
                             fallback_codes=np.flatnonzero(counts==0).tolist(),
                             sha256=train.checksum(training+targets+[ids])),
               quote_bytes=quote_bytes,controllers={}, groups={})
    tables = {}
    for name, policy in policies.items():
        blob, info = compile_tree(g.graph,policy)
        assert restore(info) == blob
        info.update(check_paths(g,blob,policy))
        info["training_ce"] = ce(evaluate(g.graph,fitted,lambda node:policy[node])[code])
        tables[name] = unpack(blob)
        out["controllers"][name] = info
    diff = tables["one_hot"] != tables["empirical"]
    assert not diff[:,counts == 0].any()
    out["changed_slots"] = int(diff.sum())
    out["changed_codes"] = np.flatnonzero(diff.any(0)).tolist()
    certified = restore(out["controllers"]["one_hot"])
    out["guard"] = dict(tolerance=TOL, moment_bound=MAX_ONE_HOT_EXCESS,
                        measured_max_excess=certify(g,certified))
    # The scoring dictionary is first loaded after both controller tables are fixed.
    ref = [z.double().numpy() for z in train.dictionary("cpu")[1]]
    real, _, decoded = qualities(list(g.decoder.tiers()),ref)
    assert (decoded == np.arange(N)).all()
    for group, label in enumerate(("iid", "ood")):
        seed = 47492520+group
        x, y = train.dataset(2048, seed, bool(group), "cpu")
        p = g.network.net(x,g.network.tables).double().softmax(1).numpy()
        code = p.argmax(1)
        moment = g.moments(code,p)
        full, exact = bellman(g.graph,moment)
        decisions = {name:table[:,code] for name,table in tables.items()}
        decisions["posterior"] = full_history(g.graph,full)
        decisions["guarded"],cheap,bound = guarded(g,certified,p)
        truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
        for target, reference in zip(y,ref,strict=True):
            np.testing.assert_array_equal(target.numpy(),reference[truth])
        actual = np.exp(-2*real[:,code,truth])
        report = out["groups"][label] = dict(seed=seed,n=len(p),correct=int((code==truth).sum()),
            fallback_requests=int((counts[code]==0).sum()),sha256=train.checksum(x+y),arms={})
        report["guard"] = dict(reused=int(cheap.sum()), replanned=int((~cheap).sum()),
                               max_reused_bound=float(bound[cheap].max(initial=0.)))
        results = {}
        for name, history in decisions.items():
            value, estimate, debit = enumerate_law(lambda bits:history[index(bits)],actual,moment)
            def select(node):
                if name == "guarded":
                    return np.where(cheap,base[node][code],full[node])
                return full[node] if name == "posterior" else policies[name][node][code]
            compare = evaluate(g.graph,actual,select)
            assert abs(compare-value).max() < 1.e-12
            gap = .5*np.log(estimate/exact)
            assert gap.min()>-1.e-11
            if name == "posterior":
                assert gap.max()<1.e-11
            if name == "guarded":
                assert (gap[cheap]<=bound[cheap]+1.e-11).all()
                assert gap[~cheap].max(initial=0.)<1.e-11
                assert gap.max()<=TOL+1.e-11
            results[name] = value
            report["arms"][name] = dict(ce=ce(value), model_ce=ce(estimate),
                max_model_regret=float(gap.max()), mean_debits=float(debit.mean()),
                max_enumeration_error=float(abs(compare-value).max()),
                different_trees_vs_full=int((history!=decisions["posterior"]).any(0).sum()),
                different_roots_vs_full=int((history[0]!=decisions["posterior"][0]).sum()))
        report["empirical_minus"] = {k:delta(results["empirical"],v,seed+77)
                                     for k,v in results.items() if k!="empirical"}
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=2,allow_nan=False))
