"""Verify the original rollout and paired bootstrap from two fresh score directories."""
import json
from pathlib import Path
import sys
from suffix_inputs import sha,check
from tree_context_repeat import stable


def verify(first,repeat):
    a,b=Path(first),Path(repeat)
    original=Path(__file__).with_name("tree_transfer.json").read_bytes()
    reference=json.loads(Path(__file__).with_name("tree_transfer_bounds.json").read_bytes())
    check(sha(original)=="10d8725e4d5ab94f1d408d43add06ee92b4b88ede42ff6b54b5aa58ab94f03fe","pin")
    check(reference.pop("trial")==sha(original),"pair")
    check(a.resolve()!=b.resolve(),"duplicate directory")
    for root in a,b:
        main=(root/"tree_transfer.json").read_bytes()
        check(stable(json.loads(original))==stable(json.loads(main)),"scores and probabilities")
        bounds=json.loads((root/"tree_transfer_bounds.json").read_bytes())
        check(bounds.pop("trial")==sha(main) and bounds==reference,"bootstrap")
        items=set()
        for r in json.loads(original)["stages"]:
            for name,(digest,_) in r["outputs"].items():
                label=f"{r['size']}-{name}.bin"
                check(label not in items and sha((root/label).read_bytes())==digest,"score")
                items.add(label)
        check(len(items)==36,"outputs")
        print(sha(main),len(items))


if __name__=="__main__":
    verify(*sys.argv[1:])
