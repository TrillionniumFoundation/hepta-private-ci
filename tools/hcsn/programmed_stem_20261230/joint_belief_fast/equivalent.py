"""Full frozen-input equivalence. No held-out labels or forecast vectors are used."""
from pathlib import Path
import sys
import os
import json
import resource
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastreader import Model, Host, Alternate, reader, CAP
from fastkernel import ROOT, OLD, sha, check, expand, emit, ref, np, workspace, Baseline, Kernel, decide

ORIGINAL = json.loads((OLD / "RESULTS.json").read_bytes())


def physical():
    packet = subprocess.check_output([sys.executable, "-IB", str(ROOT / "packet.py")])
    check(len(packet) == 256 and sha(packet) == ORIGINAL["payload"])
    return packet


def same(a, b, name):
    check(a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes(), name)


def record(i, meta, x, cells, host, baseline, standard, alternate):
    # The public fast paths have no access to metadata or to baseline outputs.
    fast = standard(x)
    compiled = alternate(x)
    h = host.features(x)
    p = host.pack(x, h)
    a = host.dispatch(standard.kernel, p)
    z = host.dispatch(alternate.kernel, p)
    old_feature = ref.features(cells, x)
    old_input = ref.package(x, old_feature)
    old_raw = baseline.run(old_input)
    w, _, _, _ = ref.collect()
    expected = ORIGINAL["rows"][i]
    same(h, old_feature, "F64 features")
    same(p, old_input, "input bytes")
    same(a, old_raw, "HIA registers and totals")
    same(z, old_raw, "translated registers and totals")
    check(sha(h.tobytes()) == expected["features"])
    check(sha(a[:, :48].tobytes()) == expected["state"])
    check(sha(a[:, 48:50].tobytes()) == expected["cases"]["28"]["integer"])
    fixed, score, routed = decide(old_raw[:, 48:50], 28, x.shape[1], x, old_feature, w)
    exact = ref.reference(old_feature, x, w)[0]
    same(standard.exact(x, h), exact, "packet F64")
    same(standard.double_control(x, h), exact, "compiled F64")
    check(sha(exact.tobytes()) == expected["reference"])
    check(sha(score.tobytes()) == expected["cases"]["28"]["protected_score"])
    for result in (fast, compiled):
        for name, target in (("fixed", fixed), ("score", score), ("positive", score>0),
                             ("redirect", routed)):
            same(result[name], target, name)
        same(result["positive"], exact > 0, "F64 decisions")
    # Artificial boundary words on the first five existing inputs test both edges.
    # These are not natural scores and are excluded from every reported rate.
    t = CAP[x.shape[1]]
    fake = np.zeros((5, 52), "<u8")
    fake[:, 48:50] = [[0, t+1], [0, t], [0, 0], [t, 0], [t+1, 0]]
    edge = standard.gate(fake, x[:5], h[:5])
    check(edge["redirect"].tolist() == [False, True, True, True, False])
    same(edge["score"][1:4], ref.reference(h[1:4], x[1:4], w)[0], "forced fallback")
    return dict(scene=meta["scene"], rows=len(x), horizon=x.shape[1], symbols=sha(x.tobytes()),
                features=sha(h.tobytes()), packed=sha(p.tobytes()), all_words=sha(a.tobytes()),
                state=sha(a[:, :48].tobytes()), terminal=sha(a[:, 48:50].tobytes()),
                fixed=sha(fixed.tobytes()), protected=sha(score.tobytes()), f64=sha(exact.tobytes()),
                f64_score_diff=int(np.count_nonzero(score!=exact)), f64_max_abs=float(max(abs(score-exact))),
                f64_sign_diff=int(np.count_nonzero((score>0)!=(exact>0))), redirects=int(routed.sum()),
                boundary_checks=len(fake), mismatched_rows=0)


def rejects(packet):
    x = next(ref.panels())[2][:2]
    def refuse(fn):
        try:
            fn()
        except ValueError:
            return 1
        raise ValueError("unexpected acceptance")
    rejected = 0
    for mode in ("hia", "checked"):
        with reader(packet, mode) as run:
            value = run(x)
            check(value["score"].shape == (2,))
            for bad in (x[:, :-1], x[:0], x.astype(float), x*0, x[0], x.tolist()):
                rejected += refuse(lambda: run(bad))
        rejected += refuse(lambda: run(x))
    rejected += refuse(lambda: expand(packet[:-1]))
    rejected += refuse(lambda: expand(bytes([packet[0]^1])+packet[1:]))
    rejected += refuse(lambda: expand(bytearray(packet)))
    return rejected


def main():
    check(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")))
    packet = physical()
    cells = ref.load()
    rows = []
    with workspace() as context:
        host = Host(context, cells)
        base = Baseline(str(context[0]), packet, (28,))
        check(base.receipt == ORIGINAL["compiled"]["28"])
        a = Kernel(context, packet, 8)
        b = Alternate(context, packet, 8)
        check(a.receipt["ir"] == b.receipt["ir"])
        std = Model(host, a, packet)
        alt = Model(host, b, packet)
        for i, meta, x in ref.panels():
            row = record(i, meta, x, cells, host, base, std, alt)
            print(i, row["f64_max_abs"], row["redirects"], row["mismatched_rows"], flush=True)
            rows.append(row)
        receipts = dict(host=host.receipt, original=base.receipt, hia=a.receipt, checked=b.receipt)
        w, _, _, _ = ref.collect()
        same(std.w, w, "restored signed zeros")
        before = np.zeros(60)
        before[list(ref.S)] = 2*w[1, list(ref.S)]
        bad = np.array([-before/2, before/2], "<f4")
        zero_control = dict(digest=sha(bad.tobytes()), numeric_diff=int(np.count_nonzero(bad!=w)),
                            word_diff=int(np.count_nonzero(bad.view("<u4")!=w.view("<u4"))))
    result = dict(physical=sha(packet), restored=sha(w.tobytes()), signed_zero_control=zero_control,
                  receipts=receipts, rows=rows, rejected=rejects(packet))
    check(len(rows) == 6 and result["rejected"] == 17)
    for filename, data in (("fast28.hia", emit(8).encode()), ("EQUIV.json", ref.encode(result))):
        p = ROOT / filename
        if sys.argv[1:] == ["--write"]:
            with p.open("xb") as f:
                f.write(data)
        else:
            check(not sys.argv[1:] and p.read_bytes() == data, filename)
        print(filename, len(data), sha(data), flush=True)
    print("peak KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, flush=True)


if __name__ == "__main__":
    main()
