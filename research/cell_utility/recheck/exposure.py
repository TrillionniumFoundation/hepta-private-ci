"""Public input version commitments only. Never send dialogue or identity tables."""
import hashlib
import json
from pathlib import Path
import sys

from prefix import PINS, root, task_root
from student.retail import SOURCE
from transfer_domain.adapt import WORKFLOW
from transfer_domain.freeze import TARGETS
from transfer_domain.score import read_target
from transfer_domain.switch import FILES
from gradient_free.transfer_table import PINS as TABLE
from hybrid import SHA
from language.intent import OID

BASE = Path(__file__).resolve().parent.parent


def load(folder,csv):
    sets = [("_telecom_default_",TARGETS),("_telecom-workflow_default_",WORKFLOW)]
    sets.extend(("_telecom-workflow_"+v+"_",d) for v,d in FILES.items())
    primary,archives = None,[]
    for pattern,pins in sets:
        for teacher in pins:
            eps,digest = read_target(folder,teacher,pins,pattern)
            ids = sorted({task_root("telecom",ep["task_id"]) for ep in eps})
            if len(ids)!=114 or (primary is not None and primary!=ids):
                raise ValueError("task identity changed")
            primary = ids
            archives.append(digest)
    raw = Path(csv).read_bytes()
    if hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=OID:
        raise ValueError("different service corpus")
    clinc = json.loads((BASE/"gradient_free/clinc_freeze.json").read_bytes())["identity"]
    assets = dict(tau_source=sorted(PINS.values()),tau_telecom=sorted(archives),
                  retail_fixture=[SOURCE["data/tau2/domains/retail/db.json"]],
                  clinc=sorted([clinc["data"],clinc["domains"]]),pendigits=[SHA],
                  coretab=sorted(TABLE.values()),bitext=[hashlib.sha256(raw).hexdigest()])
    if len(set(sum(assets.values(),[])))!=25:
        raise ValueError("unexpected public archive inventory")
    return dict(profile="hepta-research-round2-public-inputs-v1",assets=assets,
                task_set=root(primary),telecom_tasks=primary)


if __name__ == "__main__":
    print(json.dumps(load(*sys.argv[1:]),indent=2,sort_keys=True))
