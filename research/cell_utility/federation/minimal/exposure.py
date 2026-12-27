"""Separate historical audit. Report counts only, never candidate identifiers."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from prefix import root
from student.features import demonstrations
from student.retail import check

from ..blocks import SOURCES
from ..register import freeze
from .dispatch import project


def measure(items, width):
    index = defaultdict(list)
    for source, row in items:
        index[project([row])[:width]].append((source, row[0]))
    return dict(distinct=len(index), singleton_rows=sum(len(v) == 1 for v in index.values()),
                one_source_rows=sum(len(v) for v in index.values() if len({s for s, _ in v}) == 1),
                one_task_rows=sum(len(v) for v in index.values() if len({t for _, t in v}) == 1))


def audit(repo):
    ref = freeze()
    items = []
    for source in SOURCES:
        records = demonstrations(repo / "data/tau2/results/final", source)
        check(root(records) == ref["training"][source]["commitment"], "reference")
        items.extend((source, row) for row in records)
    return dict(rows=len(items), features_only=measure(items, 8), complete_row=measure(items, 9))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tau_root", type=Path)
    print(json.dumps(audit(parser.parse_args().tau_root), indent=2, sort_keys=True))
