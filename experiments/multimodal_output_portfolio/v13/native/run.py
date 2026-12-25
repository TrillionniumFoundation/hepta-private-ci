"""Compile the V12 checkpoint for Rust, verify live traces, and time a single worker."""
import argparse
import copy
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ARMS = ("queue", "retry", "cert_retry", "static", "exact", "legacy_hia", "cert_hia", "cert_rust")
GROUPS = ("iid", "ood")
SIZE = 2048
N = len(GROUPS) * SIZE
HEADS = (32, 32, 36, 108)
RESP = np.dtype([
    ("k", "u1"), ("solved", "u1"), ("word", "<u8"), ("actions", "u1", 4),
    ("x", "u1", 4), ("f", "u1", 4), ("y", "<f8", sum(HEADS)),
])
TRACE = np.dtype([("p", "<f8", 64), ("r", RESP, len(ARMS))])


def dependencies(v12, temp):
    for suffix, flags in (("arm", []), ("policy", ["--stop"])):
        path = v12 / "joint/repair.py"
        raw = subprocess.check_output([sys.executable, "-B", str(path), *flags])
        (temp / f"positive_{suffix}.py").write_bytes(raw)
    sys.path[:0] = [str(temp), str(v12 / "progressive")]
    import native_compact as nc
    import plan
    nc.torch.set_num_threads(1)
    return nc, plan


def compile_runner(nc, backend, temp):
    with nc.compiled(backend) as (_, _, info):
        # Rebuild under the same verified 65-source context with a linkable name.
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import build_program_machine
        lib = temp / "libdecision.so"
        build_program_machine(assemble_program(nc.source()), lib, linker="ld")
        assert sha256(lib.read_bytes()).hexdigest() == info["artifact_sha256"]
    flags = ["--edition=2021", "-Copt-level=3", "-Ctarget-cpu=native"]
    subprocess.run(["rustc", *flags, "-L", str(temp), "-Clink-arg=-Wl,-rpath,$ORIGIN",
                    str(HERE / "runner.rs"), "-o", str(temp / "runner")], check=True)
    return info, flags


def queue_word(order):
    # A retry queue is itself a feedback tree: success advances, failure stays.
    return sum((order[offset] + 1) << (3 * (node - 1))
               for node in range(1, 16)
               if (offset := node.bit_count() - 1) < len(order))


def export(nc, plan, model, path):
    graph = nc.lattice()
    index = {node: i for i, node in enumerate(graph)}
    costs = np.stack([nc.terminal(model.decoder, model.anchors, k) for k in range(64)], 1)
    # Perfect-information lower bound for fixed code k and target s.
    flat = costs.reshape(81, -1)
    _, lower = nc.c.bellman(graph, flat)
    table = nc.c.unpack(model.blob)
    upper = nc.c.enumerate_law(lambda bits: table[nc.c.index(bits)].repeat(64), flat, flat)[0]
    assert np.min(upper - lower) > -1e-13
    slack = (np.exp(2*nc.c.TOL) * lower - upper).reshape(64, 64)
    retry = plan.open_plans()[1]
    words = np.array([queue_word(seq) for j in range(5) for seq in product(range(4), repeat=j)
                      if all(seq.count(m) <= 2 for m in range(4))], dtype="<u8")
    assert len(words) == len(retry) == 285
    retry_moments = (retry @ flat).reshape(285, 64, 64)
    chosen = retry_moments.diagonal(axis1=1, axis2=2).argmin(0)
    queue = words[chosen]
    retry_slack = (np.exp(2*nc.c.TOL)*retry_moments.min(0)
                   - retry_moments[chosen, np.arange(64)])
    state = {k: v.double().numpy() for k, v in model.network.net.state_dict().items()}
    with path.open("wb") as out:
        def real(data):
            out.write(np.ascontiguousarray(data, "<f8").tobytes())
        out.write(struct.pack("<8sq", b"HEPTA13\0", nc.GATE))
        real(np.concatenate([t.double().numpy() for t in model.network.tables], axis=1).T)
        real(state["embed.weight"])
        real(state["embed.bias"])
        for key in ("diffusion", "recovery", "regeneration", "adaptation", "decay", "rate", "boundary"):
            x = np.logaddexp(0., state["core." + key])
            if key in ("diffusion", "boundary"):
                x += 1e-4
            if key in ("decay", "rate"):
                x = np.exp(-0.5*x)
            real(x)
        for key in ("bias", "drift.weight", "gates.weight", "gates.bias", "cin.weight",
                    "cin.bias", "cs.weight", "out.weight", "norm.weight", "norm.bias"):
            real(state["core." + key])
        real(state["scale.weight"])
        real(state["scale.bias"])
        out.write(np.concatenate(model.decoder.layers, axis=2).tobytes())
        real(costs.transpose(1, 2, 0))
        real(slack)
        real(retry_slack)
        out.write(np.array([nc.word_at(model.blob, k) for k in range(64)], "<u8").tobytes())
        out.write(queue.tobytes())
        for node, edges in graph.items():
            out.write(struct.pack("<BB", plan.IDX[node[0]], len(edges)))
            for m, prob, yes, no in edges:
                out.write(struct.pack("<BHHd", m+1, index[yes], index[no], prob))
        for word, law in zip(words, retry, strict=True):
            ids = np.flatnonzero(law)
            pad = 5-len(ids)
            out.write(struct.pack("<Q5B", word, *np.pad(ids, (0, pad))))
            real(np.pad(law[ids], (0, pad)))
    return dict(graph=graph, costs=costs, slack=slack, retry=retry, words=words, queue=queue,
                retry_slack=retry_slack, lower=lower.reshape(64, 64), upper=upper.reshape(64, 64))


def requests(nc, model, path):
    archive = json.loads(nc.REPORT.read_bytes())["groups"]
    truth, samples, masks = [], [], []
    for g, name in enumerate(GROUPS):
        inputs, labels = nc.train.dataset(SIZE, 47492520+g, bool(g), "cpu")
        assert nc.train.checksum(inputs+labels) == archive[name]["sha256"]
        samples.append(nc.torch.cat(inputs, 1))
        truth.append(labels[0].reshape(-1, 4, 8).argmax(-1)[:, :3].numpy() @ [16, 4, 1])
        rng = np.random.default_rng(47492540+g)
        for _ in range(SIZE):
            law = nc.PROB[rng.integers(2)]
            masks.append((rng.random(4)[:, None] < law[None]) @ [1, 2, 4, 8])
    samples = nc.torch.cat(samples)
    masks = np.asarray(masks, np.uint8)
    with path.open("wb") as f:
        for x, mask in zip(samples.numpy(), masks, strict=True):
            f.write(x.astype("<f4").tobytes())
            f.write(mask.tobytes())
    with nc.torch.no_grad():
        xs = samples.split(HEADS, 1)
        old = model.network.net(xs, model.network.tables).double().softmax(1).numpy()
        ref = copy.deepcopy(model.network.net).double()
        p = ref([x.double() for x in xs], [t.double() for t in model.network.tables])
    return archive, np.concatenate(truth), masks, old, p.softmax(1).numpy()


def check_trace(nc, model, pack, sample, raw):
    rows = np.frombuffer(raw, TRACE)
    assert len(rows) == N
    archive, truth, masks, old, ref = sample
    p, codes = rows["p"], rows["p"].argmax(1)
    assert np.max(abs(p-ref)) < 1e-11
    assert np.array_equal(codes, old.argmax(1))
    # Use the same left-to-right dot product for deterministic ties between actions.
    moments = np.zeros((81, N))
    for s in range(64):
        moments += pack["costs"][:, codes, s]*p[:, s]
    unordered = np.empty_like(moments)
    for begin in range(0, N, 64):
        block = slice(begin, begin+64)
        unordered[:, block] = np.einsum("xks,ks->xk", pack["costs"][:, codes[block]], p[block])
    alt_actions, alt_optimal = nc.c.bellman(pack["graph"], unordered)
    alt_tree = nc.c.full_history(pack["graph"], alt_actions).T
    actions, optimal = nc.c.bellman(pack["graph"], moments)
    tree = nc.c.full_history(pack["graph"], actions).T
    full = (tree.astype(np.uint64) << (3*np.arange(15, dtype=np.uint64))).sum(1)
    retry_value = pack["retry"] @ moments
    retry = pack["words"][retry_value.argmin(0)]
    point = np.array([nc.word_at(model.blob, int(k)) for k in codes], dtype="<u8")
    high = np.floor(nc.SCALE*p.max(1)) >= nc.GATE
    linear = (pack["slack"][codes]*p).sum(1) >= 1e-12
    solved = ~(high | linear)
    retry_solved = ~(high | ((pack["retry_slack"][codes]*p).sum(1) >= 1e-12))
    assert np.array_equal(rows["r"][:, -1], rows["r"][:, -2])
    dictionary = [v.double().numpy() for v in nc.train.dictionary("cpu")[1]]
    tiers = list(model.decoder.tiers())
    score, _, decoded = nc.c.qualities(tiers, dictionary)
    assert np.all(decoded == np.arange(64))
    actual = np.exp(-2*score[:, codes, truth])
    expected_words = (pack["queue"][codes], retry, np.where(retry_solved, retry, pack["queue"][codes]),
                      point, full, np.where(high, point, full),
                      np.where(solved, full, point), np.where(solved, full, point))
    refs = dict(
        rows=N, float64_max_error=float(abs(p-ref).max()),
        v12_float32_batch_max_error=float(abs(p-old).max()),
        v12_float32_batch_changed_codes=int(np.sum(codes != old.argmax(1))),
        old_gate_changes=int(np.sum(high != (np.floor(nc.SCALE*old.max(1)) >= nc.GATE))),
        einsum_order_changed_trees=int(np.sum((alt_tree != tree).any(axis=1))),
        einsum_order_max_root_moment_change=float(abs(alt_optimal-optimal).max()),
        hia_vs_rust_checks=15*16*8*4+6*13, arms={},
    )
    results = {}
    for j, name in enumerate(ARMS):
        r = rows["r"][:, j]
        assert np.array_equal(r["k"], codes)
        assert np.array_equal(r["word"], expected_words[j]), name
        target_solved = {"exact": True, "retry": True, "cert_retry": retry_solved, "legacy_hia": ~high,
                         "cert_hia": solved, "cert_rust": solved}.get(name, False)
        assert (r["solved"] == target_solved).all()
        x = np.zeros((N, 4), int)
        f = np.zeros_like(x)
        pos = np.zeros(N, np.uint64)
        live = np.ones(N, bool)
        for t in range(4):
            act = ((r["word"] >> (3*pos)) & 7).astype(int)
            assert np.array_equal(r["actions"][:, t], np.where(live, act, 255))
            live &= act != 0
            ix = np.flatnonzero(live)
            m = act[ix] - 1
            ok = ((masks[ix, t] >> m) & 1)
            x[ix, m] += ok
            f[ix, m] += 1-ok
            pos[ix] = 2*pos[ix]+1+ok.astype(np.uint64)
        assert np.array_equal(x, r["x"]) and np.array_equal(f, r["f"])
        media = np.concatenate([v[x[:, m], codes] for m, v in enumerate(tiers)], 1)
        error = np.max(abs(r["y"]-media))
        assert error < 1e-14
        def select(bits):
            return ((r["word"] >> (3*nc.c.index(bits))) & 7).astype(int)
        realized, predicted, _ = nc.c.enumerate_law(select, actual, moments)
        regret = .5*np.log(predicted/optimal)
        assert np.min(regret) >= -1e-13
        if name in ("exact", "legacy_hia", "cert_hia", "cert_rust"):
            assert regret.max() <= (1e-12 if name == "exact" else nc.c.TOL)
        if name == "retry":
            assert np.max(abs(predicted-retry_value.min(0))) < 1e-13
        retry_gap = .5*np.log(predicted/retry_value.min(0))
        if name == "cert_retry":
            assert -1e-13 <= retry_gap.min() and retry_gap.max() <= nc.c.TOL
        if name == "legacy_hia":
            for g, key in enumerate(GROUPS):
                ref_ce = archive[key]["arms"]["guarded"]["ce"]
                assert abs(nc.c.ce(realized[g*SIZE:(g+1)*SIZE])-ref_ce) < 1e-11
        refs["arms"][name] = dict(
            full_solves=int(r["solved"].sum()), max_conditional_ce_regret=float(regret.max()),
            word_mismatches=int(np.sum(r["word"] != expected_words[j])),
            max_output_error=float(error), sampled_expiries=int(f.sum()),
        )
        if "retry" in name:
            refs["arms"][name]["max_regret_within_retry"] = float(retry_gap.max())
        sampled = actual[x @ [27, 9, 3, 1], np.arange(N)]
        results[name] = realized, sampled
    return refs, results, rows


def benchmark(runner, rounds):
    raw = subprocess.check_output([*runner, "time", str(rounds)])
    vals = np.frombuffer(raw, "<u8").reshape(rounds, len(ARMS), N, 4)
    return np.stack([np.roll(block, k, axis=0) for k, block in enumerate(vals)]) / 1e3


def summarize(nc, sample, results, rows, timings):
    def latency(x):
        return np.round(np.quantile(x, [.5, .95, .99]), 4).tolist()

    def priced_ce(sampled, latency_us):
        def evaluate(price):
            # Same realized action tape as the timed call, in every trial.
            z = np.log(sampled)[None] + 2*price*latency_us
            return float(-.5*(np.logaddexp.reduce(z.ravel()) - np.log(z.size)))
        return [evaluate(price) for price in (1.e-6, 1.e-5)]

    perf = dict(rounds=len(timings), batch=32, latency_us=["p50", "p95", "p99"],
                prices_per_us=[1.e-6, 1.e-5], arms={})
    quality = {}
    for j, name in enumerate(ARMS):
        service, planning, wait, end = np.moveaxis(timings[:, j], -1, 0)
        solved = rows["r"][:, j]["solved"].astype(bool)
        _, sampled = results[name]
        batch_us = end[:, 31::32]
        perf["arms"][name] = dict(
            single=latency(service), plan=latency(planning),
            plan_recompute=latency(planning[:, solved]) if solved.any() else None,
            plan_cache=latency(planning[:, ~solved]) if not solved.all() else None,
            queue_wait=latency(wait), queue_response=latency(end), batch_total=latency(batch_us),
            queue_max_us=float(end.max()), queue_ge_50ms=int(np.sum(end >= 50000)),
            burst_per_second=float(32.e6/batch_us.mean()),
            median_per_round=np.round(np.median(service, axis=1), 4).tolist(),
            sampled_ce=nc.c.ce(sampled), priced_single=priced_ce(sampled, service),
            priced_queue=priced_ce(sampled, end),
        )
    for g, name in enumerate(GROUPS):
        sl = slice(g*SIZE, (g+1)*SIZE)
        correct = int(np.sum(rows["p"][sl].argmax(1) == sample[1][sl]))
        ce = {arm:nc.c.ce(y[0][sl]) for arm, y in results.items()}
        deltas = {}
        for a, b in (("exact","retry"), ("cert_rust","cert_retry"), ("cert_rust","exact"),
                     ("cert_rust","retry"), ("cert_rust","queue")):
            deltas[f"{a}_minus_{b}"] = nc.c.delta(results[a][0][sl], results[b][0][sl])
        quality[name] = dict(n=SIZE, correct=correct, exact_law_ce=ce, paired_ci95=deltas)
    return perf, quality


def main():
    base = HERE.parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("backend", type=Path)
    parser.add_argument("--v12", type=Path, default=base / "v12" if (base / "v12").is_dir() else base)
    parser.add_argument("--rounds", type=int, default=16)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--raw-us", type=Path, help="optional raw measurements in microseconds (.npy)")
    parser.add_argument("--export", type=Path, help="keep generated model and runner in this new directory")
    args = parser.parse_args()
    if args.rounds < 1 or not __debug__:
        parser.error("use a positive round count and enable Python assertions")
    v12 = args.v12.resolve()
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        nc, plan = dependencies(v12, temp)
        info, flags = compile_runner(nc, args.backend.resolve(), temp)
        model = nc.Live(nc.reference, nc.archived_policy())
        bundle = temp / "model.bin"
        replay = temp / "inputs.bin"
        pack = export(nc, plan, model, bundle)
        sample = requests(nc, model, replay)
        runner = [str(temp / "runner"), str(bundle), str(replay)]
        trace = temp / "trace.bin"
        with trace.open("wb") as out:
            subprocess.run([*runner, "trace"], stdout=out, check=True)
        refs, results, rows = check_trace(nc, model, pack, sample, np.memmap(trace, mode="r"))
        t = benchmark(runner, args.rounds)
        report = dict(hia=info, cpu=cpu, arch=platform.machine(), flags=flags,
                      rustc=subprocess.check_output(["rustc", "-V"], text=True).strip(),
                      bytes=bundle.stat().st_size, digest=sha256(bundle.read_bytes()).hexdigest(),
                      pack_v12=nc.PACK, tree_v12=nc.TREE, verification=refs)
        cpuinfo = Path("/proc/cpuinfo").read_text().splitlines()
        report["cpu_model"] = next((line.split(":", 1)[-1].strip() for line in cpuinfo
                                    if line.startswith("model name")), "unknown")
        report["timing"], report["quality"] = summarize(nc, sample, results, rows, t)
        if args.raw_us:
            np.save(args.raw_us, t)
        if args.export:
            import shutil
            args.export.mkdir(parents=True)
            for file in ("model.bin", "runner", "libdecision.so", "inputs.bin"):
                shutil.copy2(temp / file, args.export)
        data = json.dumps(report, indent=2, allow_nan=False) + "\n"
        if args.out:
            args.out.write_text(data)
        else:
            print(data, end="")


if __name__ == "__main__":
    main()
