"""Queue-aware replan prices for pre-admitted requests. Deterministic quote model."""
import argparse
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import run


def optimal(cache, solve, price, quotes, batch):
    """Offline optimum with free knowledge of both moments, per arrival burst."""
    static, dynamic = np.exp(2*price*quotes)
    m, v = cache.reshape(-1, batch), solve.reshape(-1, batch)
    suffix = np.zeros(len(m))
    choices = np.empty(m.shape, bool)
    for i in reversed(range(batch)):
        a, b = static*(m[:, i] + suffix), dynamic*(v[:, i] + suffix)
        choices[:, i] = b < a
        suffix = np.minimum(a, b)
    return choices.ravel(), suffix


def gate(cache, lower, price, quotes, batch):
    """No solve values or future posteriors, only the pending count."""
    if quotes[1] <= quotes[0] or price == 0.:
        return np.ones(len(cache), bool)
    pending = batch-1-np.arange(len(cache)) % batch
    delta = np.expm1(2*price*(quotes[1]-quotes[0]))
    saving = lower - cache + delta*(lower + pending*np.exp(-2.))
    return saving < 1e-12


def charge(choices, cheap, full, price, quotes, batch):
    times = np.where(choices, quotes[1], quotes[0]).reshape(-1, batch).cumsum(1)
    moments = np.where(choices, full, cheap).reshape(-1, batch)
    return (moments * np.exp(2*price*times)).sum(1)


def enumerate_check(cache, solve, price, quotes):
    # Explicit 2^8 reference, including the case of equal costs.
    choices = np.array(list(product([False, True], repeat=8)))
    times = np.where(choices, quotes[1], quotes[0]).cumsum(1)
    cost = np.exp(2*price*times)
    s, v = cache.reshape(-1, 8), solve.reshape(-1, 8)
    values = s @ (cost*(~choices)).T + v @ (cost*choices).T
    _, opt = optimal(cache, solve, price, quotes, 8)
    delta = abs(values.min(1) - opt).max()
    assert delta < 1e-12
    return float(delta)


def costs(nc, plan, temp):
    model = nc.Live(nc.reference, nc.archived_policy())
    compiled = run.export(nc, plan, model, temp / "pack.bin")
    with (temp / "priced.bin").open("wb") as output:
        output.write(b"HCBATCH1")
        output.write(np.stack([compiled["lower"], compiled["upper"]], 1).astype("<f8").tobytes())
        output.write((temp / "pack.bin").read_bytes())
    _, truth, _, _, p = run.requests(nc, model, temp / "inputs.bin")
    k = p.argmax(1)
    upper = (compiled["upper"][k]*p).sum(1)
    lower = (compiled["lower"][k]*p).sum(1)
    terminal = np.zeros((81, len(p)))
    for i in range(64):
        terminal += compiled["costs"][:, k, i]*p[:, i]
    graph = compiled["graph"]
    action, full = nc.c.bellman(graph, terminal)
    assert np.all(lower <= full+1e-13) and np.all(full <= upper+1e-13)
    tree = nc.c.full_history(graph, action)
    cheap = nc.c.unpack(model.blob)[:, k]
    # Independent settlement only. None of these scores enters optimal() or gate().
    dictionary = [v.double().numpy() for v in nc.train.dictionary("cpu")[1]]
    q = nc.c.qualities(list(model.decoder.tiers()), dictionary)[0]
    observed = np.exp(-2*q[:, k, truth])
    def integrate(words):
        return nc.c.enumerate_law(lambda bits: words[nc.c.index(bits)], observed, terminal)
    cheap_eval, u, _ = integrate(cheap)
    exact_eval, v, _ = integrate(tree)
    assert abs(u-upper).max() < 1e-13 and abs(v-full).max() < 1e-13
    high = np.floor(p.max(1)*nc.SCALE) >= nc.GATE
    legacy = ~(high | ((compiled["slack"][k]*p).sum(1) >= 1.e-12))
    return upper, lower, full, cheap_eval, exact_eval, legacy


def study(data, quotes, price, batch, temp):
    upper, lower, full, cheap_eval, exact_eval, legacy = data
    oracle, value = optimal(upper, full, price, quotes, batch)
    gate_one = gate(upper, lower, price, quotes, 1)
    aware = gate(upper, lower, price, quotes, batch)
    assert not np.any(oracle & ~aware)
    assert not np.any(aware & ~gate_one)
    premium = price*(quotes[1]-quotes[0])
    raw = subprocess.check_output([str(temp/"check_price"), str(temp/"priced.bin"),
                                   str(temp/"inputs.bin"), str(premium), str(batch)])
    trace = np.frombuffer(raw, dtype=[("solve", "u1"), ("time_ns", "<u8")])
    assert np.array_equal(aware, trace["solve"])
    result = {}
    for name, choose in (("cache", np.zeros_like(oracle)), ("solve", np.ones_like(oracle)),
                         ("cert_1e-4", legacy), ("local", gate_one),
                         ("pending", aware), ("oracle_free_quotes", oracle)):
        conditional = charge(choose, upper, full, price, quotes, batch)
        actual = charge(choose, cheap_eval, exact_eval, price, quotes, batch)
        gap = .5*np.log(conditional.mean()/value.mean())
        assert gap >= -1e-13
        if name == "oracle_free_quotes":
            assert abs(conditional-value).max() < 1e-12
        if name == "pending":
            assert .5*np.log(conditional/value).max() <= batch*max(0., premium)+1e-12
        result[name] = dict(replans=int(choose.sum()), conditional_ce_gap=float(gap),
                            realized_ce=float(-.5*np.log(actual.mean()/batch)))
        if name == "pending":
            # Conservative surcharge: the isolated gate runs once per query.
            billed = quotes + np.median(trace["time_ns"])/1000.
            cq = charge(choose, upper, full, price, billed, batch)
            aq = charge(choose, cheap_eval, exact_eval, price, billed, batch)
            result[name]["gap_billing_gate"] = float(.5*np.log(cq.mean()/value.mean()))
            result[name]["ce_billing_gate"] = float(-.5*np.log(aq.mean()/batch))
    return dict(batch=batch, price=price, oracle_missed_by_pending=int(np.sum(oracle & ~aware)),
                rust_gate_checks=len(trace), rust_gate_ns_p50_p95=np.quantile(
                    trace["time_ns"], [.5, .95]).tolist(),
                arms=result)


def main():
    base = run.HERE.parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--v12", type=Path, default=base/"v12" if (base/"v12").is_dir() else base)
    parser.add_argument("--timing", type=Path, default=run.HERE/"results.json")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--export", type=Path, help="write the Rust gate and controller data")
    args = parser.parse_args()
    timing = json.loads(args.timing.read_bytes())["timing"]
    quotes = np.array([timing["arms"][k]["single"][0] for k in ("static", "exact")])
    if not __debug__ or not np.isfinite(quotes).all() or (quotes<0.).any():
        parser.error("enable assertions and supply finite nonnegative service quotes")
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    with tempfile.TemporaryDirectory() as td:
        temp = Path(td)
        nc, plan = run.dependencies(args.v12.resolve(), temp)
        data = costs(nc, plan, temp)
        subprocess.run(["rustc", "--edition=2021", "-Copt-level=3", "-Ctarget-cpu=native",
                        str(run.HERE/"check_price.rs"), "-o", str(temp/"check_price")], check=True)
        cases = [study(data, quotes, price, batch, temp)
                 for price in timing["prices_per_us"] for batch in (1, 32)]
        if args.export:
            args.export.write_bytes((temp / "priced.bin").read_bytes())
    checks = [enumerate_check(data[0], data[2], price, quotes)
              for price in [0., *timing["prices_per_us"]]]
    report = dict(
        n=len(data[0]), quoted_service_us=quotes.tolist(),
        exhaustive_checks_8=3*len(data[0])//8, max_enumeration_difference=max(checks),
        cases=cases,
    )
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.out:
        args.out.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
