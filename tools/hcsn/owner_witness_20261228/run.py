"""Use an already available pinned three-crate tree and the existing owner example."""
from pathlib import Path
import argparse
import importlib.util
import json

from build import EXPECTED, verify, wdigest
from trial import run_checked

HERE=Path(__file__).resolve().parent


def sources(repo, agent):
    owner=repo/'tools/hcsn/owner_tick_20261228'
    dirs=[owner,owner.parent/'rust_consume_20261228',agent]
    return {name:next((d/name).read_text() for d in dirs if (d/name).is_file()) for name in EXPECTED}


def launch(repo, source):
    helper=repo/'tools/hcsn/rust_consume_20261228/crates.py'
    verify(wdigest(helper.read_bytes())=='412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46','loader')
    spec=importlib.util.spec_from_file_location('pinned_crates',helper)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pins=json.loads((repo/'research/hcsn_rust_consume_20261228/tree.json').read_bytes())
    files=sources(repo,source/'hepta-agentd/src')
    run_checked([source],pins,{},files,(HERE/'guard.rs').read_text(),mod.materialize,mod.cargo)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('codex_rs',type=Path)
    p.add_argument('--repo',type=Path,default=HERE.parents[2])
    args=p.parse_args()
    launch(args.repo,args.codex_rs)
