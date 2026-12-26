"""Post-run independent check. Refit local and global predictors from normal equations."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import solve

from ..samples import check
from ..support.fit import stamp
from ..support.panels import G, cohorts
from .initial import HERE, archive


def direct(sequence, gram, rhs, parent):
    identity = np.eye(len(gram))
    a, b = gram.copy(), rhs.copy()
    sums = np.zeros(2)
    for x, y in sequence:
        local = solve(a+.5*identity, b, assume_a="pos", check_finite=False)
        glob = solve(a+4*identity, (b+4*parent).T, assume_a="pos", check_finite=False)
        p = np.clip(x @ local, 0., 1.)
        q = np.clip(x @ glob, 0., 1.)
        sums += [((p-y)**2).mean(), ((q-y[:, None])**2).mean()]
        a += x.T @ x/len(x)
        b += x.T @ y/len(y)
    return sums/len(sequence)


def validate(repo, support, work):
    reference = json.loads((HERE/"results.json").read_text())["panels"]
    frozen = json.loads((HERE/"initial.json").read_text())
    old, models = archive(support)
    with np.load(Path(work)/"state.npz", allow_pickle=False) as f:
        state = {k: f[k] for k in f.files}
    check(stamp(state) == frozen["initial"], "initial states")
    panels, _, _, inputs = cohorts(repo, scoring=True)
    check(inputs == old["inputs"], "partition")
    output, offset = {}, 0
    for key, panel in panels.items():
        values, by_id = [], {}
        for held in panel.held:
            w = models["weights"][:, :, offset, G+4]
            parent = w.reshape(-1, w.shape[-1])
            pair = direct([panel.data[i] for i in held], state["gram"][offset],
                          state["rhs"][offset], parent)
            values.append(pair)
            by_id[frozen["roster"][offset]["service"]] = pair
            offset += 1
        expected = reference[key]
        metrics = expected["metrics"]
        order = np.stack([by_id[i] for i in expected["services"]])
        difference = order[:, 1]-order[:, 0]
        saved = np.array(metrics["no_group"]["by_source"]) - np.array(metrics["local"]["by_source"])
        direct_mean = np.mean(values, axis=0)
        err = np.abs(direct_mean-[metrics["local"]["brier"], metrics["no_group"]["brier"]])
        discrepancy = max(err.max(), np.abs(difference-saved).max())
        check(discrepancy < 1e-10, "direct replay")
        output[key] = dict(local=float(direct_mean[0]), no_group=float(direct_mean[1]),
                           max_error=float(discrepancy), smallest_advantage=float(difference.min()),
                           endpoints=len(order), dialogues=len(panel.data))
    return output


if __name__ == "__main__":
    print(json.dumps(validate(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
