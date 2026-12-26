"""One realized request per turn. The receiver gets the address but never the random tape."""

import subprocess
import sys
from pathlib import Path

import causal_wire as cw
import dispatcher as dp
import numpy as np
import optimum as op
import recursive_value as rv
import reservation as pr
from sender import packet_list

import schedule6 as sch

HERE = Path(__file__).resolve().parent


def observed_roots(raw, order, cut):
    n = len(raw["actor"])
    b = (rv.movement(raw["frames"][:, :12]) >= cut[0]).astype(int)
    return (b[order % n] + 2 * (order // n)).tolist()


def batch(raw, model, const, cut, plans, fn, pack, table, ids, sequence, outages):
    size = len(raw["actor"])
    src = sequence % size
    cues = sequence // size
    wav = raw["wav"][src, :12]
    frames = raw["frames"][src, :12]
    roots = 2 * cues + (rv.movement(frames) >= cut[0])
    x = cw.observed(const, wav, frames, cues)
    b = cw.boundary(model, x, 0)
    initial = packet_list(pack, plans, b, frames[:, 11])
    wires = [
        bytes([64 * int(root) + idx]) + packet
        for root, idx, packet in zip(roots, ids, initial, strict=True)
    ]
    n = len(src)
    paid = [0] * n
    bits = [0] * n
    failed = [0] * n
    terminal = [None] * n
    slots = [0] * n
    for step in range(3):
        jobs = {}
        for i in range(n):
            if terminal[i] is not None:
                continue
            which, mode, cmd = sch.read(
                dp.call(fn, table, int(roots[i]), op.TICK + ids[i], slots[i])
            )
            if which != ids[i] or mode != "E":
                raise ValueError("uninstalled arm")
            if cmd < 99:
                action = pr.MENU[cmd]
                if (
                    paid[i] != 2 * (sum(action.path) + failed[i])
                    or paid[i] + sum(z != 0 for z in action.source) > 8
                ):
                    raise ArithmeticError("fee mismatch")
                terminal[i] = (cmd, failed[i], bits[i])
                continue
            if failed[i] or step >= 2 or not 200 <= cmd <= 203:
                raise ArithmeticError("late request")
            g = 1 + (cmd - 200) // 2
            paid[i] += 2 * g
            if paid[i] > 8:
                raise ArithmeticError("purchase budget")
            if outages[i, step]:
                failed[i] = g
                wires[i] += bytes(1)
                slots[i] = 4 * slots[i] + 1
            else:
                jobs.setdefault((g, cmd % 2), []).append(i)
        for (g, read), locations in jobs.items():
            idx = np.asarray(locations)
            block = raw["wav" if g == 1 else "frames"][src[idx], 12:16]
            msg = np.ones(len(idx), dtype="u1")
            if read:
                value = (
                    rv.novelty(wav[idx, 8:12], block)
                    if g == 1
                    else rv.displacement(frames[idx, 11], block)
                )
                msg = 2 + (value >= cut[g]).astype("u1")
            state = cw.boundary(model, cw.new_input(const, g, block), g)
            for i, fee, payload in zip(
                locations, msg, cw.send(state, "E", g), strict=True
            ):
                bits[i] += read
                slots[i] = 4 * slots[i] + 1 + int(fee)
                wires[i] += bytes([int(fee)]) + payload
    if None in terminal or any(len(b) > 99 for b in wires):
        raise ArithmeticError("incomplete transaction")
    return wires, terminal


def run(
    raw,
    model,
    const,
    cut,
    plans,
    fn,
    pack,
    table,
    ids,
    order,
    failures,
    directory,
    name,
):
    wires = []
    outcomes = []
    for start in range(0, len(order), 96):
        k = slice(start, start + 96)
        data, events = batch(
            raw,
            model,
            const,
            cut,
            plans,
            fn,
            pack,
            table,
            ids[k],
            order[k],
            failures[k],
        )
        wires.extend(data)
        outcomes.extend(events)
    cmd = [
        sys.executable,
        "-B",
        str(HERE / "receive_live.py"),
        str(directory),
        name,
        table.hex(),
    ]
    delivered = subprocess.run(
        cmd, input=b"".join(wires), stdout=subprocess.PIPE, check=True
    )
    return wires, outcomes, delivered.stdout
