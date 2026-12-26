"""Deliver every nonzero failure and success branch after charging its actual attempts."""

import argparse
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import assessment as ae
import causal_wire as cw
import compile_state as state
import deliver_state as first
import empirical as emp
import freeze
import material_dynamic as md
import media
import numpy as np
import recursive_value as rv
import reservation as pr
import reserve_policy as rp
import scoring
import state_mux as mux
import torch
from boundary import LOW, SPAN
from build_inputs import labels
from quantize_ieo import FILES, target
from train_coverage import frozen_context
from train_rate import open_tables

import dispatcher as dp
import receiver

HERE = Path(__file__).resolve().parent
REF = Path(freeze.__file__).with_name("live_value_v1.json")


def packet_list(fn, plans, b, pictures):
    if pictures is None:
        return cw.send(b, "Z", 0)
    headers = np.rint((b - LOW) * (mux.TOP.astype(float) / SPAN)).astype(
        "<u2", order="C"
    )
    buffer, code, which, _ = first.banks(plans, pictures)
    ref = mux.write(b, which, code[np.arange(len(b)), which])
    result = []
    for i, words in enumerate(headers):
        raw = buffer[i].tobytes() + words.tobytes() + code[i].tobytes()
        status, data = state.invoke(fn, raw)
        if status or data != ref[i]:
            raise ArithmeticError("native state")
        result.append(data)
    return tuple(result)


def make_batch(raw, idx, model, const, cut, plans, fn, native, table):
    n = len(raw["actor"])
    rows = idx % n
    wav = raw["wav"][rows, :12].copy()
    frames = raw["frames"][rows, :12].copy()
    prompts = idx // n
    roots = prompts * 2 + (rv.movement(frames) >= cut[0])
    draw = [(int(i) * 2654435761 + 42) % (1 << 32) for i in idx]
    slots = [0] * len(idx)

    def lookup(i):
        return dp.decode(dp.call(fn, table, int(roots[i]), draw[i], slots[i]))

    entries = [lookup(i) for i in range(len(idx))]
    x = cw.observed(const, wav, frames, prompts)
    b = cw.boundary(model, x, 0)
    wire = [
        bytes([64 * int(g) + j]) for g, (j, _, _) in zip(roots, entries, strict=True)
    ]
    for mode in ("E", "L"):
        sub = [i for i, (_, m, _) in enumerate(entries) if m == mode]
        if sub:
            parts = packet_list(
                native, plans, b[sub], frames[sub, 11] if mode == "E" else None
            )
            for i, data in zip(sub, parts, strict=True):
                wire[i] += data
    alive = [64] * len(idx)
    paid = [0] * len(idx)
    bits = [0] * len(idx)
    records = []
    for _ in range(3):
        jobs = {}
        for i in range(len(idx)):
            if not alive[i]:
                continue
            j, mode, cmd = lookup(i)
            if (j, mode) != entries[i][:2]:
                raise ArithmeticError("switched model")
            if cmd < 99:
                if pr.MENU[cmd].cost - paid[i] != sum(
                    v != 0 for v in pr.MENU[cmd].source
                ):
                    raise ArithmeticError("wrong grant charges")
                records.append(
                    (
                        int(idx[i]),
                        pr.Outcome(alive[i], cmd, 0, bits[i], len(wire[i])),
                        wire[i],
                    )
                )
                alive[i] = 0
                continue
            g = 1 + (cmd - 200) // 2
            read = bool(cmd & 1)
            if g not in (1, 2) or paid[i] + 2 * g > 8:
                raise ArithmeticError("invalid debit")
            # Debit, then stage the failed delivery before any read of this new block.
            paid[i] += 2 * g
            loss = alive[i] // 8
            pos = slots[i]
            slots[i] = 4 * pos + 1
            backup = lookup(i)[2]
            if backup >= 99 or pr.MENU[backup].cost + 2 * g > 8:
                raise ArithmeticError("no legal fallback")
            records.append(
                (
                    int(idx[i]),
                    pr.Outcome(loss, backup, g, bits[i], len(wire[i]) + 1),
                    wire[i] + bytes(1),
                )
            )
            alive[i] -= loss
            jobs.setdefault((mode, g, read), []).append((i, pos))
        # Only success branches reach these reads.
        for (mode, g, read), group in jobs.items():
            loc = np.array([x[0] for x in group])
            block = raw["wav" if g == 1 else "frames"][rows[loc], 12:16]
            msg = np.ones(len(loc), dtype="u1")
            if read:
                signal = (
                    rv.novelty(wav[loc, 8:12], block)
                    if g == 1
                    else rv.displacement(frames[loc, 11], block)
                )
                msg = 2 + (signal >= cut[g]).astype("u1")
            z = cw.boundary(model, cw.new_input(const, g, block), g)
            chunks = packet_list(
                native, plans, z, block[:, 3] if cw.still(mode, g) else None
            )
            for (i, pos), ack, data in zip(group, msg, chunks, strict=True):
                bits[i] += int(read)
                slots[i] = 4 * pos + 1 + int(ack)
                wire[i] += bytes([int(ack)]) + data
    if any(alive):
        raise ArithmeticError("nonterminating plan")
    return records


def execute(library, snapshot, name, table, wire):
    args = [
        sys.executable,
        "-B",
        str(HERE / "receiver.py"),
        str(library),
        str(snapshot),
        name,
        table.hex(),
        "96",
    ]
    return subprocess.run(args, input=wire, check=True, stdout=subprocess.PIPE).stdout


def assess(data, records, raw, law, bank, chosen, seed, expected):
    n = len(raw["actor"])
    y = labels(raw)
    total = np.zeros((2 * n, len(scoring.FIELDS)))
    seen = [[] for _ in range(2 * n)]
    payload = io.BytesIO(data)
    lengths = np.zeros(4, dtype=np.int64)
    routes = {}
    for first_idx in range(0, len(records), 96):
        batch = records[first_idx : first_idx + 96]
        decoded = []
        pos = []
        for row, event, wire in batch:
            choice = chosen[int(law.b[row])]
            if len(choice) != 1:
                raise ValueError("requires one installed 99-byte option")
            plan = choice[0][0]
            seen[row].append(event)
            if len(wire) != event.sent or event.sent > pr.valid("joint", plan):
                raise ArithmeticError("wire extent")
            sizes = struct.unpack("<4I", payload.read(16))
            files = tuple(payload.read(s) for s in sizes)
            if tuple(map(len, files)) != sizes:
                raise ArithmeticError("short payload")
            lengths += sizes
            decoded.append(FILES.decode(files))
            pos.append(row)
            key = f"{event.j}/{event.failed}/{event.bits}"
            routes[key] = routes.get(key, 0) + 1
        actual = media.Outputs(
            *(
                np.concatenate([getattr(item, f) for item in decoded])
                for f in ("script", "audio", "video", "image")
            ),
            np.empty(0),
            np.empty(0),
        )
        pos = np.asarray(pos)
        got = media.scores(actual, target(raw, pos % n, y[pos]))
        for j, (row, event, _) in enumerate(batch):
            plan = chosen[int(law.b[row])][0][0]
            quality = bank[str(seed) + plan[0] + "HE"][row : row + 1]
            value = scoring.outcome(quality, plan, event, 1024)[0]
            if not np.array_equal(got[j], value[9:13]):
                raise ArithmeticError(
                    ("file mismatch", row, event, got[j], value[9:13])
                )
            total[row] += value * (event.prob / 64)
    for i, events in enumerate(seen):
        plan = chosen[int(law.b[i])][0][0]
        if tuple(events) != pr.trace(plan, int(law.z[i]), 1):
            raise ArithmeticError(("path", i, events))
    if payload.read(1):
        raise ArithmeticError("appended data")
    _, metrics = scoring.summary(law, total, ae.draws(len(np.unique(law.actor))))
    for k, v in metrics.items():
        if abs(v - expected[k]) > 1e-13:
            raise ArithmeticError(("disagreement", k, v, expected[k]))
    return {
        "requests": len(y),
        "paths": len(records),
        "histories": routes,
        "sizes": lengths.tolist(),
        "media": hashlib.sha256(data).hexdigest(),
        "metrics": metrics,
    }


def launch(args):
    index, parent, const, *_ = frozen_context(args.repo, args.root)
    _, plans = open_tables(args.books)
    receiver.frozen_template(np.asarray(const.template, dtype="<f8").tobytes(), plans)
    key = json.loads(first.IMAGE.read_text())["artifact"]["library"]
    native = state.load(args.selector, key)
    fn, hashes = dp.opened(args.library)
    policy = freeze.verified()["records"]
    tables = dict(dp.distributions(rp.verify_lock()["records"], policy))
    ref = json.loads(REF.read_text())
    case = ref["results"][args.stage]
    raw, _ = md.roster(index, args.root, args.rav, args.stage)
    law, bank, stamp = scoring.inputs(
        index, args.root, args.rav, args.stage, args.folder, parent["cut"]
    )
    if stamp != case["materials"]:
        raise ValueError("wrong moments")
    checks = {}
    for seed in emp.SEEDS:
        model = md.load_checkpoint(args.root, parent, str(seed) + "AHE")
        for arm in ("joint", "naive"):
            key = seed, 1024, arm, 99
            name = "-".join(map(str, key))
            chosen = tables[key]
            table = dp.encode(key, chosen)
            if hashlib.sha256(table).hexdigest() != hashes[name]:
                raise ValueError("wrong table")
            records = []
            size = len(law.b)
            for i in range(0, size, 96):
                rows = np.arange(i, min(size, i + 96))
                records.extend(
                    make_batch(
                        raw, rows, model, const, parent["cut"], plans, fn, native, table
                    )
                )
            wire = b"".join(t[2] for t in records)
            print("transmit", name, len(records), len(wire), flush=True)
            result = execute(
                args.library, args.snapshots / f"decoder{seed}.npz", name, table, wire
            )
            expected = case["panels"]["1024"]["individual"][f"{seed}{arm}99"]
            checks[name] = assess(
                result, records, raw, law, bank, chosen, seed, expected
            )
            checks[name].update(
                wire=hashlib.sha256(wire).hexdigest(), wire_bytes=len(wire)
            )
            del result
            print("verified", name, checks[name]["metrics"]["J"], flush=True)
    return {
        "stage": args.stage,
        "policies": checks,
        "inputs": {
            p.name: emp.digest(p)
            for p in (
                Path(__file__),
                Path(receiver.__file__),
                first.IMAGE,
                dp.NATIVE,
                REF,
                receiver.PRIOR,
                receiver.REFERENCE,
            )
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in (
        "repo",
        "root",
        "rav",
        "folder",
        "books",
        "library",
        "selector",
        "snapshots",
    ):
        parser.add_argument(label, type=Path)
    parser.add_argument("stage", choices=("ieo", "rav"))
    args = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    output = launch(args)
    with (HERE / f"wire_{args.stage}_v1.json").open("x") as f:
        print(json.dumps(output, sort_keys=True, allow_nan=False, indent=2), file=f)
