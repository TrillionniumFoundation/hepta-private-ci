"""Post-hoc audit of correction selection. Feedback only, with no model promotion."""
import argparse
from collections import Counter
import json
from pathlib import Path

from prefix import root
from student.features import demonstrations, tasks
from student.fit import collect, fit
from student.retail import check, source_tools

from .blocks import digest, pack, stats
from .register import panel
from .transport import PIN, registration


def overlap(left, right):
    a, b = Counter(left), Counter(right)
    return dict(common=(a & b).total(), former_only=(a - b).total(), new_only=(b - a).total())


def audit(repo):
    manifest = registration()
    archive = repo / "data/tau2/results/final"
    tools, db = source_tools(repo)
    pilot = list(tasks(db, panel(db, repo, "feedback"), "feedback"))
    gpt = demonstrations(archive, "gpt")
    former, new = [], []
    for output, base in ((former, gpt + demonstrations(archive, "claude")), (new, gpt)):
        records, _, _ = collect(tools, db, pilot, base)
        check(root(records) == manifest["feedback"][digest(pack(stats(base)))]["records"], "lineage")
        output.extend(records)
    check(0 < len(new) <= len(former), "order")
    matched = former[:len(new)]
    wrong = fit(gpt + matched, True)
    clean = fit(gpt + new, True)
    check(root(clean) == manifest["models"]["reconstructed"]["heads"], "reference")
    changed = [sum(x != y for a, b in zip(l, r, strict=True) for x, y in zip(a, b, strict=True))
               for l, r in zip(wrong, clean, strict=True)]
    return dict(pin=PIN, former=len(former), new=len(new),
                multiset=overlap(former, new),
                matched=dict(former_prefix=len(matched), multiset=overlap(matched, new),
                             changed_coefficients=changed, former_heads=root(wrong), new_heads=root(clean)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tau_root", type=Path)
    print(json.dumps(audit(parser.parse_args().tau_root), indent=2, sort_keys=True))
