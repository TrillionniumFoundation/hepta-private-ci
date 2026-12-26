"""Separate fixed end-command messages from the shutdown reports included by the raw observer."""
from collections import Counter
import json

from ...engine import SEQ, METRICS
from .summary import read


def divide(call):
    row = Counter(call["wire"])
    app = row.copy()
    if call["reply_seen"]:
        # E always returns K. The receiver returns either NK or CK if the window was sent.
        assert row["host_request"] == SEQ.size+1 and row["sender_request"] in (0, SEQ.size+2)
        app["sender_answer"] = METRICS.size+1
        app["reader_answer"] = 2 if app["sender_request"] else 0
        assert row["sender_answer"] > app["sender_answer"] and row["reader_answer"] > app["reader_answer"]
    else:
        assert row["sender_answer"] in (0, METRICS.size+1)
        assert row["reader_answer"] in (0, 2)
    return app, row-app


def audit():
    data = read("results.json")["runs"]
    rows = [r for group in data.values() for run in group.values() for r in run]
    out = {}
    for part in ("first", "retry"):
        actual, administration = Counter(), Counter()
        for row in rows:
            call = row[part]
            if call is not None:
                application, overhead = divide(call)
                actual.update(application)
                administration.update(overhead)
        out[part] = dict(observed_application=actual, shutdown=administration)
    return out


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
