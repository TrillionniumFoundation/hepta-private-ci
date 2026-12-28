"""Run one isolated REG112 trainer with native balanced choice in both B and evaluation."""
from pathlib import Path
import sys
import reg112_base as base
from reg112_learn import run
from reg120_assign import Assignment


def train(kind,mixer,solver):
    engine=Assignment(solver)
    # assess and view look up the same reg112_base.assign at call time.
    previous=base.assign
    try:
        base.assign=engine.assign
        result=run(kind,mixer)
        count=109+12*(3 if kind in base.ADAPT+base.OTHER else 1)
        base.check(engine.calls==count)
        return result
    finally:
        base.assign=previous
        engine.close()


if __name__=="__main__":
    sys.stdout.buffer.write(base.wire(train(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))))
