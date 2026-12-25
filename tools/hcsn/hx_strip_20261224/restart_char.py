import copy
import hashlib
import math
import urllib.request
from torch import nn
from torch.nn import functional as fn

CHARMS = ("z", "q", "zt", "point", "tanh", "lif", "skip", "zshift", "tshift", "gru", "attn")
CHAR_SHA = "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"


def corpus(file=None):
    if file is None:
        url = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
        with urllib.request.urlopen(url, timeout=45) as f:
            raw = f.read(1115395)
    else:
        raw = Path(file).read_bytes()
    assert len(raw) == 1115394 and hashlib.sha256(raw).hexdigest() == CHAR_SHA
    m, n = len(raw) * 8 // 10, len(raw) * 9 // 10
    vocab = sorted(set(raw[:m]))
    assert len(vocab) == 65 and sorted(set(raw)) == vocab
    table = {a: i for i, a in enumerate(vocab)}

    def chunk(b):
        count = (len(b) - 1) // 64
        r = torch.tensor([table[c] for c in b], dtype=torch.long)
        return r[: count * 64].view(-1, 64), r[1 : count * 64 + 1].view(-1, 64)

    return [chunk(b) for b in (raw[:m], raw[m:n], raw[n:])]


def units(stream):
    lin = copy.copy(stream)
    lin.coeff = stream.coeff.clone()
    a = lin.coeff[7:].reshape(97, 4)
    g = a[32, 2:].clone()
    a[:, :2] = ((torch.arange(97, device=a.device)[:, None] - 32) / 64.0) * g
    a[:, 2:] = g
    lif = copy.copy(stream)
    lif.coeff = stream.coeff.clone()
    lif.coeff[0] = -1.0
    return (stream, lin, lif)


def physical(q):
    # Select the branch before exponentiation, including at exactly zero.
    a = torch.where(q >= 0, 1.0, -CONTRACT[5])
    return -a * torch.expm1(-q / a)


def check_lif(lif):
    x = torch.randn(13, 32, 11, generator=torch.Generator().manual_seed(131), dtype=torch.float).to(
        lif.device
    )
    cot = torch.cos(x)
    h = x.detach().requires_grad_()
    actual = lif(h)
    grad = torch.autograd.grad(actual, h, cot)[0]
    b = 0.0
    v = []
    for d in x.unbind(1):
        a = 0.7 * b + d
        s = (a >= 0.5).float()
        v.append((s, 1 / (1 + 2 * (a - 0.5).abs()).square()))
        b = a - 0.5 * s
    ref = torch.stack([s for s, q in v], 1)
    history = []
    u = 0.0
    for (_, q), r in zip(v[::-1], cot.flip(1).unbind(1)):
        p = u + q * (r - 0.5 * u)
        u = 0.7 * p
        history.append(p)
    err = float((grad - torch.stack(history[::-1], 1)).abs().max())
    assert torch.equal(ref, actual) and err < 1e-4
    return err


class PriceBlock(nn.Module):
    def __init__(self, j, kind, engines):
        super().__init__()
        self.norm = nn.LayerNorm(32)
        self.up = nn.Linear(32, 128)
        self.down = nn.Linear(128, 32)
        self.engine = engines[2 if kind == "lif" else 1 if kind == "zt" else 0]
        self.kind = kind
        self.shift = 1 << j

    def forward(self, x):
        k = self.kind
        h = self.norm(x)
        if k in ("zshift", "tshift"):
            # Half of the channels read their own past 1, 2 or 4 frames back.
            h = torch.cat(
                [h[:, :, :16], fn.pad(h[:, : -self.shift, 16:], (0, 0, self.shift, 0))], -1
            )
        d = self.up(h)
        if k in ("tanh", "tshift"):
            v = d.tanh()
        elif k == "lif":
            v = self.engine(d)
        else:
            q = self.engine(d.reshape(-1, 1, 128)).view_as(d) if k == "point" else self.engine(d)
            v = q if k == "q" else physical(q)
        r = self.down(v)
        return x + r if k == "skip" else r


class LM(nn.Module):
    def __init__(self, kind, engines):
        super().__init__()
        self.kind = kind
        self.word = nn.Embedding(65, 32)
        self.position = nn.Parameter(torch.randn(1, 64, 32) * 0.02)
        self.output = nn.Sequential(nn.LayerNorm(32), nn.Linear(32, 65))
        if kind == "attn":
            self.blocks = nn.ModuleList(
                [
                    nn.TransformerEncoderLayer(
                        32,
                        4,
                        128,
                        dropout=0.0,
                        activation="gelu",
                        norm_first=True,
                        batch_first=True,
                    )
                    for _ in range(2)
                ]
            )
            self.register_buffer("mask", torch.ones(64, 64, dtype=torch.bool).triu(1))
        elif kind == "gru":
            self.recurrent = nn.GRU(32, 72, batch_first=True)
            self.project = nn.Linear(72, 32)
        else:
            self.blocks = nn.ModuleList([PriceBlock(j, kind, engines) for j in range(3)])

    def forward(self, idx):
        h = self.word(idx) + self.position[:, : idx.shape[1]]
        if self.kind == "gru":
            h = self.project(self.recurrent(h)[0])
        elif self.kind == "attn":
            mask = self.mask[: idx.shape[1], : idx.shape[1]]
            for block in self.blocks:
                h = block(h, src_mask=mask, is_causal=True)
        else:
            for block in self.blocks:
                h = block(h)
        return self.output(h)


def eval_text(net, pair):
    net.eval()
    x, y = pair
    with torch.no_grad():
        out = torch.cat([net(b) for b in x.split(128)])
        ll = fn.cross_entropy(out.flatten(0, 1), y.flatten(), reduction="none").view_as(y).double()
        guess = out.argmax(-1)
        return dict(
            bpc=float(ll.mean() / math.log(2)),
            right=int((guess == y).sum()),
            n=y.numel(),
            positions=(ll.mean(0) / math.log(2)).tolist(),
            pred=hashlib.sha256(guess.byte().cpu().numpy().tobytes()).hexdigest(),
        )


def assess(engines, data, seed, kind, warm=False):
    stream = engines[0]
    start = sync(stream)
    torch.manual_seed(seed)
    net = LM(kind, engines).to(stream.device)
    params = sum(v.numel() for v in net.parameters())
    assert 31000 < params < 33000, params
    opt = torch.optim.AdamW(net.parameters(), lr=0.003)
    g = torch.Generator().manual_seed(seed + 313)
    x, y = data[0]
    hist = []
    best = None
    checks = []
    for epoch in range(1 if warm else 4):
        net.train()
        total = x.new_zeros((), dtype=torch.float64)
        for j in torch.randperm(len(y), generator=g).to(x.device).split(128):
            opt.zero_grad(set_to_none=True)
            logits = net(x[j])
            err = fn.cross_entropy(logits.flatten(0, 1), y[j].flatten())
            err.backward()
            norm = nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            total.add_(err.detach() * len(j))
        loss = float(total / (len(x) * math.log(2)))
        valid = eval_text(net, data[1])
        if best is None or valid["bpc"] < best:
            best = valid["bpc"]
            state = {k: v.detach().clone() for k, v in net.state_dict().items()}
            pick = epoch
        hist.append(
            dict(
                loss=loss,
                valid=valid["bpc"],
                correct=valid["right"],
                last_grad=float(norm),
                time=sync(stream) - start,
            )
        )
    elapsed = sync(stream) - start
    net.load_state_dict(state)
    net.eval()
    with torch.no_grad():
        a = x[:16]
        out = net(a)
        for cut in (1, 9, 32, 63):
            b = a.clone()
            b[:, cut:] = (b[:, cut:] + 1) % 65
            checks.append(float((net(b)[:, :cut] - out[:, :cut]).abs().max()))
    assert max(checks) < 0.0001
    start = sync(stream)
    test = eval_text(net, data[2])
    query = sync(stream) - start
    return dict(
        kind=kind,
        seed=seed,
        device=next(net.parameters()).device.type,
        parameters=params,
        history=hist,
        epoch=pick,
        seconds=elapsed,
        test=test,
        checks=checks,
        query=query,
    )


def run_char(local=None):
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)
    smoke = local is not None
    device = torch.device("cpu" if smoke else "cuda:0")
    data = corpus(local)
    data = [tuple((z[:128] if smoke else z).to(device) for z in group) for group in data]
    start = clock()
    stream = Stream(device)
    engines = units(stream)
    duration = sync(stream) - start
    tests = check(stream)
    lif_check = check_lif(engines[-1])
    smaller = [tuple(x[:32] for x in group) for group in data]
    for arm in CHARMS:
        assess(engines, smaller, 111, arm, True)
    warm = sync(stream) - start - duration
    print(tests, lif_check, duration, warm, flush=True)
    records = []
    for seed in ([11] if smoke else [11, 37, 83]):
        order = list(CHARMS)
        random.Random(78231 + seed).shuffle(order)
        for k in order:
            row = assess(engines, data, seed, k)
            print(
                seed,
                k,
                row["parameters"],
                row["epoch"],
                row["seconds"],
                row["test"]["bpc"],
                flush=True,
            )
            records.append(row)
    return dict(
        device="cpu" if smoke else torch.cuda.get_device_name(),
        torch=str(torch.__version__),
        cuda=torch.version.cuda,
        start=duration,
        warmup=warm,
        check=tests,
        lif=lif_check,
        source=CHAR_SHA,
        lengths=[len(x) for x, y in data],
        results=records,
    )


if __name__ == "__main__":
    result = run_char()
    with open("char_device.json", "w") as f:
        json.dump(result, f, allow_nan=False, separators=(",", ":"))
