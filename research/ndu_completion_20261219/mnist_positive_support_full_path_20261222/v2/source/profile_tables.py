"""New Pstar/qplus labels; same complete grouping and strict signed-pair definitions."""
import math
import numpy as np
from score_math import COLUMNS, need

SEEDS = (7103, 8207, 9301)


def average(values):
    return [math.fsum(float(x) for x in values[:, k])/len(values) for k in range(len(COLUMNS))]


def group(values, valid, selected, profile_complete):
    available = selected & valid
    complete = profile_complete and bool(valid[selected].all()) and bool(selected.any())
    return dict(count=int(selected.sum()), available=int(available.sum()), complete=complete,
                means=dict(zip(COLUMNS, average(values[selected]))) if complete else None)


def paired(values, valid, selected, profile_complete):
    available = selected & valid[0] & valid[1]
    complete = profile_complete and bool((valid[0][selected] & valid[1][selected]).all()) and bool(selected.any())
    metrics = None
    if complete:
        delta = values[1, selected]-values[0, selected]
        need(np.isfinite(delta).all(), "paired_finite")
        metrics = {name: dict(mean=math.fsum(float(x) for x in delta[:, k])/len(delta),
            minimum=float(delta[:, k].min()), maximum=float(delta[:, k].max()),
            positive=int((delta[:, k] > 0).sum()), negative=int((delta[:, k] < 0).sum()),
            zero=int((delta[:, k] == 0).sum())) for k, name in enumerate(COLUMNS)}
    return dict(count=int(selected.sum()), available=int(available.sum()), complete=complete,
                edited_minus_baseline=metrics, sign_rule="strict stored F64, no epsilon")


def build(values, valid, labels, qplus_profile_complete):
    need(values.shape == (3, 2, 2, 10000, 6) and valid.shape == (3, 2, 2, 10000), "table_shape")
    need(labels.shape == (10000,), "label_shape")
    pooled_valid = valid.all(axis=0)
    pooled = np.full((2, 2, 10000, 6), np.nan, dtype=np.float64)
    for arm in range(2):
        for law in range(2):
            for row in np.flatnonzero(pooled_valid[arm, law]):
                pooled[arm, law, row] = average(values[:, arm, law, row])
    sources = [(str(seed), values[i], valid[i]) for i, seed in enumerate(SEEDS)]
    sources.append(("pooled", pooled, pooled_valid))
    tables = dict(groups=[], pairs=[], classes=[], paired_classes=[])
    for seed, data, ok in sources:
        for law, law_name in enumerate(("Pstar", "qplus")):
            for label in (None, *range(10)):
                selected = np.ones(10000, dtype=bool) if label is None else labels == label
                profile_complete = law == 0 or qplus_profile_complete
                key = dict(seed=seed, law=law_name, label=label, law_profile_complete=profile_complete)
                target = "groups" if label is None else "classes"
                for arm, arm_name in enumerate(("baseline", "edited")):
                    tables[target].append(dict(**key, arm=arm_name, **group(data[arm, law], ok[arm, law], selected, profile_complete)))
                target = "pairs" if label is None else "paired_classes"
                tables[target].append(dict(**key, **paired(data[:, law], ok[:, law], selected, profile_complete)))
    need({k: len(v) for k, v in tables.items()} == dict(groups=16, pairs=8, classes=160, paired_classes=80),
         "complete_table_key_counts")
    return tables
