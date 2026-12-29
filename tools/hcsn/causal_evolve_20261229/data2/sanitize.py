"""Map transient GitHub issue metadata to sanitized local records.

Read a JSON list of [number, title, label_names, created_at] from stdin.
Never save raw titles, bodies, author names or contact fields. The digest is
used only during collection to detect two reads of a modified issue.
"""
import hashlib
import json
import sys

import selection


def sanitize(records):
    targets = {x for terms in selection.LABELS.values() for x in terms}
    result = []
    for number, title, names, created in records:
        observed = sorted({s.lower().strip() for s in names}.intersection(targets))
        result.append(dict(id=number, tokens=selection.normalize(title), label=selection.issue_label(names),
                           signature=hashlib.sha256(json.dumps([title, observed, created]).encode()).hexdigest()))
    return result


if __name__ == "__main__":
    print(json.dumps(sanitize(json.load(sys.stdin)), separators=(",", ":")))
