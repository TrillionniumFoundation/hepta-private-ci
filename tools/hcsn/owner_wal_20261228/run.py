"""Local, offline driver using the same source checks as the portable suffix."""
import argparse
from pathlib import Path
import importlib.util
import json
from package import HERE, PREVIOUS, load
from oracle import require, raw_digest


def owners(repo,agent,ctx):
    previous=repo/'tools/hcsn/owner_tick_20261228'
    dirs=[previous,previous.parent/'rust_consume_20261228',agent]
    return {name:next((folder/name).read_text() for folder in dirs if (folder/name).is_file())
            for name in ctx['EXPECTED']}


def run(repo,codex,previous=PREVIOUS):
    ctx=load(previous)
    loader=repo/'tools/hcsn/rust_consume_20261228/crates.py'
    require(raw_digest(loader.read_bytes()).hex()=='412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46','crate loader')
    spec=importlib.util.spec_from_file_location('pinned_loader',loader)
    crates=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(crates)
    pins=json.loads((repo/'research/hcsn_rust_consume_20261228/tree.json').read_bytes())
    files=owners(repo,codex/'hepta-agentd/src',ctx)
    ctx['run_wal']([codex],pins,{},files,ctx['guard'],crates.materialize,crates.cargo)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('codex_rs',type=Path)
    p.add_argument('--repo',type=Path,default=HERE.parents[2])
    p.add_argument('--previous',type=Path,default=PREVIOUS)
    args=p.parse_args()
    run(args.repo,args.codex_rs,args.previous)
