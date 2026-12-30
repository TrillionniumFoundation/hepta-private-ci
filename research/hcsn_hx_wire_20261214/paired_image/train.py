"""Controlled small-scale Flickr8k image/text retrieval. Run via pack.py."""
from pathlib import Path
from time import perf_counter
import json
import traceback

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import cuda_hx
import cuda_tangent
import flow
import corpus
import metrics


SEEDS = (13, 41, 97)
KINDS = ("hx", "linear", "leak", "no_call", "no_panic", "attention")
DIRECT = ("hx", "linear", "leak", "attention")
BATCH, EPOCHS, H, DIM = 192, 20, 128, 64


def coefficients():
    full = torch.tensor(np.stack([flow._CALL.c.T, flow._PANIC.c.T], axis=2),
                        device="cuda", dtype=torch.float32)
    tables = {"hx": full, "attention": None}
    for mode in ("leak", "no_call", "no_panic", "linear"):
        c = full.clone()
        if mode in ("leak", "no_call", "linear"):
            c[:, :, 0] = 0.
            c[:, 3, 0] = flow.C0
        if mode in ("leak", "no_panic", "linear"):
            c[:, :, 1] = 0.
            c[:, 3, 1] = flow.P0
        if mode == "linear":
            c[:, 2, 0], c[:, 2, 1] = flow.DC0, flow.DP0
        tables[mode] = c
    return tables


def check_tangent(table):
    """Verify the generated forward and BP against the signed affine recurrence."""
    rng = np.random.default_rng(281)
    p = flow.init("linear", 3, 16, 4, rng)
    x = rng.normal(size=(7, 16, 3))
    x[:, :6] += 7
    dy = rng.normal(size=(len(x), 4))
    logits, _, grads, stats = flow.run("linear", p, x, dy)
    if stats["low"] >= 0:
        raise ValueError("affine probe did not cross contact")
    device = table.device
    params = cuda_hx.tensor_map(p, device, torch.float64)
    exact_table = table.double().clone()
    exact_table[:, 2, 0], exact_table[:, 2, 1] = flow.DC0, flow.DP0
    got = cuda_tangent.fused(params, torch.tensor(x, device=device), exact_table)
    got.backward(torch.tensor(dy, device=device))
    err = max([np.max(np.abs(logits - got.detach().cpu().numpy()))] +
              [np.max(np.abs(grads[k] - v.grad.cpu().numpy())) for k, v in params.items()])
    if not np.isfinite(err) or err > 1e-8:
        raise ValueError("tangent mismatch")
    return float(err)


class ThinAttention(nn.Module):
    """128^2 trainable weights, including both projections and the FFN."""

    def __init__(self):
        super().__init__()
        self.qkv = nn.Linear(H, 3 * H // 8, bias=False)
        self.proj = nn.Linear(H // 8, H, bias=False)
        self.ff = nn.Sequential(nn.Linear(H, H // 4, bias=False), nn.GELU(),
                                nn.Linear(H // 4, H, bias=False))

    def forward(self, x, valid):
        q, k, v = self.qkv(x).unsqueeze(1).chunk(3, -1)
        mask = valid[:, None, None, :] if valid is not None else None
        y = x + self.proj(F.scaled_dot_product_attention(q, k, v, attn_mask=mask).squeeze(1))
        return y + self.ff(F.layer_norm(y, (H,)))


class Towers(nn.Module):
    def __init__(self, mode, table, seed):
        super().__init__()
        self.mode = mode
        self.table = table
        self.kernel = cuda_tangent.Boundary if mode == "linear" else cuda_hx.Boundary
        # Complete all common weight initialization before sampling any mixer.
        torch.manual_seed(seed)
        cnn = []
        for cin, cout in [(3, 16), (16, 32), (32, 64)]:
            cnn.extend([nn.Conv2d(cin, cout, 3, stride=2, padding=1, bias=False),
                        nn.GroupNorm(4, cout), nn.GELU()])
        self.image = nn.Sequential(*cnn)
        self.word = nn.Embedding(VOCAB, DIM, padding_idx=0)
        self.pre = nn.ModuleList(nn.Linear(DIM, H) for _ in range(2))
        self.out = nn.ModuleList(nn.Linear(H, DIM, bias=False) for _ in range(2))
        arg = torch.arange(64)[:, None] * 10000. ** (-torch.arange(0, H, 2) / H)
        self.register_buffer("position", .15 * torch.stack([arg.sin(), arg.cos()], -1).reshape(64, H))
        if mode == "attention":
            self.mix = nn.ModuleList(ThinAttention() for _ in range(2))
        else:
            self.rec = nn.ParameterList(nn.Parameter(nn.init.orthogonal_(torch.empty(H, H), gain=.5))
                                        for _ in range(2))

    def encode(self, side, inputs, reverse=False, diagnostics=False):
        if side == 0:
            tokens = self.image(inputs).flatten(2).transpose(1, 2)
            valid = None
            if reverse:
                tokens = tokens.flip(1)
        else:
            valid = inputs != 0
            if reverse:
                loc = torch.arange(inputs.size(1), device=inputs.device)
                rev = valid.sum(1, keepdim=True) - 1 - loc
                inputs = torch.where(valid, inputs.gather(1, rev.clamp_min(0)), inputs)
            tokens = self.word(inputs)
        x = F.layer_norm(self.pre[side](tokens), (H,)) + self.position[:tokens.size(1)]
        if self.mode == "attention":
            wire = self.mix[side](x, valid)
        else:
            wire = self.kernel.apply(x, self.rec[side], self.table)
        if valid is None:
            pooled = wire.mean(1)
        else:
            pooled = (wire * valid.unsqueeze(-1)).sum(1) / valid.sum(1, keepdim=True)
        z = F.layer_norm(pooled, (H,))
        if not diagnostics:
            return z
        # Use only valid cells, and include the initial margin in the downcrossing test.
        down = None
        if self.mode != "attention":
            margin = .32 + (wire - .35 * F.pad(wire[:, :-1], (0, 0, 1, 0))) / 2.6
            falls = (margin <= 0) & (F.pad(margin[:, :-1], (0, 0, 1, 0), value=.32) > 0)
            if valid is not None:
                falls = falls & valid.unsqueeze(-1)
            down = falls.sum()
        return z, down

    def project(self, side, features):
        return F.normalize(self.out[side](features), dim=1)


def schedule(seed, n):
    """Images reshuffled every epoch, each caption used once per five epochs."""
    rng = np.random.default_rng(seed + 10000)
    schedule = []
    for epoch in range(EPOCHS):
        if epoch % 5 == 0:
            choice = rng.random((n, 5)).argsort(1)
        order = rng.permutation(n)
        rows = np.stack([order, choice[order, epoch % 5]])
        schedule.append(torch.as_tensor(rows, device="cuda"))
    return schedule


def step(net, optimizer, images, texts, ix):
    idx, caption_id = ix
    v = net.project(0, net.encode(0, images[idx]))
    w = net.project(1, net.encode(1, texts[idx, caption_id]))
    score = v @ w.T / .07
    targets = torch.arange(len(idx), device="cuda")
    loss = .5 * (F.cross_entropy(score, targets) + F.cross_entropy(score.T, targets))
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(net.parameters(), 1.)
    optimizer.step()
    return loss.detach()


@torch.no_grad()
def encode_all(net, side, data, reverse=False, diagnostics=False):
    rows, counts = [], []
    for batch in data.split(256):
        result = net.encode(side, batch, reverse, diagnostics)
        if diagnostics:
            result, count = result
            if count is not None:
                counts.append(count)
        rows.append(result)
    denom = len(data) * 64 if side == 0 else (data != 0).sum()
    return torch.cat(rows), round(float(sum(counts) / (denom * H)), 8) if counts else None


def score(a, b):
    return metrics.by_image((a @ b.T).cpu().numpy())


def recall(matrix):
    return np.round(matrix.mean(0) * 100, 5).tolist()


def train(mode, table, images, texts, seed, batches, warm=False):
    n = batches[0].size(1)
    timer = cuda_hx.begin()
    net = Towers(mode, table, seed).cuda()
    optimizer = torch.optim.AdamW(net.parameters(), lr=.002, weight_decay=.01)
    for epoch, order in enumerate(batches):
        optimizer.param_groups[0]["lr"] = .002 * (.55 + .45 * np.cos(np.pi * epoch / EPOCHS))
        total = torch.zeros((), device="cuda")
        for ix in order.split(BATCH, 1):
            loss = step(net, optimizer, images, texts, ix)
            total += loss * ix.shape[1]
            if warm:
                if not torch.isfinite(loss) or not all(p.grad is not None and torch.isfinite(p.grad).all()
                                                       for p in net.parameters()):
                    raise ValueError("incomplete or nonfinite gradients")
                return
    stats = cuda_hx.finish(*timer)
    params = sum(p.numel() for p in net.parameters())
    with torch.no_grad():
        net.eval()
        gallery = (images[n:], texts[n:].reshape(-1, corpus.LENGTH))
        features, down = zip(*(encode_all(net, side, item, diagnostics=True)
                               for side, item in enumerate(gallery)))
        a, b = [net.project(side, z) for side, z in enumerate(features)]
        result = score(a, b)
        row = [mode, seed, params, round(stats["seconds"], 5), stats["peak_extra_bytes"],
               round(float(total / n), 5), recall(result), list(down)]
        if mode in ("hx", "attention"):
            ar, br = [net.project(side, encode_all(net, side, item, reverse=True)[0])
                      for side, item in enumerate(gallery)]
            row.extend([recall(score(ar, b)), recall(score(a, br))])
    return row, result


def regularized_cca(x, y, ridge=.1):
    """Exact fixed-feature CCA. Five independent caption rows share each photo."""
    n = len(x)
    assert len(y) == 5 * n
    identity = torch.eye(H, dtype=torch.float64, device=x.device)
    stats = []
    for a in (x.double(), y.double()):
        mu = a.mean(0)
        sigma = a.std(0, unbiased=False).clamp_min(1e-6)
        z = (a - mu) / sigma
        L = torch.linalg.cholesky(z.T @ z / len(z) + ridge * identity)
        whitening = torch.linalg.solve_triangular(L, identity, upper=False).T
        stats.append((mu, sigma, whitening, z @ whitening))
    cross = stats[0][-1].T @ stats[1][-1].reshape(n, 5, H).mean(1) / n
    u, s, vt = torch.linalg.svd(cross, full_matrices=False)
    maps = []
    for (mu, sigma, whitening, _), axis in zip(stats, (u, vt.T)):
        w = (whitening @ axis[:, :DIM]) / sigma[:, None]
        maps.append((w, -mu @ w))
    return maps, float(s[:DIM].mean())


@torch.no_grad()
def direct(mode, table, images, texts, seed, n):
    timer = cuda_hx.begin()
    net = Towers(mode, table, seed).cuda().eval().requires_grad_(False)
    x, _ = encode_all(net, 0, images[:n])
    y, _ = encode_all(net, 1, texts[:n].reshape(-1, corpus.LENGTH))
    maps, avg = regularized_cca(x, y)
    stats = cuda_hx.finish(*timer)
    items = images[n:], texts[n:].reshape(-1, corpus.LENGTH)
    preds = []
    for side, (data, (w, bias)) in enumerate(zip(items, maps)):
        a, _ = encode_all(net, side, data)
        preds.append(F.normalize(a.double() @ w + bias, dim=1))
    matrix = score(*preds)
    return [mode, seed, 2 * (H+1) * DIM, round(stats["seconds"], 5), stats["peak_extra_bytes"],
            round(avg, 6), recall(matrix)], matrix


def main(out):
    global VOCAB
    started = perf_counter()
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    out.update(device=torch.cuda.get_device_name(), torch=str(torch.__version__),
               cuda=torch.version.cuda, seeds=list(SEEDS), epochs=EPOCHS, batch=BATCH)
    tables = coefficients()
    out["tangent_err"] = check_tangent(tables["linear"])
    raw, tokens, meta = corpus.load()
    n, count = meta["n"]
    VOCAB = meta["vocab"]
    images = torch.as_tensor(raw, device="cuda").float().permute(0, 3, 1, 2).contiguous()
    sigma, mu = torch.std_mean(images[:n], dim=(0, 2, 3), correction=0, keepdim=True)
    images = (images - mu) / sigma.clamp_min(1e-6)
    texts = torch.as_tensor(tokens, device="cuda")
    out.update(data=meta, setup_s=round(perf_counter() - started, 4),
               recall_pct="i2t@1,5,10 t2i@1,5,10", chance_pct=np.round(100*np.array(metrics.chance(count)), 6).tolist(),
               bp_fields="mode seed params fit_s peak_extra_bytes CE R down_image_text [reverse_img_R reverse_txt_R]",
               cca_fields="mode seed fitted_scalars fit_s peak_extra_bytes train_avg_canonical_corr R",
               bp=[], cca=[])
    warm = schedule(7, n)
    for mode in KINDS:
        train(mode, tables[mode], images, texts, 7, warm, True)
    regularized_cca(torch.randn(384, H, device="cuda"), torch.randn(1920, H, device="cuda"))
    records = {}
    for seed in SEEDS:
        order = schedule(seed, n)
        rng = np.random.default_rng(2000 + seed)
        for algo, kinds in (("bp", KINDS), ("cca", DIRECT)):
            for mode in rng.permutation(kinds).tolist():
                args = (mode, tables[mode], images, texts, seed)
                row, matrix = train(*args, order) if algo == "bp" else direct(*args, n)
                out[algo].append(row)
                records.setdefault(algo + "/" + mode, []).append(matrix)
    if len(set(r[2] for r in out["bp"])) != 1:
        raise ValueError("unmatched trainable weights")
    out["paired_mR_pp_hx_bp_minus"] = {key: metrics.paired_ci(records["bp/hx"], matrix)
                                    for key, matrix in records.items() if key != "bp/hx"}
    out["total_s"] = round(perf_counter() - started, 5)


if __name__ == "__main__":
    out = {}
    try:
        main(out)
        payload = json.dumps(out, separators=(",", ":"), allow_nan=False)
        if len(payload.encode()) >= 11000:
            raise ValueError(f"record size {len(payload.encode())}")
    except Exception as exc:
        # Include local line numbers without logging any redirected URLs.
        payload = json.dumps(dict(failure=type(exc).__name__,
                                  message=str(exc).split("https://")[0][:420],
                                  frames=[(f.name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)[-8:]],
                                  bp_completed=len(out.get("bp", [])),
                                  cca_completed=len(out.get("cca", []))))
    Path("result.json").write_text(payload, encoding="utf8")
