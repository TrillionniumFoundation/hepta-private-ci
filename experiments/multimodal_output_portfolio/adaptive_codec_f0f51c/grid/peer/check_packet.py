"""Training-only round trips plus precision and wrong-file tests."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import roster_grid as rg

import grading as g
import motion
import packet
import receiver as r

HERE = Path(__file__).resolve().parent


def group(raw, mask, cue):
    return r.Visible(
        tuple(r.PROMPTS[k] for k in cue),
        raw["audio"][:, :4],
        raw["video"][:, :4],
        raw["audio"][:, 4:7] if mask & 1 else None,
        raw["video"][:, 4:7] if mask & 2 else None,
    )


def check(home, work, normalizer, gauge, expected):
    lock = json.loads(expected.read_text())
    norm = r.load(normalizer, lock["normalizer"])
    model = r.load(gauge, lock["gauge"])
    # Only the same four training batches used for the two-device decode check.
    groups = rg.c.selected(home, 3)
    sets = {"audio": [], "video": [], "labels": []}
    for j in (0, 3, 9, 15):
        with np.load(
            work / "speaker03" / f"batch{j:02d}.npz", allow_pickle=False
        ) as batch:
            if (
                not batch["good"].all()
                or batch["version"].item() != rg.x.code()
                or not np.array_equal(batch["crc"], [rec.CRC for rec in groups[j]])
            ):
                raise ValueError("training clips")
            sets["audio"].append(batch["wav"])
            sets["video"].append(batch["frames"])
            sets["labels"].append(np.tile(divmod(j, 4), (8, 1)))
    bank = {k: np.concatenate(v) for k, v in sets.items()}
    idx = np.arange(32)
    cue = np.arange(len(idx)) % 2
    sizes = np.zeros(4, np.int64)
    count = 0
    refused = 0
    h = hashlib.sha256()
    differences = []
    for mask in range(4):
        view = group(bank, mask, cue)
        output = r.forward(model, "H", norm, view)
        media = packet.render(view, output)
        result, lengths = packet.recover(cue, media)
        for x in (result.word, result.audio, result.frames):
            h.update(x.tobytes())
        sizes += lengths.sum(0)
        count += len(idx)
        bad = media.files(0, 0)
        for i in range(4):
            problem = list(bad)
            problem[i] = bad[(i + 1) % 4]
            try:
                packet.decode(0, problem)
            except (OSError, ValueError, EOFError, packet.wave.Error):
                refused += 1
            else:
                raise ValueError("accepted wrong file")
        try:
            packet.decode(1, bad)
        except ValueError:
            refused += 1
        else:
            raise ValueError("accepted wrong question")
        future = g.Future.from_bank(bank, idx, cue)
        actual = g.scores(result, future)
        # Use a second (frequency-first) reference for score reconstruction.
        q = np.array(
            [np.log1p(20 * packet.transform(a)[1]) for a in (result.audio, future.pcm)]
        )
        differences.append(
            float(abs(actual[:, 7] - np.mean((q[0] - q[1]) ** 2, axis=(1, 2))).max())
        )
        squared = np.mean(
            ((result.frames.astype(float) - future.rgb) / 255) ** 2, axis=(2, 3, 4)
        )
        differences.append(float(abs(squared[:, -1] - actual[:, 6]).max()))
        differences.append(float(abs(squared[:, :15].mean(1) - actual[:, 8]).max()))
        if not np.all((g.gross(actual) >= 0) & (g.gross(actual) <= 1)):
            raise ValueError("quality")
    if max(differences) > 1e-12:
        raise ArithmeticError("quality drift")
    return {
        "training_people": 1,
        "requests": count,
        "files": count * 4,
        "refused": refused,
        "bytes": sizes.tolist(),
        "raw_output": h.hexdigest(),
        "errors": max(differences),
        "source": {
            p.name: rg.sha(p)
            for p in (
                Path(__file__),
                Path(g.__file__),
                Path(r.__file__),
                Path(packet.__file__),
                Path(motion.__file__),
                expected,
            )
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for field in ("home", "work", "normalizer", "gauge", "expected"):
        p.add_argument(field, type=Path)
    print(json.dumps(check(**vars(p.parse_args())), sort_keys=True))
