"""CLINC150 action drift under binary32 source deletion and 8-bit readout storage."""
import argparse
from pathlib import Path
import platform
import resource
import subprocess
from time import perf_counter_ns

import numpy as np
import scipy
import sklearn
from threadpoolctl import threadpool_info, threadpool_limits

from ... import clinc as c
from .. import algebra as a, study as base
from ..factor import study as previous, triangular as t
from . import low, bound as b

HERE = Path(__file__).parent
STEPS = (0, *previous.BATCH)
SERVERS = ("float32", "int8")


def elapsed(start):
    return (perf_counter_ns()-start)/1e6


def drift(pred, initial, ref, prior_ref):
    difference, switch, real = pred != ref, pred != initial, ref != prior_ref
    return dict(different=int(difference.sum()), changed=int(switch.sum()),
                spurious=int((switch & ~real).sum()), missed=int((~switch & real).sum()),
                wrong_on_reference_changes=int((difference & real).sum()))


def gate(pred, margin, threshold, ref):
    passed = margin > threshold
    return passed, dict(rows=len(pred), served=int(passed.sum()),
                        different=int((passed & (pred != ref)).sum()))


def retry(z, ids, anchor, ref):
    if not len(ids):
        return ids, dict(rows=0, served=0, different=0, ms=0.)
    start = perf_counter_ns()
    query = z[ids]
    choice, gap = b.score(query, anchor.weights)
    required = b.threshold(b.Rows.prepare(query), anchor, anchor.weights)
    accepted, stats = gate(choice, gap, required, ref[ids])
    stats["ms"] = elapsed(start)
    return ids[~accepted], stats


def route(z, low_z, meta, weights, simple, improved, gram, rhs, ref, initial, prior_ref):
    (pred, gap), serve_ms = base.timed(b.score, low_z, weights)
    raw, plain_ms = base.timed(b.threshold, meta, simple, weights)
    _, plain = gate(pred, gap, raw, ref)
    adjusted, verify_ms = base.timed(b.threshold, meta, improved, weights)
    keep, accepted = gate(pred, gap, adjusted, ref)
    pending, precise = retry(z, np.flatnonzero(~keep), improved, ref)
    direct = dict(rows=0, served=0, different=0, ms=0., rebuild_ms=0.)
    if len(pending):
        start = perf_counter_ns()
        final = b.audit(gram, rhs, t.solve(gram, rhs).w)
        rebuild = elapsed(start)
        pending, direct = retry(z, pending, final, ref)
        direct["rebuild_ms"] = rebuild
    if initial is None:
        initial = pred
    report = dict(blind=drift(pred, initial, ref, prior_ref), plain=plain,
                  checked=accepted, retry=precise, direct=direct, abstain=len(pending),
                  score_ms=serve_ms, plain_threshold_ms=plain_ms, checked_threshold_ms=verify_ms,
                  max_weight_change_from_anchor=float(np.max(np.abs(improved.weights-weights))),
                  first_gap_required=a.extrema(adjusted), raw_gap_required=a.extrema(raw))
    return report, initial


def cache_remove(gram, rhs, u, v):
    gram -= u.T @ u
    rhs -= u.T @ v


def checkpoint(n, state, gram, rhs, x, target, z, low_z, meta, pool, baseline):
    start = perf_counter_ns()
    ref = previous.reference(x, target, pool[:n])[0]
    truth = b.score(z, ref.w)[0]
    ref_ms = elapsed(start)
    first = baseline.setdefault("reference", truth)
    simple, audit_ms = base.timed(b.audit, gram, rhs, state.w)
    refined, solve_ms = base.timed(low.refine, state, simple.residual)
    improved, confirm_ms = base.timed(b.audit, gram, rhs, refined)
    precise, diag_ms = base.timed(b.score, z, improved.weights)
    package, pack_ms = base.timed(low.quantize, state.w)
    decoded, unpack_ms = base.timed(low.decode, *package)
    reports = {}
    for name, w in zip(SERVERS, (state.w, decoded), strict=True):
        report, pred0 = route(z, low_z, meta, w, simple, improved, gram, rhs, truth,
                              baseline.get(name), first)
        baseline[name] = pred0
        reports[name] = report
    return dict(step=n, reference_changed=int((truth != first).sum()),
                float32_bound=simple.radius, refined_bound=improved.radius,
                refined_actions_different=int((precise[0] != truth).sum()),
                max_readout_error=float(np.max(np.abs(ref.w-state.w))),
                max_refined_error=float(np.max(np.abs(ref.w-refined))),
                reference_ms=ref_ms, audit_ms=audit_ms, refine_ms=solve_ms, confirm_ms=confirm_ms,
                quantize_ms=pack_ms, decode_ms=unpack_ms, diagnostic_score_ms=diag_ms,
                modes=reports)


def summary(points):
    result = {}
    for name in SERVERS:
        records = [p["modes"][name] for p in points]
        wrong = [r["blind"]["different"] for r in records]
        certified = [r[stage]["different"] for stage in ("plain", "checked", "retry", "direct")
                     for r in records]
        extra = [r["checked_threshold_ms"]+r["retry"]["ms"]+r["direct"]["ms"]
                 +r["direct"]["rebuild_ms"] for r in records]
        result[name] = dict(blind_different=wrong, max_false_certificate=max(certified),
                            max_abstain=max(r["abstain"] for r in records),
                            fast_served=[r["checked"]["served"] for r in records],
                            plain_served=[r["plain"]["served"] for r in records],
                            direct_rows=[r["direct"]["rows"] for r in records],
                            certification_pass=max(certified) == 0, extra_ms=a.extrema(extra))
    return result


def run(root, fn):
    release, train, y, mask, test, _ = base.data(root)
    pool = previous.candidates(mask)
    if len(pool) > b.MAX_DELETIONS or len(np.unique(pool)) != len(pool):
        raise ValueError("invalid removal schedule")
    frozen = np.zeros(len(train), dtype=bool)
    frozen[pool] = True
    (x, z, fingerprint), features_ms = base.timed(base.representation, train, frozen, test)
    target = np.eye(150)[y]
    b.check_input(x, target, z)
    start = perf_counter_ns()
    low_x, low_y, low_z = (m.astype(np.float32) for m in (x, target, z))
    meta = b.Rows.prepare(z)
    convert_ms = elapsed(start)
    state, initial_ms = base.timed(low.initialize, low_x, low_y)
    (gram, rhs), cache_ms = base.timed(a.moments, x, target, 1.)
    u, v, u32, v32 = x[pool].toarray(), target[pool], low_x[pool].toarray(), low_y[pool]
    edit_times, cache_times, records, baseline = [], [], [], {}
    for n in range(len(pool)+1):
        if n:
            state, ms = base.timed(low.remove, fn, state, u32[n-1:n], v32[n-1:n])
            edit_times.append(ms)
            _, ms = base.timed(cache_remove, gram, rhs, u[n-1:n], v[n-1:n])
            cache_times.append(ms)
        if n in STEPS:
            record = checkpoint(n, state, gram, rhs, x, target, z, low_z, meta, pool, baseline)
            record.update(edit_ms=sum(edit_times), cache_ms=sum(cache_times))
            records.append(record)
    threads = [{k: item[k] for k in ("internal_api", "num_threads", "version")}
               for item in threadpool_info()]
    if any(item["num_threads"] != 1 for item in threads):
        raise RuntimeError("multi-thread library")
    sources = ("PLAN.md", "rank32.c", "study.py", "bound.py", "low.py", "../factor/study.py",
               "../factor/triangular.py", "../study.py", "../algebra.py", "../../clinc.py",
               "../../sparse_core.py", "../../clinc_freeze.json")
    return dict(release=release, features=fingerprint, train=len(train), basis=int((~frozen).sum()),
                width=x.shape[1], test=len(test), classes=target.shape[1],
                checkpoints=records, summary=summary(records),
                one_edit_ms=a.extrema(edit_times), one_cache_ms=a.extrema(cache_times),
                state_bytes=dict(factor32=state.r.nbytes, weights32=state.w.nbytes,
                                 codes8=state.w.size, scales32=4*state.w.shape[1],
                                 gram64=gram.nbytes, rhs64=rhs.nbytes, refined64=2*state.w.nbytes),
                preparation_ms=dict(features=features_ms, convert=convert_ms,
                                    init32=initial_ms, init_cache64=cache_ms),
                environment=dict(python=platform.python_version(), os=platform.system(),
                                 numpy=np.__version__, scipy=scipy.__version__,
                                 sklearn=sklearn.__version__, threads=threads, flags=t.FLAGS,
                                 compiler=subprocess.check_output(["cc", "--version"],
                                                                  text=True).splitlines()[0]),
                sources={file: c.digest((HERE/file).read_bytes()) for file in sources},
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clinc_repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1), low.kernel() as operation:
        print(c.canonical(run(args.clinc_repo, operation)).decode())
