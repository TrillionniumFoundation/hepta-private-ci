"""Check one draw per request against its realized transmission, files and independent ledger."""

import argparse
import hashlib
import io
import json
import os
import struct
from collections import defaultdict
from pathlib import Path

import assessment as ae
import compile_state as state
import deliver_state as first
import empirical as e
import material_dynamic as md
import media
import numpy as np
import recursive_value as rv
import reservation as pr
import scoring
import select_portfolio as sel
import sender
import torch
import training_ieo as tr
from build_inputs import labels
from quantize_ieo import FILES, target
from train_coverage import frozen_context
from train_rate import open_tables

import carry
import fund_native as funds
import pace
import prepare_live as pre
import receive_live as receiver
import schedule6 as sch
import transmit_live as tx

HERE = Path(__file__).resolve().parent


def source(stage):
    ref = HERE.parent / f"delivered_{stage}_v1.json"
    files = [
        ref,
        sel.LOCK,
        pre.LOCK,
        sch.NATIVE,
        funds.REC,
        first.IMAGE,
        HERE / "PLAN_ZH.md",
        Path(__file__),
        HERE / "carry_v1.json",
    ]
    files.extend(Path(m.__file__) for m in (tx, receiver, pace, sender, carry))
    return {p.name: e.digest(p) for p in files}


def files(blob, raw, y, order):
    stream = io.BytesIO(blob)
    sizes = np.zeros(4, dtype=np.int64)
    grades = np.empty((len(y), 4))
    for begin in range(0, len(order), 96):
        idx = order[begin : begin + 96]
        part = []
        for _ in idx:
            n = struct.unpack("<4I", stream.read(16))
            buf = tuple(stream.read(i) for i in n)
            if tuple(map(len, buf)) != n:
                raise ArithmeticError("short delivery")
            sizes += n
            part.append(FILES.decode(buf))
        content = media.Outputs(
            *(
                np.concatenate([getattr(q, f) for q in part])
                for f in ("script", "audio", "video", "image")
            ),
            np.empty(0),
            np.empty(0),
        )
        grades[idx] = media.scores(
            content, target(raw, idx % len(raw["actor"]), y[idx])
        )
    if stream.read():
        raise ArithmeticError("trailing data")
    return grades, sizes.tolist()


def settle(
    law, bank, items, ids, order, failures, wire=None, terminal=None, grades=None
):
    groups = defaultdict(list)
    values = np.zeros((len(order), len(scoring.FIELDS)))
    for i, (pos, idx) in enumerate(zip(order, ids, strict=True)):
        plan = items[law.b[pos]][idx][0]
        events = pr.trace(plan, int(law.z[pos]))
        stop = next(
            (j for j in range(len(events) - 1) if failures[i, j]), len(events) - 1
        )
        event = events[stop]
        if wire is not None and (
            len(wire[i]) != event.sent
            or terminal[i]
            != (
                event.j,
                event.failed,
                event.bits,
            )
        ):
            raise ArithmeticError("realization differs")
        groups[plan, event].append(pos)
    for (plan, event), positions in groups.items():
        values[positions] = scoring.outcome(bank[positions], plan, event, 1024)
    if grades is not None:
        np.testing.assert_array_equal(grades, values[:, 9:13])
    _, summary = scoring.summary(law, values, ae.draws(len(np.unique(law.actor)))[:8])
    extra = np.cumsum(values[order, 3] - 73)
    summary.update(
        {
            "reserved_total": int(values[:, 4].sum()),
            "sent_total": int(values[:, 3].sum()),
            "failure_count": int(values[:, 8].sum()),
            "prepaid": int(values[:, 6].sum()),
            "sent_peak": int(max(0, extra.max())),
        }
    )
    return summary


def run(repo, root, books, folder, rav, directory, native, stage, seed):
    check = source(stage)
    index, parent, const, _, meta, _ = frozen_context(repo, root)
    _, plans = open_tables(books)
    raw, _ = md.roster(index, root, rav, stage)
    draws, outages, iid = pace.material(seed, stage, 2 * len(raw["actor"]))
    roots = tx.observed_roots(raw, draws, parent["cut"])
    fn, headers = sch.opened(directory / "six.so")
    pack = state.load(
        native, json.loads(first.IMAGE.read_text())["artifact"]["library"]
    )
    doc = sel.verified()["models"]
    previous = json.loads((HERE.parent / f"delivered_{stage}_v1.json").read_text())
    records = {}
    for name in pre.KEYS:
        if int(name[:-2]) != seed:
            continue
        model, receipt = sel.get_model(seed, name[-2:], parent, meta, root, folder)
        if doc[name]["fit"] != receipt:
            raise ValueError("different model")
        rows = sch.rows(doc[name])
        table = sch.encode(rows)
        if hashlib.sha256(table).hexdigest() != headers[name]:
            raise ValueError("different dispatcher")
        routes, budget, restart = pace.dispatch(
            directory, name, rows, roots, table, fn, iid, seed, stage
        )
        wires, terminal, payload = tx.run(
            raw,
            model,
            const,
            parent["cut"],
            plans,
            fn,
            pack,
            table,
            routes["zero"],
            draws,
            outages,
            directory,
            name,
        )
        y = labels(raw)
        grades, sizes = files(payload, raw, y, draws)
        # Full evidence and labels are used only by the following assessment.
        law = rv.history(raw, parent["cut"])
        np.testing.assert_array_equal(roots, law.b[draws])
        views = md.captures(raw, const, plans)
        bank, scripts, streams = md.table(model, "E", raw, const, plans, views, y)
        stamp = {
            "streams": streams,
            "grades": hashlib.sha256(bank.tobytes() + scripts.tobytes()).hexdigest(),
        }
        if stamp != previous["materials"][name]["E"]:
            raise ArithmeticError("evaluation input drift")
        measures = {}
        for setting, ids in routes.items():
            checkfiles = (wires, terminal, grades) if setting == "zero" else ()
            item = settle(law, bank, rows, ids, draws, outages, *checkfiles)
            if item["reserved_total"] != 73 * len(y) - sum(budget[setting]["residual"]):
                raise ArithmeticError("reservation trace")
            measures[setting] = item
        if measures["zero"]["sent_peak"] or measures["zero"]["sent_total"] != sum(
            map(len, wires)
        ):
            raise ArithmeticError("physical transmission")
        records[name] = {
            "funding": budget,
            "realized": measures,
            "restart": restart,
            "sizes": sizes,
            "wire": hashlib.sha256(b"".join(wires)).hexdigest(),
            "media": hashlib.sha256(payload).hexdigest(),
        }
        print(
            stage,
            name,
            len(y),
            measures["zero"]["sent_total"],
            sum(sizes),
            budget["iid"]["prefix"],
            flush=True,
        )
        del payload
    if source(stage) != check or len(records) != 3:
        raise ValueError("partial or changed inputs")
    return {
        "versions": check,
        "requests": len(y),
        "seed": seed,
        "stage": stage,
        "records": records,
        "draws": hashlib.sha256(
            draws.tobytes() + outages.tobytes() + iid.tobytes()
        ).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("repo", "root", "books", "folder", "rav", "directory", "native"):
        parser.add_argument(k, type=Path)
    parser.add_argument("stage", choices=("ieo", "rav"))
    parser.add_argument("seed", type=int, choices=tr.SEEDS)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    os.umask(0o077)
    result = run(**vars(args))
    with (HERE / f"real_{args.stage}_{args.seed}_v1.json").open("x") as f:
        f.write(tr.dumps(result))
