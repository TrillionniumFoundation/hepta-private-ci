"""Compare the frozen critic's own tree to its best nominal committed schedule."""
if "instance" not in globals():
    from distill import (DEPTH, FEE, GAMMA, FLAG, BITS, M, committed, emit_table, instance,
                         itertools, json, np, Path, predict, solve, train)

RADII = (0., .01, .03, .05, .10, .20, .35, .50, 1.)
TOL = 1.e-11


def require(condition, message):
    if not condition:
        raise ArithmeticError(message)


def baseline(inp, loss):
    """Compute the best open-loop multiset, fixing its order before any observation."""
    pp, _, _ = inp
    n = len(pp)
    best = np.full(n, np.inf)
    schedule = np.full((n, DEPTH), -1, dtype=int)
    for k in range(DEPTH+1):
        for seq in itertools.combinations_with_replacement(range(4), k):
            hit = 1-(1-pp/100)**np.bincount(seq, minlength=4)
            mass = np.prod(np.where(FLAG, hit[:, None, :], 1-hit[:, None, :]), axis=-1)
            v = (mass*loss[k]).sum(axis=1)
            win = v < best
            best[win] = v[win]
            schedule[win] = list(seq) + [-1]*(DEPTH-k)
    return best, schedule


def rollout(inp, loss, policy, fixed=False):
    """One chosen action per history. Padded descendants below STOP are ignored."""
    pp, w, need = inp
    p = pp/100
    n = len(p)
    common = np.concatenate([p, w*3, FLAG[need]], axis=-1)[:, None, :]
    idx = np.arange(n)[:, None]
    mask = np.zeros((n, 1), dtype=int)
    live = np.ones_like(mask, dtype=bool)
    count = np.zeros(n, dtype=int)
    layers = []
    for depth in range(DEPTH + 1):
        count += live.sum(1)
        emit = loss[depth][idx, mask]
        if depth == DEPTH:
            layers.append((None, None, emit))
            break
        if fixed:
            a = np.broadcast_to(policy[:, depth:depth+1], mask.shape)
        else:
            z = FLAG[mask]
            x = np.concatenate([np.broadcast_to(common, mask.shape+(12,)), z,
                                w[:, None, :]*p[:, None, :]*(1-z)*4,
                                np.full(mask.shape + (1,), (DEPTH-depth)/DEPTH)], axis=-1)
            val = predict(x, policy)
            a = np.concatenate([np.zeros_like(val[..., :1]), val], axis=-1).argmax(-1)-1
        a = np.where(live, a, -1)
        m = np.maximum(a, 0)
        layers.append((a, p[idx, m], emit))
        mask = np.stack((mask, mask | BITS[m]), axis=-1).reshape(n, -1)
        live = np.repeat(a >= 0, 2, axis=1)
    return layers, count


def mix(v, p, radius=0., direction=None):
    low, high = v[:, ::2], v[:, 1::2]
    # For a fixed pair of child costs the extremum occurs at a probability endpoint.
    sign = np.sign(high - low) if direction is None else direction
    return low + (high-low)*np.clip(p + radius*sign, 0., 1.)


def worst(proposed, fixed, radius, signs=None):
    """Maximize paired loss with one common probability before the policies diverge."""
    uc, lf = proposed[-1][2], fixed[-1][2]
    delta = uc-lf
    for (a, p, c), (b, q, f) in zip(proposed[-2::-1], fixed[-2::-1]):
        sc = None if signs is None else signs[a]
        sf = None if signs is None else signs[b]
        uc = np.where(a < 0, c, mix(uc, p, radius, sc))
        lf = np.where(b < 0, f, mix(lf, q, -radius if signs is None else radius, sf))
        delta = np.where((a == b) & (a >= 0), mix(delta, p, radius, sc), uc-lf)
    return uc[:, 0], lf[:, 0], delta[:, 0]


def panel(net, seed, shift):
    inp = instance(1024, seed+2+shift, shift)
    _, w, need = inp
    loss = [np.exp(-GAMMA*(emit_table(w, need, DEPTH-d).max(-1)-d*FEE)) for d in range(DEPTH+1)]
    best, schedule = baseline(inp, loss)
    prop, count = rollout(inp, loss, net)
    fixed, _ = rollout(inp, loss, schedule, fixed=True)
    pc, fc, delta = worst(prop, fixed, 0.)
    require(np.max(abs(fc-best)) < TOL and np.max(abs(pc-fc-delta)) < TOL, "nominal loss")
    actor_value, fixed_value = -np.log(pc)/GAMMA, -np.log(fc)/GAMMA
    # Full Bellman enumeration below audits the selected policies only.
    require(np.max(abs(actor_value-solve(inp, net)[0])) < TOL, "actor mismatch")
    require(np.max(abs(fixed_value-committed(inp))) < TOL, "commitment mismatch")
    gains = actor_value-fixed_value
    bounds = [worst(prop, fixed, r) for r in RADII]
    d = np.stack([b[2] for b in bounds])
    separate = np.stack([b[0]-b[1] for b in bounds])
    require(np.all(d <= separate + TOL) and np.min(np.diff(d, axis=0)) >= -TOL, "uncertainty order")
    # A stricter check under 16 shared, modality-specific constant perturbations.
    corners = []
    for radius in (.05, .10):
        observed = []
        for sign in itertools.product([-1, 1], repeat=4):
            x, y, z = worst(prop, fixed, radius, np.asarray(sign))
            require(np.all(z <= d[RADII.index(radius)] + TOL), "corner exceeds rectangular optimum")
            require(np.max(abs(x-y-z)) < TOL, "coupled perturbation mismatch")
            observed.append(np.log(y/x)/GAMMA)
        corners.append(np.min(observed, axis=0))
    return gains, d, separate, count, np.stack(corners)


def summarize(data):
    gains, d, separate, count, corners = [np.concatenate(v, axis=-1) for v in zip(*data)]
    use = d < -TOL
    safe = use[RADII.index(.05)]
    def avg(x):
        return round(float(np.mean(x)), 9)
    def number(mask):
        return int(np.count_nonzero(mask))
    rows = []
    for i, r in enumerate(RADII):
        failure = d[i] > TOL
        rows.append([r, number(use[i]), number(separate[i] < -TOL), avg(gains*use[i]),
                     number(use[0] & failure), number(safe & failure)])
    corner_rows = []
    for r, g in zip((.05, .10), corners):
        corner_rows.append([r, number(use[0] & (g < -TOL)), number(safe & (g < -TOL)),
                            round(float(np.min(g*safe)), 9), avg(g*safe)])
    require(corner_rows[0][2] == 0, "unexpected protected loss")
    return dict(n=len(gains), unguarded_gain=avg(gains), unguarded_losses=number(gains < -TOL),
                live_nodes_mean=avg(count), live_nodes_max=int(max(count)), profile=rows, corners=corner_rows)


def run_study():
    results = {"iid": [], "wider": []}
    for seed in (81231, 91321, 147131):
        actor = train(solve(instance(768, seed))[1], seed+1)
        for name, shift in [("iid", False), ("wider", True)]:
            results[name].append(panel(actor, seed, shift))
    return dict(profile_fields=["radius", "paired_switches", "separate_switches", "nominal_gain",
                                "possible_losses_gate0", "possible_losses_gate05"],
                corner_fields=["radius", "losses_gate0", "losses_gate05", "min_gain_gate05", "avg_min_gain_gate05"],
                panels={k: summarize(v) for k, v in results.items()})


if __name__ == "__main__":
    result = run_study()
    Path("result.json").write_text(json.dumps(result, separators=(",", ":"), allow_nan=False))
    print(result)
