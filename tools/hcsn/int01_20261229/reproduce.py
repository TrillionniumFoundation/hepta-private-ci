"""Offline local rerun. Supply an explicit codex-rs root for the exact base."""
from pathlib import Path
import argparse
from emit import template
import importlib.util
import json
from check import inspect_tree,verify_execution
from port import BASE,RECORD,need
import job


def helper(repo):
    path=repo/'tools/hcsn/rust_consume_20261228/crates.py'
    need(job.sha(path.read_bytes())=='412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46',
         'unexpected assembly helper')
    spec=importlib.util.spec_from_file_location('selected_crates',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.materialize


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('codex_rs',type=Path)
    p.add_argument('stage',choices=('INT','LEARN','COLD'))
    a=p.parse_args()
    folder=RECORD/a.stage
    tree=json.loads((folder/'TREE.json').read_bytes())
    patch=(folder/'COMMON.patch').read_bytes()
    _,names,_=inspect_tree(tree,patch,a.stage!='INT',a.stage=='COLD')
    # The pinned three-crate materializer is the only injected function. The two
    # modules come from this directory and generate the same offline test job.
    namespace={'materialize':helper(a.repo)}
    exec(compile(template(True),'common-cell-local','exec'),namespace)
    row=namespace['run_isolated'](BASE,tree,patch,[a.codex_rs],{})
    verify_execution(row,tree,names)
    expected=json.loads((RECORD/(a.stage+'.json')).read_bytes())
    for key in ['tree_index','patch','source_manifest','new_and_related','counts','all_names_sha256']:
        need(expected[key]==row[key],key)
    print(json.dumps(row,indent=2,sort_keys=True))
