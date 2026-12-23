"""Byte-only freeze writer; never imports candidate mathematics or runs cases."""
import argparse
import hashlib
import json
from pathlib import Path
import os

GROUPS={
 "sources":("source",{"uniform_algebra.py","uniform_fold.py","qualify_local.py","uniform_run.py",
                     "gate.py","run_once.py","WORK_PLAN.json","SOURCE_BINDINGS.json","PROTOCOL_ZH.md"}),
 "references":("references",{"interval_math.py","joint_interval_primitives.py",
                            "joint_global_bounds.py","joint_history_graph.py"}),
 "inputs":("inputs",{"BATCH_RESULT.json","ACTUAL_EXIT.json","SCIENCE_RESULT_PUBLIC.json"}),
 "runtime":("runtime",{"RUNTIME_BASE.json","RUNTIME_EXTRA.json"}),
 "documents":("docs",{"THEORY_ZH.md"})}


def identity(path):
    if path.is_symlink() or not path.is_file(): raise ValueError("ordinary_candidate_file")
    a=path.stat();raw=path.read_bytes();b=path.stat()
    fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
    if any(getattr(a,k)!=getattr(b,k) for k in fields): raise ValueError("unstable_candidate_file")
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--candidate",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    root=Path(args.candidate)
    if not root.is_absolute() or root.resolve()!=root: raise ValueError("canonical_candidate_root")
    bindings=json.loads((root/"source"/"SOURCE_BINDINGS.json").read_text())
    freeze=dict(schema="hepta.uniform-input.source-freeze.v1",candidate_imports=0,numerical_runs=0,
        source_only_at_freeze=True,runtime_stdlib_scope=692,machine_scope="not_established")
    for group,(directory,names) in GROUPS.items():
        path=root/directory
        if path.is_symlink() or path.resolve()!=path or set(p.name for p in path.iterdir())!=names:
            raise ValueError("closed_candidate_group:"+group)
        freeze[group]={name:identity(path/name) for name in sorted(names)}
        if group in ("references","inputs","runtime"):
            if set(bindings[group])!=names: raise ValueError("binding_members")
            for name,row in freeze[group].items():
                if any(row[k]!=bindings[group][name][k] for k in ("bytes","sha256")):
                    raise ValueError("original_binding:"+name)
    # No publication commit is invented. Its actual receipt is consumed by run_once.
    output=Path(args.output)
    if output.exists() or output.is_symlink(): raise ValueError("fresh_freeze_output")
    raw=(json.dumps(freeze,sort_keys=True,separators=(",",":"))+"\n").encode()
    with output.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if output.read_bytes()!=raw: raise ValueError("freeze_readback")
    print(json.dumps(dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                         candidate_imports=0,numerical_runs=0),sort_keys=True))


if __name__=="__main__": main()
