"""Bind live HIA initial states to a fresh process, file readback, and blind reorder replay."""

import argparse
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

import assessment as ae
import compare_memory as base
import media
import numpy as np
import packet as p
import recursive_value as rv
import state_mux as mux
import test_corpus as ext
import torch
import training_ieo as tr
from build_inputs import labels
from quantize_ieo import FILES, target
from train_coverage import frozen_context
from train_rate import open_tables

import compile_state as native
import receive

HERE = Path(__file__).resolve().parent
EXPECTED = HERE.parent / "mux_v1.json"
IMAGE = HERE / "native_v1.json"


def snapshot(path, model, plans):
    arrays = {"fixed": plans["P", 384].fixed}
    for k in ("P", "G"):
        book = plans[k, 384]
        for name in ("basis", "index", "widths", "clip"):
            arrays[k + "_" + name] = getattr(book, name)
    for name, v in model.state_dict().items():
        if not name.startswith("encode."):
            arrays["w_" + name] = v.detach().numpy()
    with path.open("xb") as f:
        np.savez(f, **arrays)
    return native.sha(path)


def banks(plans, pictures):
    codes, costs, which = mux.encode_images(plans, pictures)
    imgs = [pictures] + [
        mux.images(plans, np.full(len(pictures), k, dtype="u1"), codes[:, k])
        for k in range(4)
    ]
    prefix = np.stack(imgs, axis=1).reshape(len(pictures), 15360)
    return (
        prefix,
        codes,
        which,
        hashlib.sha256(costs.astype("<u4").tobytes()).hexdigest(),
    )


@torch.inference_mode()
def transmit(fn, model, x, views):
    buffer, codes, which, _ = views
    n = len(buffer)
    if len(x) != 2 * n:
        raise ValueError("two questions")
    wire = []
    runtime = 0
    for begin in range(0, len(x), 96):
        pos = np.arange(begin, min(len(x), begin + 96))
        rows = pos % n
        b = p.start(model, x[pos])
        header = (
            np.rint((b - p.LOW) * (mux.TOP.astype(float) / p.SPAN))
            .astype("<u2", order="C")
            .view("u1")
        )
        expected = mux.write(b, which[rows], codes[rows, which[rows]])
        for j, i in enumerate(rows):
            body = buffer[i].tobytes() + header[j].tobytes() + codes[i].tobytes()
            start = time.perf_counter_ns()
            status, raw = native.invoke(fn, body)
            runtime += time.perf_counter_ns() - start
            if status or raw != expected[j]:
                raise ArithmeticError("wrong native state")
            wire.append(raw)
    return wire, runtime


def consume(path, checksum, wire, order, batch):
    binary = b"".join(wire[int(i)] for i in order)
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            str(HERE / "receive.py"),
            str(path),
            checksum,
            str(batch),
        ],
        input=binary,
        stdout=subprocess.PIPE,
        check=True,
    )
    stream = io.BytesIO(result.stdout)
    pieces = [None] * len(wire)
    for idx in order:
        sizes = struct.unpack("<4I", stream.read(16))
        if min(sizes) <= 0 or max(sizes) > 65536 or pieces[idx] is not None:
            raise ValueError("frame")
        payload = tuple(stream.read(n) for n in sizes)
        if tuple(map(len, payload)) != sizes:
            raise ValueError("short read")
        pieces[idx] = payload
    if stream.read(1):
        raise ValueError("extra data")
    return pieces


def grade(raw, parts, law, draw):
    n = len(raw["actor"])
    y = labels(raw)
    quality = np.full((2 * n, 5), np.nan)
    digest = hashlib.sha256()
    sizes = np.zeros(4, dtype=np.int64)
    unique = set()
    for first in range(0, len(parts), 96):
        pos = np.arange(first, min(first + 96, len(parts)))
        decoded = []
        for i in pos:
            v = parts[i]
            digest.update(receive.frame(v))
            sizes += np.asarray(list(map(len, v)))
            unique.add(v[0])
            decoded.append(FILES.decode(v))
        out = media.Outputs(
            *(
                np.concatenate([getattr(z, f) for z in decoded])
                for f in ("script", "audio", "video", "image")
            ),
            np.empty(0),
            np.empty(0),
        )
        quality[pos] = np.column_stack(
            (media.scores(out, target(raw, pos % n, y[pos])), out.script)
        )
    _, metrics = ext.measure(law, y, quality, draw)
    return {
        "bytes": sizes.tolist(),
        "sentences": len(unique),
        "file_stream": digest.hexdigest(),
        "metrics": metrics,
    }


def run(repo, root, rav, books, library, folder):
    image = json.loads(IMAGE.read_text())
    if image["artifact"]["source"] != native.sha(HERE / "state.hia") or image[
        "program"
    ] != native.sha(Path(native.__file__)):
        raise ValueError("wrong native source")
    fn = native.load(library, image["artifact"]["library"])
    if native.exercise(fn) != image["checks"]:
        raise ArithmeticError("qualification changed")
    index, parent, const, *_ = frozen_context(repo, root)
    _, plans = open_tables(books)
    expected = json.loads(EXPECTED.read_text())
    models = {}
    records = {}
    folder.mkdir(mode=0o700)
    for seed in tr.SEEDS:
        model = base.check_parent(root, parent, str(seed) + "AHE")
        path = folder / f"decoder{seed}.npz"
        checksum = snapshot(path, model, plans)
        models[seed] = model, path, checksum
        records[str(seed)] = {
            "state": tr.stamp(model),
            "bytes": path.stat().st_size,
            "decoder": checksum,
        }
    studies = {}
    for name, raw, n in base.sources(root, index, rav):
        ref = expected["panels"][name]
        x = ext.design(raw, const)
        views = banks(plans, raw["frames"][:, 11])
        if views[3] != ref["info"]["cost_sha"]:
            raise ValueError("wrong candidates")
        law = rv.history(raw, parent["cut"])
        draw = ae.draws(n)
        rows = {}
        for seed, (model, path, checksum) in models.items():
            wire, runtime = transmit(fn, model, x, views)
            stamp = hashlib.sha256(b"".join(wire)).hexdigest()
            tag = str(seed) + "mux"
            if stamp != ref["wire"][tag]:
                raise ArithmeticError("wrong packet stream")
            print("sent", name, seed, len(wire), flush=True)
            data = consume(path, checksum, wire, np.arange(len(wire)), 96)
            chaos = np.random.default_rng(117 + seed).permutation(len(wire))
            repeat = consume(path, checksum, wire, chaos, 31)
            if repeat != data:
                raise ArithmeticError("file change after restart or input reordering")
            del repeat
            score = grade(raw, data, law, draw)
            del data
            for key, value in score["metrics"].items():
                np.testing.assert_allclose(
                    value, ref["metrics"][tag][key], rtol=0, atol=1e-13
                )
            rows[tag] = {
                **score,
                "requests": len(wire),
                "native_ns": runtime,
                "wire": stamp,
                "identical_after_shuffle": True,
            }
            print("checked", name, seed, score["metrics"]["J"], flush=True)
        studies[name] = rows
    return {
        "expected": native.sha(EXPECTED),
        "native": native.sha(IMAGE),
        "versions": {
            f.name: native.sha(f) for f in (Path(__file__), Path(receive.__file__))
        },
        "decoders": records,
        "panels": studies,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repo", "root", "rav", "books", "library", "folder"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    report = run(args.repo, args.root, args.rav, args.books, args.library, args.folder)
    with (HERE / "deliveries_v1.json").open("x") as f:
        print(json.dumps(report, allow_nan=False, sort_keys=True, indent=2), file=f)
