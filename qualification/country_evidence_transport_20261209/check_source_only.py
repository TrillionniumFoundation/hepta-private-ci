"""Recompute initial observability and exact arithmetic without touching the LM."""
from collections import Counter
import json
from pathlib import Path
import sqlite3
import tempfile

from tools_table import database, evidence, deterministic, render

root=Path(__file__).resolve().parent
tasks=json.loads((root/"tasks.json").read_text())
labels=json.loads((root/"score_only.json").read_text())
with tempfile.TemporaryDirectory() as folder:
    conn=database(Path(folder)/"audit.sqlite")
    try:conn.execute("UPDATE measurements SET health_cents=1")
    except sqlite3.OperationalError as exc:
        reason=str(exc)
    else:raise RuntimeError("read-only flag not enforced")
    n=Counter()
    for t in tasks:
        obs=evidence(conn,t)
        v=deterministic(obs,t["direction"])
        truth=labels[t["id"]]["winner"]
        assert v["value"]==v["difference"]==truth
        if t["split"]=="test":
            n["holdout"]+=1
            n["ambiguous"]+=v["unresolved"]
            n["direct_correct"]+=v["initial"]==truth
            n["after_correct"]+=v["value"]==truth
        for state in ("null","initial","value","difference"):
            for order in (t["display_order"],list(reversed(t["display_order"]))):
                assert len(render(t,order,state,obs))==2
    assert n=={"holdout":24,"ambiguous":12,"direct_correct":18,"after_correct":24}
    print(json.dumps({"checked_tasks":len(tasks),"queries":3*len(tasks),"model_forwards":0,"readonly_error":reason,"counts":dict(n)}))
