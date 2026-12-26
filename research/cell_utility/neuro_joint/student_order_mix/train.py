"""Generate all adaptation certificates, or verify a supplied record without an optimizer."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from . import solver as m

check = m.check
HERE = Path(__file__).parent
FILES = ("PLAN.md", "solver.py", "train.py", "../student_order_question/bound.py",
         "../student_order_question/bound.json", "../student_order_question/live.py",
         "../student_order_question/results.json", "../student_coupling/train.py",
         "../student_coupling/lock.json", "../student_public/lock.json", "../student_fresh/study.py")


def build(saved=None):
    bank = {} if saved is None else saved["bank"]
    prices = m.compile_prices(bank, saved is None)
    records = {}
    for counts, cue in m.contexts():
        key = m.code(counts, cue)
        records[key] = m.certificate(m.problem(counts, cue, prices),
                                     None if saved is None else saved["certificates"][key])
    rows = list(records.values())
    check(len(rows) == 155)
    summary = {}
    for arm in m.ARMS:
        high = max(F(z["worst"][arm]) for z in rows)
        gains = [F(z["net"]["classes"])-F(z["net"][arm]) for z in rows]
        summary[arm] = dict(worst=str(high), violations=sum(F(z["worst"][arm]) > m.s.LIMIT for z in rows),
                            strict=sum(g > 0 for g in gains), penalties=sum(g < 0 for g in gains),
                            max_improvement=str(max(gains)))
    result = dict(certificates=records, bank=bank, comparison=summary,
                  constraints=sum(z["constraints"] for z in rows),
                  sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    check(saved is None or saved == result)
    return result


if __name__ == "__main__":
    print(json.dumps(build(), sort_keys=True, separators=(",", ":")))
