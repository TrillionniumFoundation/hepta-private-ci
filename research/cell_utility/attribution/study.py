"""Full-minus-removed effects on frozen public tasks. Aggregate output only."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from attribution.retrain import Native, require, validate
from prefix import DOMAINS, PINS, root, rows, split
from stream_owner import FROZEN, INPUTS
from transfer import COSTS, ROLES, require_replay, training


HERE = Path(__file__).resolve().parent
PROTOCOL = "69bf7f4f89140d26ea1f77f39a2205f718b06d0eb8cf72bd987bbcb11af34bf3"
PANEL = "06c71ef75ca75dd7593a7263d5c3db45caa6656e292266ab6dffaed77cbe8128"
FLOORS = (Fraction(0), Fraction(-1,20))
MODELS = ("reference", "candidate")
MEASURES = ("joint_margin", "minimum_arm_change", "domain_margin", "task_accuracy", "step_accuracy")


def prepare(archive, build):
    require(sha256((HERE / "PROTOCOL.md").read_bytes()).hexdigest() == PROTOCOL, "changed protocol")
    frozen = json.loads((HERE.parent / "freeze.json").read_bytes())
    receipt = json.loads((HERE.parent / "chain_replay.json").read_bytes())
    require(root(frozen) == FROZEN and root(PINS) == INPUTS, "input records changed")
    panel = dict(schema="hepta.cell-panel.v1", models=frozen["models"], **frozen["exposure"],
                 costs=dict.fromkeys(COSTS), groups=[])
    exposure, weights, contexts = [], {}, []
    for domain, stratum, size in zip(DOMAINS, ("gain","retain"), ((33,17),(76,38)), strict=True):
        tasks, gpt, claude = training(archive, domain)
        others, test = rows(archive, domain, "o4", False)
        sources, targets = split(tasks)
        full = gpt + claude
        require(tasks == others and (len(sources),len(targets)) == size
                and set(targets) == {s.source for s in test}, "split mismatch")
        validate(domain, full, sources)
        exposure.extend(sources)
        engine = Native(build, domain)
        stats, weights[domain], pred = engine.baseline(gpt, full, test, frozen["audit"][domain])
        y = np.array([s.y for s in test])
        indices = [np.flatnonzero(np.array([s.source == t for s in test])) for t in targets]
        for key, ids in zip(targets, indices, strict=True):
            panel["groups"].append(dict(source=key, stratum=stratum, target=y[ids].tolist(),
                                        **{k: pred[k][ids].tolist() for k in ROLES}))
        contexts.append((engine, sources, full, stats, test, pred, y, indices))
    require(len(set(exposure)) == 109 and sorted(exposure) == panel["training"]
            and not set(exposure).intersection(g["source"] for g in panel["groups"]), "source mismatch")
    challenge = sorted(({k:g[k] for k in ("source","stratum","target")} for g in panel["groups"]),
                       key=lambda row:row["source"])
    pins = dict(panel=root(panel), models=root(panel["models"]), groups=root(challenge),
                exposure=root(frozen["exposure"]))
    require(root(weights) == frozen["weights"] and pins["panel"] == PANEL, "original panel changed")
    require_replay(receipt, pins, "Aborted")
    return contexts


def accuracy(pred, target, indices):
    hit = pred == target
    return sum(Fraction(int(hit[group].sum()), len(group)) for group in indices) / len(indices)


def margins(accuracy_by_role, role):
    return tuple(tuple(layer[role] - layer[control] - floor for control in ("parent","reference"))
                 for layer, floor in zip(accuracy_by_role, FLOORS, strict=True))


def joint(values):
    return min(map(min, values))


def sign(value):
    return int(value > 0) - int(value < 0)


def effect(before, domain, macro, micro):
    # Removing one task touches only that domain's head(s). The two
    # independently fixed controls never change, including in the single-head audit.
    after = tuple(tuple(v - macro if i == domain else v for v in layer)
                  for i, layer in enumerate(before))
    changes = [x-y for original, reduced in zip(before, after, strict=True)
               for x,y in zip(original, reduced, strict=True)]
    delta = joint(before) - joint(after)
    local = min(before[domain]) - min(after[domain])
    require(local == macro and min(changes) <= delta <= max(changes), "invalid margin change")
    return dict(joint_margin=delta, minimum_arm_change=min(changes), domain_margin=local,
                task_accuracy=macro * Fraction((17,38)[domain], 55), step_accuracy=micro,
                masked=(delta == 0 and macro != 0), opposite_accuracy_signs=(macro*micro < 0),
                different_accuracy_signs=(sign(macro) != sign(micro)),
                bottleneck_changed=sign(min(before[0])-min(before[1])) != sign(min(after[0])-min(after[1])),
                pass_lost=joint(before)>0 >= joint(after), pass_gained=joint(before)<=0 < joint(after))


def ppm(value):
    # Round the reported aggregates only, never an individual sign or decision.
    return round(value * 1_000_000_000) / 1000


def summarize(data):
    def metric(values):
        return dict(positive=sum(v>0 for v in values), negative=sum(v<0 for v in values),
                    zero=values.count(0), mean_ppm=ppm(sum(values) / len(values)))
    measures = {name:metric([row[name] for row in data]) for name in MEASURES}
    flags = {name:sum(row[name] for row in data) for name in (
        "masked", "different_accuracy_signs", "opposite_accuracy_signs", "bottleneck_changed",
        "pass_lost", "pass_gained", "changed_actions", "abstentions")}
    return dict(tasks=len(data), **measures, **flags)


def study(archive, build):
    contexts = prepare(archive, build)
    scores = [{k: accuracy(pred[k], target, indices) for k in ROLES}
              for *_, pred, target, indices in contexts]
    total = sum(len(c[4]) for c in contexts)
    require(total == 2530, "panel action count")
    before = {k:margins(scores,k) for k in MODELS}
    effects = {k:[[],[]] for k in MODELS}
    work = {}
    for i, (engine, sources, data, stats, test, pred, target, indices) in enumerate(contexts):
        for source in sources:
            new = engine.remove(stats, data, test, source, sources)
            for role in MODELS:
                macro = scores[i][role] - accuracy(new[role], target, indices)
                hits = int((pred[role] == target).sum()) - int((new[role] == target).sum())
                row = effect(before[role], i, macro, Fraction(hits,total))
                row.update(changed_actions=int((new[role] != pred[role]).sum()),
                           abstentions=int((new[role] == -1).sum()))
                effects[role][i].append(row)
        require(engine.work["removed_rows"] == len(data)
                and engine.work["matching_retrained_tasks"] == len(sources), "incomplete deletion")
        work[engine.domain] = {"no_training_rows": 0, **engine.work}
    result = {}
    for role, values in effects.items():
        result[role] = dict(full_margin_ppm=ppm(joint(before[role])),
                            domain_margins_ppm=[ppm(min(arms)) for arms in before[role]],
                            **{d:summarize(batch) for d,batch in zip(DOMAINS,values,strict=True)},
                            overall=summarize(values[0]+values[1]))
    return dict(schema="hepta-public-task-deletion-v1", protocol=PROTOCOL, panel=PANEL,
                exposed_training_tasks=109, exposed_panel_tasks=55, exposed_panel_actions=total,
                new_independent_groups=0, work=work, models=result, replay_only=True,
                historical_decision="Aborted", individual_beneficiary=None, net_margin=None,
                costs_measured=False, user_independence_authenticated=False, adoption_authorized=False,
                credit_authorized=False, reward_authorized=False, consensus_work_admitted=False,
                production_activation=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    print(json.dumps(study(args.archive, args.build), sort_keys=True, indent=2))
