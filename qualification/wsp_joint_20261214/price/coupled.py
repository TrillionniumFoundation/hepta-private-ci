"""Supplementary audit of joint effective and raw-word limits. Never publishes adapters."""
from run import Archive, Path, Space, dump, np, require, score, sys
from numpy.linalg import norm


def audit(a, out):
    act = norm(a.cur["model.act_head.2.B"] @ a.cur["model.act_head.2.A"])
    safe = np.sqrt(a.r1**2 - act**2 - a.r3**2) - 1e-6
    test = a.day > a.days[2]
    fit = (a.day < a.days[2]) & (a.y >= 0)
    rows = []
    for support in ["row768", "joint16"]:
        sp = Space(a, support, 1)
        if support == "joint16":
            # Only 128 of the 768 columns, so 2*128 + 768 F32 words at most.
            x = a.Z[fit]
            importance = np.sum((x - x.mean(axis=1, keepdims=True))**2, axis=(0, 1))
            cols = np.argsort(-importance, kind="stable")[:128]
            v = np.zeros_like(sp.v)
            v[cols] = np.linalg.qr(sp.v[cols], mode="reduced")[0]
            sp.v = v
            sp.x = (x @ v).reshape(-1, 8)
            sp.at = (sp.q.T @ (a.L - a.P) @ v).ravel()
            sp.fixed1 = a.L - a.P - sp.lift(sp.at)
            sp.r1 = np.sqrt(safe**2 - norm(sp.fixed1)**2)
        for method, fn in [("direct", sp.direct), ("adam_pair", lambda: sp.adam("pair", .05)),
                           ("adam_ce", lambda: sp.adam("ce", .05))]:
            u, v = fn()
            d1, d3 = sp.expand(u, v)
            raw1 = np.linalg.lstsq(a.B1, d1 - (a.L-a.P), rcond=None)[0]
            raw3 = ((d3 - (a.l-a.p))/a.B3)[None]
            require(norm(raw3) < .999, "too large readout")
            mix = min(1., np.sqrt(.999**2-norm(raw3)**2)/max(norm(raw1), 1e-60))
            u = sp.at + mix*(u-sp.at)
            d1, d3 = sp.expand(u, v)
            raw1 = np.linalg.lstsq(a.B1, d1 - (a.L-a.P), rcond=None)[0]
            stored = [(a.cur[k]+d).astype("<f4").astype(float)-a.cur[k]
                      for k, d in [("1.A", raw1), ("3.A", raw3)]]
            l2 = np.sqrt(sum(norm(x)**2 for x in stored))
            z, meta = a.preview(d1, d3, a.r3)
            count = meta["n1"] + meta["n3"]
            total = np.sqrt(act**2 + meta["norm1"]**2 + meta["norm3"]**2)
            require(count <= 1024 and l2 <= 1 and total <= a.r1, "coupled limits")
            q = score(a, z, test)
            rows.append(dict(support=support, method=method, words=count, raw_norm=l2,
                             first_scale=mix, effective_norm=total, limit=a.r1, first=meta["norm1"],
                             last=meta["norm3"], act=act, candidate=meta["candidate"],
                             test_pair=q["pair"], test_nll=q["raw_nll"], test_hits=q["raw_hits"]))
    require(a.nundo == len(rows), "undo")
    dump(out/"coupled.csv", rows)


if __name__ == "__main__":
    audit(Archive(Path(sys.argv[1])), Path(sys.argv[2]))
