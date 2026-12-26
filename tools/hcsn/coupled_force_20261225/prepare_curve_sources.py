"""Restore only the seven pinned financial dependencies into an isolated directory."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def prepare(repository, output):
    curves=json.loads(Path(__file__).with_name("CURVES.json").read_text())
    repository,output=Path(repository).resolve(),Path(output).resolve()
    if output==repository or repository in output.parents:
        raise ValueError("choose a fresh directory outside the source checkout")
    output.mkdir(parents=True,exist_ok=False)
    records={}
    for name,expected in curves["source_sha256"].items():
        relative="tools/hcsn/paired_renewal_20261225/"+name
        data=subprocess.check_output(["git","show",curves["source_commit"]+":"+relative],cwd=repository)
        digest=hashlib.sha256(data).hexdigest()
        if digest!=expected:
            raise ValueError("pinned financial source mismatch: "+name)
        destination=output/relative
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes(data)
        records[relative]=dict(sha256=digest,bytes=len(data))
    report=dict(commit=curves["source_commit"],files=records,source_checkout_changed=False)
    (output/"CURVE_SOURCE_MANIFEST.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--git-repository",required=True)
    parser.add_argument("--out",required=True)
    arguments=parser.parse_args()
    print(json.dumps(prepare(arguments.git_repository,arguments.out),indent=2))
