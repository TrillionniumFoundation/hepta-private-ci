"""Counterfactual reconstruction from survivors and fixed evaluation panels."""
import json
from types import SimpleNamespace

import numpy as np

from .. import clinc as c
from ..hidden_federated import study as history
from ..hidden_kernel import audit as metrics
from ..hidden_shares import audit as independent
from ..hidden_transfer import corpus


def panels(data, repo):
    prior = json.loads((history.HISTORY/"results.json").read_bytes())
    raw = corpus.read(repo, "test")
    if c.digest(raw) != prior["test_sha256"]:
        raise ValueError("different test fixture")
    templates = c.Templates(data.text)
    rows, _ = corpus.parse(raw)
    result = {}
    for tag in ("known", "novel"):
        old = prior["results"][tag]
        selected = corpus.select(rows, data.labels, data.held, tag == "novel")
        keep, removed = templates.indices([t for t, _ in selected])
        kept = [selected[i] for i in keep]
        intents = np.array([key for text, key in kept])
        groups = [np.flatnonzero(intents == key) for key in old["intents"]]
        if list(map(len, groups)) != old["filtered"]["counts"] or removed != old["removed"]:
            raise ValueError("panel drift")
        result[tag] = ([text for text, _ in kept], np.array([data.labels[t] for t in intents]), groups)
    return result


def reencode(data, manifest, feature, snapshot, digest, test):
    entries, rows, labels, weights = {}, [], [], []
    for key, ids in manifest.items():
        task, _ = key
        x = feature.project(data.texts(task, ids))
        value = independent.refit(feature.mapping, x, data.domains[task])
        if task in entries:
            g, n = entries[task]
            entries[task] = g+value, n+len(ids)
        else:
            entries[task] = value, len(ids)
        rows.append(feature.mapping.transform(x))
        labels.append(np.eye(10)[np.full(len(x), data.domains[task])])
    for key, ids in manifest.items():
        weights.append(np.full(len(ids), 336.9/entries[key[0]][1]))
    params = SimpleNamespace(d=feature.mapping.cfg.d, ridge=feature.ridge)
    ref, check = independent.build(entries, data.domains, params)
    b = snapshot.model(feature)
    inputs = np.vstack(rows), np.vstack(labels), np.concatenate(weights), feature.ridge
    loss = abs(metrics.loss(*inputs, b)-metrics.loss(*inputs, ref))
    gap = float(np.abs(b-ref).max())
    changes = sum(int(np.sum((x @ b).argmax(axis=1) != (x @ ref).argmax(axis=1))) for x in test.values())
    return dict(integer=check == digest, difference=gap, loss_error=loss, changes=changes,
                verified=(check == digest and gap < 1e-7 and loss < 1e-9 and changes == 0))


def score(entries, cases, panels, design, models):
    for seed, trial in entries.items():
        prior = {}
        for j, stage in enumerate(trial):
            current = {}
            for mode, feature in cases[seed][j].items():
                x = design[feature.identity]
                b = models[seed][j][mode][0].model(feature)
                current[mode] = {name: (matrix @ b).argmax(axis=1) for name, matrix in x.items()}
            for mode, pred in current.items():
                output = {}
                for tag, choice in pred.items():
                    _, y, groups = panels[tag]
                    output[tag] = dict(macro=float(np.mean([(choice[ids] == y[ids]).mean() for ids in groups])),
                        changes_vs_refit=int(np.sum(choice != current["adaptive"][tag])),
                        changes_vs_previous=None if not j else int(np.sum(choice != prior[mode][tag])))
                stage[mode]["panels"] = output
            prior = current
