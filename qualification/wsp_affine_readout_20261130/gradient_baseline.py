"""Explicit gradient baseline. Never imported by the direct-edit candidate path."""
import numpy as np
import affine_readout as R


def run_trial(features, centers, heads, *, group, seed, budget, emit, work):
    """Emit four fixed snapshots; caller handles DEV selection and original ownership."""
    import torch
    from torch.nn import functional as F
    if group not in ("centers_only", "heads_only", "centers_and_heads") or seed not in (0, 1, 2):
        raise ValueError("one prespecified baseline group and seed")
    if work:
        raise ValueError("fresh trial ledger; no hidden continuation")
    _, c, a = R.inputs(features, centers, heads)
    if c.shape != (3, 64) or a.shape != (3, 16, 64) or any(x.shape != (2048, 64) for x in features):
        raise ValueError("frozen 2048-pair, 64-to-16 baseline contract")
    if torch.get_num_threads() != 1:
        raise ValueError("one CPU thread under the owned numerical profile")
    budget()
    z = [torch.from_numpy(np.array(x, dtype=np.float32, copy=True)) for x in features]
    c = torch.from_numpy(c.astype(np.float32))
    a = torch.from_numpy(a.astype(np.float32))
    parameters = []
    if group != "heads_only":
        c = torch.nn.Parameter(c); parameters.append(c)
    if group != "centers_only":
        a = torch.nn.Parameter(a); parameters.append(a)
    optimizer = torch.optim.AdamW(parameters, lr=0.002, betas=(0.9, 0.999),
                                  eps=1e-8, weight_decay=0.01, foreach=False)
    rng = np.random.default_rng(seed)
    work.update(steps_started=0, optimizer_updates=0, gradient_calls_attempted=0,
                gradient_calls_completed=0, head_training_rows=0,
                paired_score_entries=0, encoder_forwards=0, encoder_gradients=0,
                emitted_steps=[], last_loss=None, group=group, seed=seed,
                training_device="cpu", batch_size=64, thread_count=1)
    def snapshot(step):
        candidate = R.stored(c.detach().numpy(), a.detach().numpy())
        receipt = dict(work, emitted_steps=[*work["emitted_steps"], step])
        emit(dict(step=step, candidate=candidate, work=receipt))
        work["emitted_steps"].append(step)
        budget()
    snapshot(0)
    with torch.enable_grad():
        for step in range(1, 513):
            budget()
            if (step - 1) % 32 == 0:
                permutation = rng.permutation(2048)
            offset = ((step - 1) % 32) * 64
            ix = torch.from_numpy(permutation[offset:offset + 64])
            work["steps_started"] += 1
            optimizer.zero_grad(set_to_none=True)
            out = [F.normalize((x[ix] - c[j]) @ a[j].T, dim=1, eps=1e-7)
                   for j, x in enumerate(z)]
            work["head_training_rows"] += 3 * len(ix)
            terms = []
            target = torch.arange(len(ix))
            for j, k in ((0, 1), (0, 2), (1, 2)):
                scores = out[j] @ out[k].T / 0.15
                terms.extend((F.cross_entropy(scores, target), F.cross_entropy(scores.T, target)))
                work["paired_score_entries"] += len(ix) ** 2
            loss = torch.stack(terms).mean()
            if not torch.isfinite(loss):
                raise ValueError("nonfinite original contrastive loss")
            work["last_loss"] = float(loss.detach())
            work["gradient_calls_attempted"] += 1
            loss.backward()
            work["gradient_calls_completed"] += 1
            torch.nn.utils.clip_grad_norm_(parameters, 1.0, error_if_nonfinite=True)
            optimizer.step()
            work["optimizer_updates"] += 1
            if step in (32, 128, 512):
                snapshot(step)
    budget()
