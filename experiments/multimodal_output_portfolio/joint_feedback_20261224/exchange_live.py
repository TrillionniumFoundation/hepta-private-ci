"""Issue the full online portfolio and independently value snapshots, one per possible expiry."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import torch
from scipy.special import logsumexp
from av_data import digest, dump, identity
from bounded_risk import curve, PRIMARY
from dates_opt import FEES
from debit import UNIT, PRICES
from exchange import ARMS, RISKS, value, prepare
from exchange_book import Book, stream
from exchange_fit import tasks, restore, saved
from filtered_data import load
from filtered_live import score, NAMES, associations
from filtered_market import Market
from native_circulate import ELF as RECEIVER, bind as circulation
from native_debit import ELF, bind as spending
from resource_opt import require
from syntax_law import factors
from verify_ewt import read


def sources(stage):
    names = ["exchange-fits.json", "exchange_book.py", "exchange_live.py", "test_exchange_book.py",
             "circulate-checks.json", "circulate-build.json", "circulate.hia", "native_circulate.py", "circulate.py",
             "debit-build.json", "debit.hia", "debit.py", "native_debit.py", "filtered_live.py",
             "bounded_risk.py", "syntax_eval.py", "dates_native.py", f"spoken-{stage}-panel.json"]
    return {k: digest(k) for k in names}


def choices(arm):
    return {"on": arm} if arm == "schedule" else {"on": arm, "off": "schedule"}


def collapse(matrix):
    # [date, recording, score]. Integrate exponential moments before taking logs.
    averaged = matrix.mean(0)
    averaged[:, 7] = logsumexp(matrix[..., 7], axis=0)-np.log(4.)
    return averaged


def supports(m, on, off):
    a, b = m.losses(on), m.losses(off)
    f = curve(a[2][:, 0], m.p, PRIMARY)[0]
    g, weight, _ = curve(b[2][:, 0], m.p, PRIMARY)
    derivative = (weight[:, :, None, None]*b[3][:, 0]).mean(1)
    linear = derivative*(off-on)
    gap = (f-g).mean(1)+linear.sum((1, 2))
    require(gap.min() >= -1.e-8, "support")
    return np.column_stack((gap, linear.reshape(len(on), 16)))


@torch.inference_mode()
def replay(model, act, d, labels, debit, receive):
    n = len(labels)
    account = Book(model, act, n, debit, receive)
    def get(left, right):
        return d["x"][:, left:right]
    # Pay up to each date, save its completed delivery and then extend only its continuation.
    snapshots = list(stream(account, get))
    batch = prepare(d, DESIGN)
    buy, z, physical, _ = model(batch["x"], act, True)
    order = buy.numpy()
    q = factors(z.numpy(), d["colors"])
    market = Market(d, q[:, None], physical.numpy()[:, None], DESIGN, STATS["prior"])
    panel = market.losses(order)
    obj, reward, error, _ = value(model, batch, act, "risk", True)
    balance = 16.*UNIT-((order @ PRICES).cumsum(1)+FEES)*UNIT
    actual = []
    for t, book in enumerate(snapshots):
        ledger = book["ledger"]
        require((book["last"] == t).all() and np.array_equal(book["first"], d["first"]) and
                np.array_equal(book["color"], d["colors"][:, t]), "prefix mask")
        require(np.array_equal(ledger[:, :t+1, :4], order[:, :t+1]*UNIT) and
                np.array_equal(ledger[:, :t+1, 4], balance[:, :t+1]) and
                (ledger[:, t+1:] == -1).all() and np.isnan(book["q"][:, t+1:]).all(), "exact orders")
        require(abs(book["q"][:, :t+1]-q[:, :t+1]).max() < 1.e-10, "vintages")
        actual.append(score(book, {"text": d["text"], "y": d["y"]}, labels, market.p[:, t], market.scales))
    raw = np.stack(actual)
    truth = raw.transpose(1, 0, 2)
    gap = max(float(np.abs(truth[..., j]-other).max()) for j, other in
              ((slice(0, 4), panel[0][:, 0]), (slice(0, 4), error.numpy()), (4, panel[1]),
               (5, -panel[2][:, 0]), (5, -reward.numpy()), (6, obj.numpy())))
    require(gap < 1.e-8 and account.calls == n*16 and account.moves == n*(36 if act == "exchange" else 0),
            "executed scores")
    return dict(raw=raw, gap=gap, market=market, order=order, debit=account.calls, receive=account.moves,
                changed=int(account.nonzero))


def evaluate(model, arm, data, labels, debit, receive, width=256):
    names = choices(arm)
    count = {k: dict(debit=0, receive=0, gap=0., changed=0) for k in names}
    rows = {k: [] for k in names}
    alignment, activity = [], []
    for start in range(0, len(labels), width):
        sl = slice(start, start+width)
        batch = {k: v[sl] for k, v in data.items()}
        units = {}
        for key, program in names.items():
            result = replay(model, program, batch, labels[sl], debit, receive)
            units[key] = result
            rows[key].append(collapse(result["raw"]))
            for j in ("debit", "receive", "changed"):
                count[key][j] += result[j]
            count[key]["gap"] = max(count[key]["gap"], result["gap"])
        if arm != "schedule":
            x, y = units["on"], units["off"]
            a, b = x["order"], y["order"]
            if arm == "exchange":
                require(np.array_equal(a.sum(1), b.sum(1)) and np.array_equal(a @ PRICES, b @ PRICES)
                        and np.array_equal(x["raw"][..., 4], y["raw"][..., 4]), "both margins")
            alignment.append(supports(x["market"], a, b))
            activity.append(np.column_stack(((a != b).any((1, 2)), .5*(abs(a-b) @ PRICES).sum(1))))
    arrays = {k: np.concatenate(group) for k, group in rows.items()}
    if alignment:
        arrays.update(effect=np.concatenate(alignment), activity=np.concatenate(activity))
        penalty, linear = arrays["effect"][:, 0], arrays["effect"][:, 1:].sum(1)
        require(abs(arrays["on"][:, 6]-arrays["off"][:, 6]-penalty+linear).max() < 1.e-8, "same contents")
    return arrays, count


def run_one(job):
    name, (body, arm, risk, seed) = job
    torch.set_num_threads(1)
    base = ROOT/"exchanges"/f"{STAGE}-{name}"
    log, data = base.with_suffix(".json"), base.with_suffix(".npz")
    if log.is_file() and data.is_file():
        prior = json.loads(log.read_bytes())
        if prior["sources"] == STAMP:
            with np.load(data, allow_pickle=False) as z:
                require(identity(dict(z)) == prior["entry"]["arrays"], "saved arrays")
            return name, prior["entry"]
    started = time.monotonic()
    model = restore(ROOT, name, FIT)
    result, counts = evaluate(model, arm, PANEL, LABELS, spending(DEBIT), circulation(CIRCULATE))
    result["ids"] = PANEL["ids"]
    result["preference"] = PREFERENCE
    np.savez(data, **result)
    entry = dict(counts=counts, seconds=time.monotonic()-started, arrays=identity(result))
    dump(log, dict(sources=STAMP, entry=entry))
    print("delivered", name, entry["seconds"], counts["on"]["gap"], flush=True)
    return name, entry


def run(root, stage, debit, circulate, workers=5):
    global PANEL, ROOT, STAGE, LABELS, DEBIT, CIRCULATE, STATS, DESIGN, FIT, STAMP, PREFERENCE
    from filtered_data import history
    from filtered_market import mix
    torch.set_num_threads(1)
    ROOT, STAGE, DEBIT, CIRCULATE = root, stage, debit, circulate
    FIT = saved()
    STATS, DESIGN = FIT["stats"], FIT["design"]
    STAMP = sources(stage)
    PANEL = load(root, stage)
    LABELS = associations(PANEL)
    PREFERENCE = mix(history(PANEL["x"], DESIGN["cuts"])).mean(1)
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as pool:
        table = dict(pool.map(run_one, tasks()))
    require(sources(stage) == STAMP and len(table) == 54, "program identity")
    return dict(stage=stage, n=len(LABELS), debit=ELF, circulate=RECEIVER, sources=STAMP, names=list(NAMES),
                workers=workers, results=table)


if __name__ == "__main__":
    os.umask(0o077)
    part, debit, rotate = sys.argv[1:]
    require(part in ("dev", "test"), "stage")
    result = run(Path(os.environ["GRID_ROOT"]), part, Path(debit), Path(rotate))
    dump(Path(f"exchange-{part}-live.json"), result)
