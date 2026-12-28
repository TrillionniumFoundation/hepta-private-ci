"""Policy retargeting after noise changes. Each evaluation uses every latent world."""
import itertools
import json
import math
import numpy as np
from law_control import Model, ETA, solve


def replay(model, policy, state=(0, 0)):
    if not policy:
        return model.stop[state]
    j, a, b = policy
    pos, = [(l, r) for i, l, r in model.children[state] if i == j]
    return replay(model, a, pos[0]) + replay(model, b, pos[1])


def experiment():
    out = []
    for skill in ((88,91,86,89), (89,96,89,80)):
        initial = np.array(skill) / 100.
        nominal = solve(Model(accuracy=initial), True, .03)
        assert nominal["feasible"]
        case = dict(accuracy_pct=skill, rows=[])
        for drop in (.02,.05,.1,.15):
            rows = []
            for affected in itertools.product(range(2), repeat=4):
                model = Model(accuracy=initial-drop*np.array(affected))
                v = sum(p["weight"]*replay(model,p["policy"]) for p in nominal["mixture"])
                h = model.squared_mmd(v)
                trial = solve(model, True, .03)
                rows.append((affected,h,math.log(v[0])/ETA,trial.get("loss_ce")))
            valid = [v for v in rows if v[3] is not None]
            case["rows"].append(dict(drop=drop, masks=len(rows),
                frozen_feasible=sum(r[1] <= .03+1e-12 for r in rows),
                refit_feasible=len(valid), worst_frozen_h=max(r[1] for r in rows),
                mean_frozen_ce=sum(r[2] for r in rows)/len(rows),
                mean_refit_ce_valid=sum(r[3] for r in valid)/len(valid),
                worst_refit_ce_valid=max(r[3] for r in valid)))
        out.append(case)
    return out


if __name__ == "__main__":
    print(json.dumps(experiment(), allow_nan=False, indent=2))
