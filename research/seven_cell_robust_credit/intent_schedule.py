"""Apply the exact same receipt and deadline audit to all three scheduler conditions."""
import json
from pathlib import Path
import sys
from unittest.mock import patch
import intent_compare
from sense_prepare import HERE,check,digest


def run(root):
    plan="8aaa4a06d593055dbc15a0dd83cc597ffcb29ae2b99c5751a6ddee5e69e01798"
    check(digest(HERE/"INTENT_CPU_PLAN.md")==plan,"schedule")
    baseline=json.loads((HERE/"intent_compare.json").read_bytes())
    check(digest(HERE/"intent_compare.py")==baseline["code"],"comparison")
    binary=intent_compare.IMAGES["_fullopt"]
    profiles={"_"+k:binary for k in ("fullopt","pool","affinity","both")}
    with patch.dict(intent_compare.IMAGES,profiles,clear=True):
        q=intent_compare.verify(root)
    for mode in ("strict","standard"):
        name="intent_"+mode+"_fullopt"
        check(q["results"][name]["source"]==baseline["results"][name]["source"],"reference")
    return dict(q,plan=plan,schedule=digest(Path(__file__)),reference="fullopt")


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
