"""Read-only reconciliation of two fixed public summary files. No logits regenerated."""
from hashlib import sha256
import json
from pathlib import Path
import sys

PINS = {"native/shift_c.json":"114ad2817de1cda187c0c404138aa5c71e7c509acc72c632935ac9c4d3823753",
        "shifts_eval.json":"c59583756b33325b1b9a487af7c9f5c947853eb2501c116c5dbc7fc45a773bfe"}


def read(folder, name):
    raw = (folder/name).read_bytes()
    if sha256(raw).hexdigest() != PINS[name]:
        raise ValueError(name)
    return json.loads(raw)


def audit(folder):
    c, py = [read(folder,name) for name in PINS]
    results = {}
    for domain in ("airline","retail"):
        if len(c[domain]) != 5:
            raise ValueError("folds")
        summary = {key:sum(r[key] for r in c[domain]) for key in ("trials","unique","rows","positions")}
        for arm in ("protected_bp","protected_direct"):
            rows = []
            for new,ref in zip(c[domain],py[domain],strict=True):
                observed, target = new["arms"][arm],ref["arms"][arm]["static"]
                if not (new["trials"] == ref["trials"]
                        and observed["confirmed"] == target["recovered"] == new["rows"] == target["rows"]
                        and observed["correct"] == target["correct"] and observed["exact"] == target["exact"]
                        and observed["changes"][0] == observed["different"] == observed["nonaction"] == 0
                        and observed["min_gap_after_error"] > 0):
                    raise ValueError("disagreement")
                rows.append(observed)
            summary[arm] = dict(correct=sum(z["correct"] for z in rows),exact=sum(z["exact"] for z in rows),
                                changed=[z["changes"][1] for z in rows])
        results[domain] = summary
    return results


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])),indent=2,sort_keys=True))
