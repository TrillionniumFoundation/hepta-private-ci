import gzip
import json

LABELS = ("e6", "zero159", "teacher_occupancy_direct__budget_bias", "teacher_occupancy_adam__budget_bias")
LAWS = ("learned", "independent")


def expand_laws(compact):
    if set(compact) != set(LAWS):
        raise ValueError("LAW_SET")
    expanded = {}
    for law in LAWS:
        distributions, aliases = compact[law]["distributions"], compact[law]["aliases"]
        if set(aliases) != set(LABELS) or not 1 <= len(distributions) <= 4:
            raise ValueError("FOUR_POLICY_SCHEMA")
        policies = {}
        for label in LABELS:
            position = aliases[label]
            if type(position) is not int or not 0 <= position < len(distributions):
                raise ValueError("DISTRIBUTION_ALIAS")
            value = distributions[position]
            if set(value) != {"payoff", "mean", "calls", "fees", "completion"}:
                raise ValueError("EXACT_PMF_SCHEMA")
            policies[label] = value
        expanded[law] = policies
    return expanded


def iter_records(path):
    pending, next_index = None, 0
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            if record.get("index") != next_index or record.get("split") not in ("iid", "ood"):
                raise ValueError("STREAM_ORDER_OR_COHORT")
            if record.get("type") == "actions" and pending is None:
                pending = record
            elif record.get("type") == "pmfs" and pending is not None:
                if record["split"] != pending["split"]:
                    raise ValueError("COHORT_CHANGED")
                yield dict(index=next_index, split=record["split"], laws=expand_laws(record["laws"]))
                pending, next_index = None, next_index + 1
            else:
                raise ValueError("ACTIONS_MUST_PRECEDE_PMFS")
    if pending is not None:
        raise ValueError("INCOMPLETE_WORLD")
