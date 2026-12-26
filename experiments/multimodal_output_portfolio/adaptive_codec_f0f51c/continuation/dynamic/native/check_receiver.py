"""Check every strict prefix, reject incompatible messages, and verify both image means."""

import argparse
import io
import json
from pathlib import Path

import freeze
import receive as single
import reserve_policy

import dispatcher as dp
import receiver as rx


def rejected(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return 1
    raise AssertionError("unexpected success")


def trials(mode, tree, packet=b"", path=(), controls=()):
    if len(tree) == 1:
        yield packet, path, controls, tree[0]
        return
    g, read, failure, *kids = tree
    pos = len(packet)
    controls = (*controls, (pos, read))
    yield packet + b"\x00", path, controls, failure
    n = 64 if mode == "L" and g == 2 else 16
    for j, kid in enumerate(kids):
        msg = (2 + j) if read else 1
        yield from trials(
            mode, kid, packet + bytes([msg]) + bytes(n), (*path, g), controls
        )


def check(library, snapshots):
    fn, _ = dp.opened(library)
    spec = json.loads(dp.NATIVE.read_text())
    if dp.check(fn) != spec["check"]:
        raise AssertionError("dispatch receipt")
    count = {"valid": 0, "truncated": 0, "message": 0, "header": 0, "template": 0}
    primary = reserve_policy.verify_lock()["records"]
    frontier = freeze.verified()["records"]
    for key, rows in dp.distributions(primary, frontier):
        _, d, arm, c = key
        if d != 1024 or c != 99 or arm not in ("joint", "naive"):
            continue
        table = dp.encode(key, rows)
        for b, items in enumerate(rows):
            (((mode, tree), _),) = items
            for blob, path, controls, action in trials(
                mode, tree, bytes(64 if mode == "E" else 16)
            ):

                def parse(raw, header=b * 64, table=table):
                    data = io.BytesIO(raw)
                    value = rx.parse(data, fn, table, header)
                    if data.read():
                        raise AssertionError("trailing bytes")
                    return value

                returned = parse(blob)
                if returned[:3] != (mode, path, action):
                    raise AssertionError("wrong dispatch")
                count["valid"] += 1
                for i in range(len(blob)):
                    count["truncated"] += rejected(parse, blob[:i])
                for pos, read in controls:
                    for wrong in {1, 4, 255} if read else {2, 3, 4, 255}:
                        count["message"] += rejected(
                            parse, blob[:pos] + bytes([wrong]) + blob[pos + 1 :]
                        )
                for idx in range(1, 64):
                    count["header"] += rejected(parse, blob, b * 64 + idx)
    raw = (library.parent / "mean.f64").read_bytes()
    previous = json.loads(rx.PRIOR.read_text())
    for seed, item in previous["decoders"].items():
        _, plans = single.shared(
            snapshots / ("decoder" + seed + ".npz"), item["decoder"]
        )
        rx.frozen_template(raw, plans)
        for wrong in (
            raw[:-1],
            raw + b"1",
            bytes([raw[0] ^ 1]) + raw[1:],
            plans["P", 384].fixed.tobytes(),
        ):
            count["template"] += rejected(rx.frozen_template, wrong, plans)
        plans["G", 384].fixed.ravel()[0] += 1
        count["template"] += rejected(rx.frozen_template, raw, plans)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    parser.add_argument("snapshots", type=Path)
    print(check(**vars(parser.parse_args())))
