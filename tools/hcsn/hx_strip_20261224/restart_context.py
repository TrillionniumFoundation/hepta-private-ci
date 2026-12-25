import numpy as np

KINDS = ("zshift", "ztshift", "tshift", "lifshift", "gru", "rope")
OFFSETS = (*range(-3, 14), None)
WINDOWS = (64, 256, 1024)


class Rotary(nn.Module):
    def __init__(self):
        super().__init__()
        self.norm = nn.LayerNorm(32)
        self.project = nn.Linear(32, 96)
        self.output = nn.Linear(32, 32)
        self.ff = nn.Sequential(nn.LayerNorm(32), nn.Linear(32, 128), nn.GELU(), nn.Linear(128, 32))
        phase = torch.arange(1024)[:, None] * torch.pow(10000.0, -torch.arange(4) / 4.0)
        self.register_buffer("cos", torch.cos(phase))
        self.register_buffer("sin", torch.sin(phase))

    def rotate(self, x):
        t = x.shape[2]
        a, b = x.chunk(2, -1)
        u, v = self.cos[:t], self.sin[:t]
        return torch.cat([a * u - b * v, a * v + b * u], -1)

    def forward(self, x):
        b, t, h = x.shape
        q, k, v = self.project(self.norm(x)).reshape(b, t, 3, 4, 8).permute(2, 0, 3, 1, 4).unbind(0)
        fused = fn.scaled_dot_product_attention(self.rotate(q), self.rotate(k), v, is_causal=True)
        y = x + self.output(fused.transpose(1, 2).reshape(b, t, h))
        return y + self.ff(y)


class Context(nn.Module):
    def __init__(self, k, engines):
        super().__init__()
        self.word = nn.Embedding(65, 32)
        self.read = nn.Sequential(nn.LayerNorm(32), nn.Linear(32, 65))
        self.kind = k
        if k == "gru":
            self.rnn = nn.GRU(32, 72, batch_first=True)
            self.proj = nn.Linear(72, 32)
        elif k == "rope":
            self.model = nn.Sequential(Rotary(), Rotary())
        else:
            self.model = nn.Sequential(*(PriceBlock(j, k, engines) for j in range(3)))

    def forward(self, x):
        h = self.word(x)
        if self.kind == "gru":
            h = self.proj(self.rnn(h)[0])
        else:
            h = self.model(h)
        return self.read(h)


def local_rows(x):
    v = 65
    b, t = x.shape
    out = np.zeros((8, b * t, v), np.int16)
    for i, row in enumerate(x.cpu().tolist()):
        use = [{} for _ in range(8)]
        for j in range(t):
            for h in range(min(8, j + 1)):
                key = tuple(row[j - h : j + 1])
                obs = use[h].get(key)
                if obs is not None:
                    out[h, i * t + j] = obs
                elif j + 1 < t:
                    use[h][key] = obs = np.zeros(v, np.int16)
                if j + 1 < t:
                    obs[row[j + 1]] += 1
    return torch.from_numpy(out).to(x.device)


def framing(parts, smoke, stream):
    def group(pair, t, rows=None):
        n = rows * 1024 if rows else pair[0].numel() // t * t
        return tuple(a.flatten()[:n].reshape(-1, t).to(stream.device) for a in pair)

    train = group(parts[0], 256, 2 if smoke else None)
    sliced = []
    rows = 2 if smoke else 108
    for width in WINDOWS:
        val = group(parts[1], width, rows)
        test = group(parts[2], width, rows)
        assert torch.equal(val[0][:, 1:], val[1][:, :-1])
        assert torch.equal(test[0][:, 1:], test[1][:, :-1])
        start = sync(stream)
        cv = local_rows(val[0])
        ct = local_rows(test[0])

        def prepare(c, y):
            counts = c.sum(2, dtype=torch.int32)
            truth = c[:, torch.arange(y.numel(), device=y.device), y.flatten()]
            return truth.double(), counts.double()

        a, m = prepare(cv, val[1])
        _, n = prepare(ct, test[1])
        elapsed = sync(stream) - start
        log = dict(
            t=width,
            seconds=elapsed,
            sums=[int(cv.sum()), int(ct.sum())],
            total_bytes=cv.numel() * cv.element_size(),
            digest=[hashlib.sha256(c.cpu().numpy().tobytes()).hexdigest() for c in (cv, ct)],
        )
        sliced.append((val, test, a, m, ct, n, log))
    return train, sliced


@torch.no_grad()
def probabilities(net, x):
    net.eval()
    return (
        torch.cat([net(z) for z in x.split(8192 // x.shape[1])]).flatten(0, 1).double().softmax(1)
    )


def take(p, y):
    return p[torch.arange(y.numel(), device=y.device), y.flatten()]


def observe(p, y):
    score = -take(p, y).log2().view_as(y)
    best = p.argmax(1).view_as(y)
    return dict(
        bits=float(score.mean()),
        right=int((best == y).sum()),
        n=y.numel(),
        first=float(score[:, :64].mean()),
        tail=float(score[:, 64:].mean()) if y.shape[1] > 64 else None,
        pred=hashlib.sha256(best.byte().cpu().numpy().tobytes()).hexdigest(),
        blocks=score.reshape(-1, 1024).mean(1).tolist(),
    )


def edit(q, c, n, d):
    if d is None:
        return q
    for h in range(8):
        lam = 2.0 ** max(-3, d + 2 - h)
        total = n[h] if q.ndim == 1 else n[h, :, None]
        q = (c[h] + lam * q) / (total + lam)
    return q


@torch.no_grad()
def compare(net, stream, sliced):
    val, test, a, m, c, n, meta = sliced
    start = sync(stream)
    prior = take(probabilities(net, val[0]), val[1])
    scores = torch.stack([-edit(prior, a, m, d).log2().mean() for d in OFFSETS])
    offset = OFFSETS[int(scores.argmin())]
    tuning = sync(stream) - start
    x, y = test
    start = sync(stream)
    p = probabilities(net, x)
    query = sync(stream) - start
    start = sync(stream)
    b = edit(p, c, n, offset)
    update = sync(stream) - start
    check = float(abs(b.sum(1) - 1.0).max())
    assert check < 1.0e-11
    return dict(
        t=x.shape[1],
        choice=offset,
        curve=scores.tolist(),
        seconds=[tuning, query, update],
        base=observe(p, y),
        online=observe(b, y),
        normal=check,
    )


def fit(data, engines, k, seed, smoke):
    (x, y), sliced = data
    stream = engines[0]
    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(313 + seed)
    start = sync(stream)
    net = Context(k, engines).to(stream.device)
    count = sum(p.numel() for p in net.parameters())
    assert 29500 <= count <= 29700
    opt = torch.optim.AdamW(net.parameters(), lr=0.003)
    hist = []
    best = math.inf
    vx, vy = sliced[1][0]
    for epoch in range(1 if smoke else 4):
        net.train()
        train = x.new_zeros((), dtype=torch.double)
        for r in torch.randperm(len(x), generator=g).to(x.device).split(32):
            opt.zero_grad(set_to_none=True)
            logits = net(x[r])
            loss = fn.cross_entropy(logits.flatten(0, 1), y[r].flatten())
            loss.backward()
            norm = nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            train.add_(loss.detach() * len(r))
        p = probabilities(net, vx)
        bits = float(-take(p, vy).log2().mean())
        if bits < best:
            best = bits
            pick = epoch
            state = {a: b.detach().clone() for a, b in net.state_dict().items()}
        hist.append(
            dict(
                grad=float(norm),
                train=float(train) / (len(x) * math.log(2)),
                valid=bits,
                time=sync(stream) - start,
            )
        )
    secs = sync(stream) - start
    net.load_state_dict(state)
    net.eval()
    checks = []
    with torch.no_grad():
        u = sliced[-1][0][0][:2]
        ref = net(u)
        for limit in (1, 63, 255, 513, 1023):
            v = u.clone()
            v[:, limit:] = (v[:, limit:] + 1) % 65
            checks.append(float((net(v)[:, :limit] - ref[:, :limit]).abs().max()))
    assert max(checks) < 1.0e-4
    scores = [compare(net, stream, b) for b in sliced]
    assert abs(scores[1]["curve"][-1] - best) < 1.0e-7
    return dict(
        kind=k,
        seed=seed,
        parameters=count,
        seconds=secs,
        history=hist,
        pick=pick,
        checks=checks,
        scores=scores,
    )


def run_context(local=None):
    torch.set_num_threads(1)
    smoke = local is not None
    place = torch.device("cpu" if smoke else "cuda:0")
    parts = corpus(local)
    torch.zeros(1, device=place)
    start = clock()
    stream = Stream(place)
    engines = units(stream)
    duration = sync(stream) - start
    checks = check(stream)
    lif = check_lif(engines[-1])
    warm = framing(parts, True, stream)
    for k in KINDS:
        fit(warm, engines, k, 131, True)
    spent = sync(stream) - start - duration
    data = warm if smoke else framing(parts, False, stream)
    records = []
    for seed in ([409] if smoke else [409, 557, 683]):
        order = list(KINDS)
        random.Random(seed + 7933).shuffle(order)
        for k in order:
            result = fit(data, engines, k, seed, smoke)
            print(
                seed,
                k,
                result["seconds"],
                [
                    (r["t"], r["choice"], r["base"]["bits"], r["online"]["bits"])
                    for r in result["scores"]
                ],
                flush=True,
            )
            records.append(result)
    return dict(
        source=CHAR_SHA,
        device="cpu" if smoke else torch.cuda.get_device_name(),
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        compile=duration,
        warm=spent,
        lengths=[len(data[0][0]), len(data[1][1][0][0]), len(data[1][1][1][0])],
        check=checks,
        lif=lif,
        counts=[r[-1] for r in data[1]],
        results=records,
    )


if __name__ == "__main__":
    with open("context_device.json", "w") as f:
        json.dump(run_context(), f, allow_nan=False, separators=(",", ":"))
