from hashlib import sha256
from pathlib import Path
import json
from prefix import encoded


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","bridge.py","test_bridge.py","orchestrate.js",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


if __name__=="__main__":
    print(encoded(lock()).decode())
