"""Compare the Python full-prefix and upstream incremental implementations."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

import numpy as np
from tiny_story import Network, PINS, Tokens, checked

GREEDY = "beeb5cb46785efee81a8545300b31e396b595e5ce6f3b77db201545501981d14"
PROBES = ("", "A girl drew the moon on a paper bag.", "Check flight. Action:",
          "Name: Jo\nCheck price: $21.75", "Cell #4 → α, 来源 2；开。", " blue red" * 30)
ROW = np.dtype([("token", "<i4"), ("key", "<f4", (172,)), ("logit", "<f4", (512,))])


def build(root, tmp):
    if sys.byteorder != "little":
        raise ValueError("requires little endian")
    for name in PINS:
        (tmp/name).write_bytes(checked(root, name))
    (tmp/"check.c").write_bytes(Path(__file__).with_name("tiny_reference.c").read_bytes())
    run(["cc", "-std=gnu11", "-O2", "-ffp-contract=off", "check.c", "-lm", "-o", "check"],
        cwd=tmp, check=True)


def ref(tmp, text, delta):
    if delta.shape != (172, 64) or len(text.encode()) > 508:
        raise ValueError("probe size")
    b = run(["./check", "stories260K.bin", "tok512.bin", text], cwd=tmp, check=True,
            input=delta.astype("<f4").tobytes(), capture_output=True).stdout
    return np.frombuffer(b, ROW)


def compare(m, t, tmp, text, delta):
    external = ref(tmp, text, delta)
    ids = external["token"].tolist()
    if text and t.encode(text) != ids:
        raise ValueError("tokenization")
    key, h = m.forward(ids, delta)
    z = m.logits(h)
    predicted = z.argmax(axis=1)
    if not np.array_equal(predicted, external["logit"].argmax(axis=1)):
        raise ValueError("prediction mismatch")
    errs = [np.max(np.abs(key-external["key"])), np.max(np.abs(z-external["logit"]))]
    if not all(v < 0.001 for v in errs):
        raise ValueError(("out of tolerance", errs))
    if not text:
        if ids != [1]+predicted[:-1].tolist() or len(ids) != 200:
            raise ValueError("greedy chain")
        stream = b"".join(t.piece(int(k)) for k in predicted).removeprefix(b" ")
        if sha256(stream).hexdigest() != GREEDY:
            raise ValueError("upstream 200-step test")
    return {"tokens": len(ids), "max_absolute": dict(zip(("key", "logit"), errs))}


def main(root):
    m, t = Network(root), Tokens(root)
    delta = 0.002*np.sin(np.arange(172)[:, None])*np.cos(np.arange(64)[None])
    out = dict(pins=PINS, parameters=m.parameters, expected_greedy_sha256=GREEDY)
    with TemporaryDirectory() as temp:
        tmp = Path(temp)
        build(root, tmp)
        out["original"] = [compare(m, t, tmp, s, np.zeros_like(delta)) for s in PROBES]
        out["rank_one"] = [compare(m, t, tmp, s, delta) for s in PROBES[1:]]
    out["positions"] = sum(v["tokens"] for tag in ("original", "rank_one") for v in out[tag])
    print(json.dumps(out, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
