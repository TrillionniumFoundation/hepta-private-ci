"""Verify both replicas, independently refit from source rows and bind numeric outputs."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from projection_frames import plan, proposals, route, responses, source, p, w, tr


def rebuild(scene, keep):
    x = np.concatenate([scene.banks[i][1] for i in keep])
    f = np.concatenate([scene.banks[i][2] for i in keep])
    z = scene.z
    g = x.T@x/len(x)
    lhs = g + z.T@z/len(z) + np.eye(w.R)*np.trace(g)/w.R
    rhs = x.T@f/len(x)
    value = np.linalg.solve(lhs, rhs)
    train = (x.T@np.c_[x, f]).tolist()
    exact = w.solve(train, len(x), (z.T@z).tolist(), len(z))
    return value, exact


def decode_matrix(data, scene):
    cols = scene.c.shape[0]
    return np.array(w.decode(data["q24"], "i", w.R*cols)).reshape(w.R, cols)


def expand(scene, weight):
    c = scene.c
    return scene.basis @ weight @ np.linalg.solve(c @ c.T, c)


def verify(scenes, results):
    out = {}
    for name, scene in scenes.items():
        for h in range(4):
            replicas = [(h+1) % 4, (h+2) % 4]
            label = name+"_"+str(h)
            a, b = [results[i][label] for i in replicas]
            w.check(a == b and set(a) == {"full", "removed"}, "replicas")
            record = dict(replicas=replicas, contract=scene.contract)
            for mode, exclude in (("full", [h]), ("removed", [h, (h+3) % 4])):
                keep = sorted(set(range(4))-set(exclude))
                ref, fixed = rebuild(scene, keep)
                actual = a[mode]
                w.check(actual == fixed, "central integer equations")
                q = decode_matrix(actual, scene)
                delta = expand(scene, q/w.Q)
                w.check(np.array_equal(q, np.rint(ref*w.Q)), "central floating reference")
                error = float(np.max(np.abs(q/w.Q-ref)))
                record[mode] = dict(q24=p.digest(q/w.Q), entries=q.size, max_abs_rounding=error,
                                    bits=actual["det_bits"], solution=actual["solution"],
                                    delta=p.digest(delta), keep=keep, n=actual["n"])
            out[label] = record
    for i, data in enumerate(results):
        w.check(set(data) == {k for k, v in out.items() if i in v["replicas"]}, "extra replica")
    return out


def measurements(folder, jobs):
    states = json.loads((folder/"states.json").read_bytes())
    records = []
    for task in jobs:
        i, stage = task["role"], task["mode"]
        state, = [v for v in states if v["stage"] == stage and v["i"] == i]
        w.check(state["state"] == "succeeded" and state["exit_code"] == 0
                and state["output_complete"] and not state["cancelled"] and not state["timed_out"]
                and not any(state["log_truncated"].values()), "incomplete process")
        body = (folder/(stage+str(i)+".json")).read_bytes()
        request = source(task)
        w.check((folder/(stage+str(i)+".py")).read_bytes() == request, "worker script")
        records.append(dict(**state, cpu_ns=json.loads(body)["cpu_ns"], input_bytes=len(request),
                            output_bytes=len(body), script_sha256=sha256(request).hexdigest(),
                            reply_sha256=sha256(body).hexdigest()))
    return records


def check_all(root, raw, folder=None):
    scenes = plan(root, raw)
    source_jobs = proposals(scenes)
    def get(jobs):
        return responses(folder, jobs) if folder else [w.compute(v) for v in jobs]
    leaves = get(source_jobs)
    merge_jobs = route(scenes, leaves)
    results = get(merge_jobs)
    cases = verify(scenes, results)
    return scenes, results, cases, source_jobs+merge_jobs


if __name__ == "__main__":
    folder = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    _, _, cases, jobs = check_all(sys.argv[1], sys.argv[2], folder)
    data = dict(cases=cases)
    if folder:
        data.update(receipts=measurements(folder, jobs))
    print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))
