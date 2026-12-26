"""The direction estimator changes. Controllers, schedules and method-independent inputs stay fixed."""
import json
import sys

from ..direct_schur.exchange import REGIMES
from ..direct_schur.run import execute
from ..model import check
from .lock import HERE,PREVIOUS,bind


def matched(result,previous):
    check(result["method"]=="half" and previous["method"]=="diagonal","methods")
    check(result["panels"].keys()==previous["panels"].keys(),"panels")
    for key,panel in result["panels"].items():
        reference = previous["panels"][key]
        check(panel["controls"]==reference["controls"],"prior controls")
        for regime in REGIMES:
            for a,b in zip(panel[regime],reference[regime],strict=True):
                check(a["ledger"]==b["ledger"] and a["cost"]==b["cost"],"paired exchange")


if __name__=="__main__":
    result = execute(sys.argv[1],sys.argv[2:],"half",bind,HERE)
    matched(result,json.loads((PREVIOUS/"results.json").read_text()))
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False))
