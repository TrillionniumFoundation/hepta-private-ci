@torch.no_grad()
def decoupled(net, stream, sliced, scores):
    # The last tuple already has the 1024-step validation and test count tables.
    val, test, a, m, c, n, meta = sliced[-1]
    extra = []
    for i, width in enumerate((64, 256)):
        query = sliced[i]
        for subset, original in zip(query[:2], (val, test), strict=True):
            assert all(
                torch.equal(s.flatten(), t.flatten()) for s, t in zip(subset, original, strict=True)
            )
        # Match the neural batches exactly. Group the same predictions into 1024-step write runs.
        start = sync(stream)
        prior = take(probabilities(net, query[0][0]), val[1])
        curve = torch.stack([-edit(prior, a, m, d).log2().mean() for d in OFFSETS])
        offset = OFFSETS[int(curve.argmin())]
        assert abs(float(curve[-1]) - scores[i]["curve"][-1]) < 1.0e-7
        pred = probabilities(net, query[1][0])
        b = edit(pred, c, n, offset)
        seconds = sync(stream) - start
        assert torch.isfinite(b).all() and float(abs(b.sum(1) - 1).max()) < 1.0e-11
        old = observe(pred, test[1])
        assert scores[i]["base"]["pred"] == old["pred"]
        extra.append(
            dict(
                t=width,
                choice=offset,
                curve=curve.tolist(),
                seconds=seconds,
                base=old["bits"],
                online=observe(b, test[1]),
            )
        )
    if net.kind == "rope":
        # Use boolean True for an allowed query-key pair in scaled_dot_product_attention.
        t = torch.arange(1024, device=stream.device)
        lag = t[:, None] - t
        allowed = (lag >= 0) & (lag < 256)
        assert int(allowed.sum()) == 256 * 257 // 2 + 768 * 256
        for layer in net.model:
            layer.local_mask = allowed
        try:
            u = val[0][:2]
            base = net(u)
            prefix = float((base[:, :256] - net(u[:, :256])).abs().max())
            changed = u.clone()
            changed[:, :513] = (changed[:, :513] + 1) % 65
            # Two layers can reach at most 510 steps into the past.
            isolation = float((net(changed)[:, -1] - base[:, -1]).abs().max())
            assert max(prefix, isolation) < 1.0e-4
            record = compare(net, stream, sliced[-1])
            record.update(prefix=prefix, isolation=isolation)
            extra.append(record)
        finally:
            for layer in net.model:
                layer.local_mask = None
    return extra
