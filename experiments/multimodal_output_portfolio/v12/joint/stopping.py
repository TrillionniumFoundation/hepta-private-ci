"""Append this file to train.py using the recipe in bundle.py."""
SPLITS.update(confirm=(4096, 14073131, False), confirm_ood=(4096, 14073132, True))
LEVELS = (.5, .75, .90, .95, .98, .99, .995, .999)
FEE = .005 / 2048
DENSE = 16*12 + 2*(1+4+1+1+1)*12**2 + 12*4
SIZES = (32, 32, 36, 108)


def score_columns(x, table):
    d = match(x, table)
    best = d.topk(2, largest=False, sorted=True).values
    features = torch.stack([x.abs().sum(1).gt(0).float(), best[:, 0].sqrt(),
                            best[:, 1].sqrt(), x.square().mean(-1).sqrt()], 1)
    ll = -(.5*x.shape[1])*torch.log(d+.002)
    return torch.cat([features, ll-ll.max(1, keepdim=True).values], 1)


def default_cache(tables, n):
    # The trained network sees the nearest and second-nearest template
    # distance to zero on absent channels. These constants need no raw data.
    cache = torch.zeros(n, 4, 68)
    for m,z in enumerate(tables):
        cache[:, m, 1:3] = (z.square().sum(1)/z.shape[1]).topk(2, largest=False).values.sqrt()
    return cache


def decide(net, cache, fixed):
    features = cache[:, :, :4].flatten(1)
    e = cache[:, :, 4:]
    if fixed:
        return e.sum(1)
    h = net.embed(features).tanh()
    zero = torch.zeros_like(h)
    h, state = net.core(h, (h, zero, zero, zero))
    h, _ = net.core(h, state)
    return ((.1+1.8*net.scale(h).sigmoid())[:, :, None]*e).sum(1)


@torch.no_grad()
def simulate(net, xs, order, level, fixed):
    """Price evidence only on active, present channels. Missingness is initially known."""
    tables = net.heads()
    n = len(xs[0])
    cache = default_cache(tables, n)
    live = torch.ones(n, dtype=torch.bool)
    paid = torch.zeros(n, dtype=torch.long)
    cs = torch.zeros(n, dtype=torch.long)
    ids = torch.zeros(n, dtype=torch.long)
    # Inputs are materialized by the synthetic environment. The controller may use
    # the four availability bits before making any purchase.
    present = [x.any(1) for x in xs]
    for pos, m in enumerate(order):
        idx = torch.where(live & present[m])[0]
        cache[idx, m] = score_columns(xs[m][idx], tables[m])
        paid[idx] += 64*SIZES[m]
        if level is None and pos < len(order)-1:
            continue
        q = torch.where(live)[0] if pos == len(order)-1 else idx
        if len(q) == 0:
            continue
        posterior = decide(net, cache[q], fixed).softmax(-1)
        confidence, code = posterior.max(1)
        cs[q] += 1
        ids[q] = code
        if level is not None:
            live[q[confidence >= level]] = False
    return ids, paid, cs


@torch.no_grad()
def nested(net, xs, fixed):
    # Selection only. Counterfactual prices include a score at each paid observation
    # and one score at the final visit, even if the last modality is absent.
    n = len(xs[0])
    tables = net.heads()
    present = torch.stack([x.any(1) for x in xs], 1)
    bank = torch.stack([score_columns(x, z) for x, z in zip(xs, tables)], 1)
    prior = default_cache(tables, n)
    present_bank = torch.where(present[:, :, None], bank, prior)
    rows = {}
    for k in range(1, 5):
        for subset in itertools.combinations(range(4), k):
            cache = prior.clone()
            cache[:, subset] = present_bank[:, subset]
            confidence, code = decide(net, cache, fixed).softmax(-1).max(1)
            cost = (present[:, subset]*torch.tensor(SIZES)[list(subset)]).sum(1)*64
            rows[subset] = code.numpy(), confidence.numpy(), cost.numpy()
    return rows, present.numpy()


def net_score(code, paid, calls, fixed, quality):
    mac = paid + (0 if fixed else DENSE)*calls
    obj = quality[np.arange(len(code)), code]-FEE*mac
    return -float(np.log(np.exp(-ETA*obj).mean())/ETA)


@torch.no_grad()
def select_rule(net, ds, fixed):
    xs, ys, _ = ds
    rows, present = nested(net, xs, fixed)
    quality = payoff(ys, net.heads()).numpy().astype(float)
    scored = []
    for subset, (code, _, cost) in rows.items():
        scored.append((net_score(code, cost, 1, fixed, quality), subset, None))
    fixed_rule = max(scored, key=lambda x:x[0])
    adaptive = []
    for order in itertools.permutations(range(4)):
        for level in LEVELS:
            code, _, cost = rows[tuple(range(4))]
            calls = present[:, order[:-1]].sum(1)+1
            for k in range(3, 0, -1):
                sub = tuple(sorted(order[:k]))
                c, conf, p = rows[sub]
                stop = (conf >= level) & present[:, order[k-1]]
                code = np.where(stop, c, code)
                cost = np.where(stop, p, cost)
                calls = np.where(stop, present[:, sub].sum(1), calls)
            adaptive.append((net_score(code, cost, calls, fixed, quality), order, level))
    chosen = {"fixed": fixed_rule, "dynamic": max(adaptive, key=lambda x:x[0]),
              "full": next(row for row in scored if len(row[1]) == 4)}
    for tag, (score, order, level) in chosen.items():
        code, cost, calls = simulate(net, xs, order, level, fixed)
        actual = net_score(code.numpy(), cost.numpy(), calls.numpy(), fixed, quality)
        assert abs(actual-score) < 1.e-6, (tag, score, actual)
    return chosen


@torch.no_grad()
def tally(net, data, rules, fixed):
    xs, ys, labels = data
    tables = net.heads()
    result = {}
    tokens, templates, _ = dictionary("cpu")
    z = tables[0].reshape(64, 4, 8).clamp_min(0)+1e-6
    rendered = [z.log().flatten(1)] + [t.clamp(-1 if m == 1 else 0, 1)
                                      for m,t in enumerate(tables[1:], 1)]
    ids = semantic_scores(rendered, tokens, templates).argmin(-1)
    for tag, (_, order, threshold) in rules.items():
        code, cost, calls = simulate(net, xs, order, threshold, fixed)
        if tag == "full":
            assert torch.equal(net(xs, tables, fixed).argmax(-1), code)
        correct = (ids[code] == labels[:, None]).all(1)
        q = payoff(ys, tables).gather(1, code[:, None]).ravel().double()
        macs = cost + (0 if fixed else DENSE)*calls
        moment = torch.exp(-ETA*(q-FEE*macs.double()))
        result[tag] = dict(joint=int(correct.sum()), mean_mac=float(macs.double().mean()),
                           utility=float(q.mean()), ce=-float(moment.mean().log())/ETA,
                           calls=float(calls.double().mean()))
    return result


def experiment():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data = {k: make(k) for k in ("train", "select", "confirm", "confirm_ood")}
    result = dict(torch=torch.__version__, numpy=np.__version__, price=FEE, extra_dense=DENSE,
                  inputs={k: checksum(v[0]+v[1]+[v[2]]) for k,v in data.items()}, runs=[])
    for seed in (11, 23, 37):
        for mode in ("ordinary", "hepta"):
            for active_risk in (True, False):
                net, state, warm, _, _ = fit(seed, mode, data["train"], active_risk)
                for baseline in (False, True):
                    if baseline and (mode != "ordinary" or not active_risk):
                        continue
                    net.load_state_dict(warm if baseline else state)
                    policy = select_rule(net, data["select"], baseline)
                    row = dict(seed=seed, mode="static" if baseline else mode,
                               risk=active_risk and not baseline,
                               sha256=checksum(net.state_dict().values()), selected=policy)
                    for split in ("confirm", "confirm_ood"):
                        row[split] = tally(net, data[split], policy, baseline)
                    result["runs"].append(row)
    return result


if __name__ == "__main__":
    Path("result.json").write_text(json.dumps(experiment(), separators=(",", ":"), allow_nan=False))
