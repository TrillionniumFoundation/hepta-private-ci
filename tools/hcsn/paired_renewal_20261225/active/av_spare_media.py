"""Acquire the unused XX speech clips with pinned upstream helpers."""

from hashlib import sha256
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json, sys, subprocess
import numpy as np

PINS = {
    "clips": "b1e7a71698b6f838587774f8455367bbf19b90291796787178dddfa3ebbdda2d",
    "media": "82f4673fd9266b9c9cd7128ea1f5f548192d99a576f10dc30494f848edd3ca5b",
}


def candidates(clips):
    prev = clips.assignments() + clips.additional()
    used = {(a, s, y) for _, a, s, y in prev}
    people = sorted({a for g, a, s, y in prev if g == "test"})
    assert len(people) == 27 and len(used) == 2064
    return [
        ("test" if s in clips.SCRIPTS else "transfer", a, s, y)
        for a in people
        for s in clips.SCRIPTS + ["MTI", "TIE", "WSI"]
        for y in clips.LABELS
        if (a, s, y) not in used
    ]


def setup(s):
    for k, d in PINS.items():
        assert sha256((s / "decoder" / (k + ".py")).read_bytes()).hexdigest() == d
    sys.path.insert(0, str(s / "decoder"))
    import clips, media

    assert (
        Path(clips.__file__).resolve().parent
        == Path(media.__file__).resolve().parent
        == (s / "decoder").resolve()
    )
    slots = candidates(clips)
    available = set(
        Path(f).name
        for f in subprocess.check_output(
            [
                "git",
                "-C",
                str(s / "crema"),
                "ls-tree",
                "-r",
                "--name-only",
                "HEAD",
                "VideoFlash",
            ]
        )
        .decode()
        .splitlines()
    )
    names = [f"{a}_{sc}_{y}_XX.flv" for g, a, sc, y in slots]
    lookup = {p: r for p, r in zip(names, slots, strict=True) if p in available}
    assert len(names) == len(set(names)) == 870 and len(lookup) == 856
    # Route only this process's pointer selection through the frozen enumerator.
    clips.assignments = lambda: list(lookup.values())
    return clips, media, names, slots, lookup


def run(s, mode):
    import os

    os.environ.update(CREMA=str(s / "crema"), AV_CACHE=str(s / "decoded"))
    clips, media, names, slots, lookup = setup(s)
    index = clips.pointers(s / "crema")
    assert list(lookup) == list(index)
    if mode == "fetch":
        return clips.acquire()
    assert mode == "decode"
    root = s / "decoded"
    text = media.text_features({sc for _, a, sc, y in slots})
    scratch = root / ("encoded-" + PINS["media"][:16])
    scratch.mkdir(exist_ok=True)

    def decode(name):
        if name not in lookup:
            return "absent"
        raw = root / "files" / name
        if not clips.verify(raw, index[name]):
            raise ValueError(name)
        dest = scratch / (index[name][0] + ".npz")
        if not dest.exists():
            try:
                a, i, m, length = media.decode(raw)
            except (subprocess.CalledProcessError, ArithmeticError) as exc:
                return type(exc).__name__
            np.savez(dest, a=a, s=i, m=m, length=length)
        with np.load(dest, allow_pickle=False) as r:
            return tuple(r[k] for k in ("a", "s", "m", "length"))

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(decode, names))
    missing = {n: r for n, r in zip(names, rows) if isinstance(r, str)}
    ids = [j for j, r in enumerate(rows) if not isinstance(r, str)]
    a, i, m, length = map(np.stack, zip(*(rows[j] for j in ids)))
    x = dict(
        audio=a.astype("f4"),
        still=i.astype("f4"),
        motion=m.astype("f4"),
        text=np.stack([text[slots[j][2]] for j in ids]).astype("f4"),
        length=length,
        position=np.array(ids, dtype="<i8"),
    )
    assert all(np.isfinite(z).all() for z in x.values())
    manifest = sha256(
        b"".join(
            n.encode() + b"\0" + bytes.fromhex(d) for n, (d, size) in index.items()
        )
    ).hexdigest()
    np.savez(root / "spare.npz", **x)
    result = dict(
        helpers=PINS,
        commit=clips.COMMIT,
        manifest=manifest,
        ffmpeg=subprocess.check_output(["ffmpeg", "-version"]).decode().splitlines()[0],
        slots=names,
        missing=missing,
        n=len(ids),
        bytes=sum(pair[1] for pair in index.values()),
        digests={k: sha256(z.tobytes()).hexdigest() for k, z in x.items()},
    )
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), sys.argv[2])
