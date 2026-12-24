"""Build a 420-scalar affine edit using the already stored class statistic only.

The source is an identity adapter on twenty logits with a final constant
coordinate. No training examples or features are required for export.
"""

import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np
import torch
from score_edit import edit

HERE = Path(__file__).resolve().parent
KEY = "score.weight"


def digest(b):
    return sha256(b).hexdigest()


def encode(matrix):
    if matrix.shape != (20, 21) or not np.isfinite(matrix).all():
        raise ValueError("expected a finite affine head")
    body = matrix.astype("<f4").tobytes()
    head = json.dumps(
        {KEY: dict(dtype="F32", shape=[20, 21], data_offsets=[0, len(body)])}, separators=(",", ":")
    ).encode("ascii")
    head += b" " * (-len(head) % 8)
    return struct.pack("<Q", len(head)) + head + body


def weights():
    row = json.loads((HERE / "score_results.json").read_bytes())[0]
    assert row["seed"] == 11 and row["standard"]["r"] == 0.005
    packet = torch.tensor(row["standard"]["packet"], dtype=torch.float32)
    e = edit(packet)
    initial = np.eye(20, 21, dtype="<f4")
    result = torch.cat([e.transform.T, e.offset[:, None]], 1).float().numpy().astype("<f4")
    return initial, result


def patch():
    src, dst = weights()
    source = encode(src)
    target = encode(dst)
    edits = []
    for i, (a, b) in enumerate(zip(src.reshape(-1), dst.reshape(-1), strict=True)):
        a, b = struct.pack("<f", a).hex(), struct.pack("<f", b).hex()
        if a != b:
            edits.append(dict(index=i, expected_hex=a, replacement_hex=b))
    assert len(edits) <= 1024
    return dict(
        tensor_name=KEY,
        expected_sha256=digest(source),
        target=digest(target),
        source=base64.b64encode(source).decode("ascii"),
        edits=edits,
    )


def sequential(x, M):
    x = np.asarray(x, dtype="<f4")
    if x.ndim != 2 or x.shape[1] != 21 or M.shape != (20, 21):
        raise ValueError("wrong matrix dimensions")
    out = np.zeros((len(x), 20), dtype="<f4")
    for i in range(21):
        out += x[:, i : i + 1] * M[None, :, i]
    return out


@torch.no_grad()
def test_rows(root, output):
    import chart_device as m
    from listener import load_network, load_front
    from auditory_clock import collect
    from progress_clock import counts, convert
    import h5py, zipfile, io
    from shd_bins import download

    torch.set_num_threads(1)
    portable = load_network("ridge")
    clock, c, s = load_front()
    inputs = counts(collect(root, "test"))
    a = (torch.from_numpy(convert(inputs, clock)[0]).float().log1p() - c) / s
    file = download(root, "test")
    with zipfile.ZipFile(file) as f:
        with h5py.File(io.BytesIO(f.read(file.stem)), "r") as samples:
            y = np.array(samples["labels"], dtype=int)
    net = m.Learnable(70).float()
    net.head = torch.nn.Linear(192, 20)
    for k, v in net.named_parameters():
        v.copy_(portable.get_parameter(k))
    scores = torch.cat([net(b) for b in a.split(256)]).numpy()
    x = np.column_stack([scores, np.ones(len(scores), dtype="<f4")])
    source, target = weights()
    output.mkdir(parents=True, exist_ok=True)

    def info(rows):
        pred = rows.argmax(1)
        return dict(
            scores=digest(rows.tobytes()),
            pred=digest(pred.astype("u1").tobytes()),
            correct=int((pred == y).sum()),
        )

    src = sequential(x, source)
    dst = sequential(x, target)
    assert np.array_equal(src, scores)
    claims = json.loads((HERE / "score_results.json").read_bytes())[0]["standard"]["predictions"]
    assert info(src)["pred"] == claims["ridge"]["pred"]
    description = dict(
        n=len(y),
        x=digest(x.tobytes()),
        old=info(src),
        new=info(dst),
        ref=claims["f32"]["pred"],
        parts=[],
    )
    for j, start in enumerate(range(0, len(y), 64)):
        X = x[start : start + 64]
        B = dst[start : start + 64]
        for prefix, values in (("x", X), ("y", B)):
            (output / f"{prefix}{j}").write_text(
                base64.b64encode(values.tobytes()).decode("ascii") + "\n"
            )
        description["parts"].append(
            dict(count=len(X), x=digest(X.tobytes()), y=digest(B.tobytes()))
        )
    return description


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--test", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if bool(a.test) != bool(a.out):
        p.error("specify --test and --out together")
    print(
        json.dumps(
            test_rows(a.test, a.out) if a.test else patch(), allow_nan=False, separators=(",", ":")
        )
    )
