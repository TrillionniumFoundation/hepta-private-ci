"""Detect incomplete publication of saved inputs without executing producer files."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys
from .verify import require

ROOT = "research/ndu_completion_20261219/english384_reference_training_20261222/complete_program_fit_cost_audit_v1"
A = "f3c2e713441d179c7a68cad8394b40bc2b82f44e"
B = "f0be24afc006da707faf09c169e68821d5de344b"


def verify(repo):
    docs,rows = [],[]
    for commit in (A,B):
        obj = sp.check_output(["git","--no-lazy-fetch","-C",repo,"show",commit+":"+ROOT+"/SAVED_INPUTS.json"])
        try:
            json.loads(obj)
        except json.JSONDecodeError as e:
            require(e.pos==len(obj),"location")
        else:
            raise ValueError("unexpected success")
        docs.append(obj)
        rows.append(dict(commit=commit,bytes=len(obj),digest=sha256(obj).hexdigest()))
    require(len(docs[0])<len(docs[1]) and docs[1].startswith(docs[0]),"prefix")
    return dict(stages=rows,prefix=True,complete=False,executed=False,authority=False)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
