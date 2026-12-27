"""Train the same three critics. Compare float, independent integer and native Neuron execution."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import distill as study
import numpy as np

S = 1 << 24


def require(ok):
    if not ok:
        raise ValueError("critic replay mismatch")


def pack(x):
    require(np.isfinite(x).all() and np.abs(x).max() <= 8)
    return np.rint(S*x).astype("<i8")


def choose(scores):
    zero = np.zeros_like(scores[..., :1])
    return np.concatenate([zero, scores], axis=-1).argmax(-1)


def evaluate(inp, actions):
    pp, weights, need = inp
    p = pp[:, None, :]/100
    values = study.emit_table(weights, need, 0).max(-1)
    for t, action in enumerate(actions, 1):
        emit = study.emit_table(weights, need, t).max(-1)
        q = study.ce(p, values[:, :, None], values[:, study.M[:, None] | study.BITS]) - study.FEE
        values = np.take_along_axis(np.concatenate([emit[..., None], q], axis=-1),
                                    action[..., None], axis=-1)[..., 0]
    return values[:, 0]


def run(exe, seed, net, shift):
    inp = study.instance(1024, seed+2+shift, shift)
    teacher, rows = study.solve(inp)
    x = np.stack([r[0] for r in rows])
    reference = study.predict(x, net)
    a, b, c, d = map(pack, net)
    features = pack(x)
    # Q48 accumulation fits i64 in both layers, including bias and all signed sums.
    hidden = np.maximum(0, features@a+b*S)//S
    require(hidden.max() <= 8*S)
    acc = hidden@c+d*S
    integer = np.sign(acc) * (np.abs(acc)//S)
    payload = b"".join(y.tobytes() for y in (a.T, b, c.T, d, features))
    r = subprocess.run([str(exe)], input=payload, check=True, capture_output=True, timeout=90)
    encoder, head = r.stderr.decode().strip().split()
    table = np.frombuffer(r.stdout, "<i8").reshape(*x.shape[:-1], 5)
    require(np.array_equal(table[..., :4], integer))
    actions = table[..., 4]
    require(np.array_equal(actions, choose(integer)))
    actual = evaluate(inp, actions)
    expected, _ = study.solve(inp, net)
    require(np.array_equal(expected, evaluate(inp, choose(reference))))
    require(np.all(actual <= teacher + 1e-12))
    return dict(seed=seed, split="wider" if shift else "iid", states=actions.size,
                float_action_changes=int(np.sum(choose(reference) != actions)),
                changed_root_values=int(np.sum(actual != expected)),
                max_gain_error=float(abs(reference-integer/(10*S)).max()),
                float_mean=float(expected.mean()), native_mean=float(actual.mean()),
                native_minus_fixed_mean=float((actual-study.committed(inp)).mean()),
                encoder_sha256=encoder, head_sha256=head, output_sha256=hashlib.sha256(r.stdout).hexdigest())


def main(exe):
    results = []
    for seed in (81231, 91321, 147131):
        net = study.train(study.solve(study.instance(768, seed))[1], seed+1)
        results.extend(run(exe, seed, net, shift) for shift in [False, True])
    print(json.dumps(dict(numpy=np.__version__, studies=results), indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
