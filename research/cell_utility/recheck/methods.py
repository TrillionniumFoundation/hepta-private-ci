"""Post-score development files, schemas and split-aware catalogue extension."""
import json
from pathlib import Path
import sys

from transfer_domain.methods.model import schema,HERE as STUDY
from transfer_domain.methods.score import dev_files
from prefix import root
from .dialogue import NS,REV,collapse
from .extension import HERE,digest


def export(repo):
    prior = (HERE/"dialogue.json").read_bytes()
    registered = json.loads((STUDY/"frozen.json").read_bytes())
    results = json.loads((STUDY/"results.json").read_bytes())
    schemas = {name:schema(repo,name)[1] for name in ("train","dev")}
    if schemas!=registered["schemas"] or results["training"]!=root(registered):
        raise ValueError("method material mismatch")
    keys,files = [],{}
    for name,sha,items in dev_files(repo):
        keys.extend(d["dialogue_id"] for d in items)
        files[name] = sha
    if root(sorted(keys))!=results["roster"] or files!=results["files"]:
        raise ValueError("development roster mismatch")
    return dict(profile=NS,previous=digest(prior),revision=REV,schemas=schemas,
        split="dev",assets=files,count=len(keys),ranges=collapse(keys),
        units=root(sorted(root([NS,REV,"dev",k]) for k in keys)))


if __name__=="__main__":
    print(json.dumps(export(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
