"""Post hoc full-mixture compression. Keep the planned reports and decisions immutable."""
from io import BytesIO
import json
from pathlib import Path
from secrets import token_bytes
import subprocess
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from neuro_joint.peers.runtime.worker import check, read, send
from neuro_joint.peers.gossip.transfer.selector import K, N, SERVICE, prior, solve


def aggregate(body):
    source, sink = BytesIO(body), BytesIO()
    packets = []
    for i in range(N):
        op, key, sender, dst, step, packet = read(source)
        if not i:
            token = key
        check((op, key, sender, dst, step) == (b"V", token, i, SERVICE, 0), "upload")
        packets.append(packet)
    check(source.read() == b"", "unexpected input")
    solution = solve(packets)
    for i in range(N):
        p = prior(solution, "full", i)
        data = np.rint(np.clip(p, 0, 1) * 65535).astype("<u2").tobytes()
        send(sink, b"Q", token, SERVICE, i, 0, data)
    return sink.getvalue()


def compressed(packets):
    token = token_bytes(8)
    stream = BytesIO()
    for i, packet in enumerate(packets):
        send(stream, b"V", token, i, SERVICE, 0, packet)
    env = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    child = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--selector"],
                           env=env, input=stream.getvalue(), stdout=subprocess.PIPE,
                           check=True, timeout=60)
    response, priors = BytesIO(child.stdout), []
    for i in range(N):
        code, key, src, dst, stamp, value = read(response)
        check((code, key, src, dst, stamp, len(value)) == (b"Q", token, SERVICE, i, 0, 2 * K),
              "aggregate")
        priors.append(np.frombuffer(value, dtype="<u2") / 65535.)
    check(not response.read(), "extra response")
    return np.stack(priors), dict(upload=stream.tell(), download=response.tell(),
                                  total=stream.tell() + response.tell())


def run(repo):
    from .policy import PINS, load, packet
    from .study import freeze, task_scores
    training, _ = load(repo, "fit")
    frozen, _ = freeze(training)
    proposed, wire = compressed([packet(model, v)
                                 for model, (_, v) in zip(frozen.models, training, strict=True)])
    tests, _ = load(repo, "score")
    published = json.loads(Path(__file__).with_name("results.json").read_bytes())
    result = {}
    for d, domain in enumerate(PINS):
        changed, worst, scores = 0, 0., []
        for i in range(4 * d, 4 * d + 4):
            test, = tests[i]
            values, _ = frozen.predict(i, test.inputs)
            own = frozen.models[i]
            q, s = own.predict(test.inputs)
            new = q + s * (proposed[i] - own.prior)[test.inputs.bins]
            old = values[:, 5]
            delta = np.abs(new - old)
            check((delta <= s / (2 * 65535) + 1e-12).all(), "quantization error")
            worst = max(worst, float(delta.max()))
            def decisions(p):
                return np.where(p > .5 + 1e-12, 1, np.where(p < .5 - 1e-12, 0, -1))
            changed += int((decisions(new) != decisions(old)).sum())
            scores.append(task_scores(test.inputs, test.y, np.column_stack((values[:, 0], old, new))))
        averaged = np.nanmean(scores, axis=0)
        match, original, reduced = averaged.mean(axis=0)
        for name, pair in (("pair", match), ("full", original)):
            expected = published["domains"][domain]["metrics"][name]
            check(np.allclose([expected["brier"], expected["hit"]], pair, atol=1e-12, rtol=0),
                  "changed primary")
        delta = averaged[:, 0, 0] - averaged[:, 2, 0]
        draws = np.random.default_rng(2412267).integers(0, len(delta), (4000, len(delta)))
        result[domain] = dict(changed_decisions=changed, max_probability_error=worst,
                              brier=float(reduced[0]), hit=float(reduced[1]),
                              brier_change=float(reduced[0] - original[0]),
                              pair_minus_reduced=float(delta.mean()),
                              interval=np.quantile(delta[draws].mean(axis=1), [.025, .975]).tolist())
    return dict(cost=wire, domains=result)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selector"]:
        sys.stdout.buffer.write(aggregate(sys.stdin.buffer.read()))
    else:
        print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True, allow_nan=False))
