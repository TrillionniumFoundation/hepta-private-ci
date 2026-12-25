"""Independent synthetic A development consumer, with actual Hepta replay calls."""
from collections import Counter
from contextlib import closing
import json
import subprocess

import numpy as np

from prefix import Q, encoded, root
from student.evaluate import act, summarize
from student.features import encode, tasks
from student.fit import winner
from student.retail import LABELS, check, source_tools
from withdrawal.authority import Refused, Service

from .admission import admit, make_plan, release
from .blocks import SRC
from .register import panel
from .transport import PIN


def score(binary, tools, db, cases, model, guard):
    identity = root(["closed-loop-v1", list(LABELS), (SRC / "student/features.py").read_text()])
    traffic = Counter()
    digests = []

    def choose(views, stage):
        guard()
        rows = model[stage]
        vectors = [encode(v) for v in views]
        payload = encoded(dict(encoder=identity, rows=rows,
                               features=[[v * Q for v in x] for x in vectors]))
        reply = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=120,
                               check=True)
        check(not reply.stderr, "replay stderr")
        traffic.update(request=len(payload), response=len(reply.stdout), calls=1)
        result = json.loads(reply.stdout)
        logits = np.asarray(result["logits"])
        x = np.column_stack((vectors, np.ones(len(vectors), dtype=np.int64)))
        check(np.array_equal(logits, x @ np.asarray(rows, dtype=np.int64).T), "replay divergence")
        digests.append(result["head"])
        return [winner(row) for row in logits]

    records = act(tools, db, cases, choose)
    summary, _ = summarize(records)
    return records, dict(summary=summary, rust=dict(traffic), rust_heads=digests)


def paired(current, reference):
    check(len(current) == len(reference), "panel mismatch")
    result = Counter()
    for a, b in zip(current, reference, strict=True):
        check(a[0] == b[0] and a[5:] == b[5:], "task mismatch")
        win, prior = a[1] == "complete", b[1] == "complete"
        result.update(gains=int(win and not prior), losses=int(prior and not win),
                      same_completion=int(win == prior), changed_actions=int(a[2] != b[2]),
                      changed_effect=int(a[3] != b[3]))
    return dict(result)


def consumer_worker(wire, manifest, repo, db_path, binary):
    hello, empty = wire.receive()
    check(not empty and hello["pin"] == PIN, "handshake")
    tools, db = source_tools(repo)
    cases = list(tasks(db, panel(db, repo, "A"), "A"))
    expected = json.loads((SRC / "student/results_A.json").read_bytes())["results"]
    original = root(db.model_dump())
    panel_history = {}
    with closing(Service(db_path, make_plan(manifest), expected=hello["issuer"])) as service:
        wire.send(dict(ready=len(cases)))
        while True:
            meta, body = wire.receive()
            if meta == {"stop": True} and not body:
                return
            try:
                view, models = admit(service, manifest, meta, body)
            except Refused as exc:
                wire.send(dict(refused=str(exc)))
                continue

            def guard():
                check(service.view() == view, "changed during execution")

            batch = {}
            for name, model in models.items():
                records, result = score(binary, tools, db, cases, model, guard)
                if name in expected:
                    check(result["summary"] == expected[name], "original A result drift")
                result["vs_earlier"] = {k: paired(records, r) for k, r in panel_history.items()}
                panel_history[name] = records
                batch[name] = result
                check(root(db.model_dump()) == original, "public db mutation")
            release(service, view, meta["nonce"])
            wire.send(dict(accepted=batch))
