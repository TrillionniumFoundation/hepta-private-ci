"""One real CPU trial. The harness terminates its own temporary supervisor at the test barrier."""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

from emit import REPO,program
from pack import owners
from archive import read


def launch(codex,models,supplement):
    sys.path.insert(0,str(REPO))
    from tools.hcsn.device_readout_20261228.package import pins as profile
    from tools.hcsn.rust_consume_20261228.exercise import basis,prepare,panel_input,quant,SIZES,dig
    loader=REPO/'tools/hcsn/rust_consume_20261228/crates.py'
    read(loader,'412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46')
    spec=importlib.util.spec_from_file_location('frozen_loader',loader)
    crates=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(crates)
    source=program(models).encode()
    ns={'portable':source}
    exec(source,ns)
    tree=json.loads((REPO/'research/hcsn_rust_consume_20261228/tree.json').read_bytes())
    ns.update(roots=[codex],pins=tree,provided={},files=owners(REPO,codex/'hepta-agentd/src',ns),
              materialize=crates.materialize,cargo=crates.cargo)
    record=profile(models,supplement/'drive',REPO/'research/hcsn_brier_guard_20261228/reserve/panel.json','0.1B')
    helpers=dict(basis=basis,prepare=prepare,panel_input=panel_input,quant=quant,SIZES=SIZES,dig=dig)
    ns['isolated']('0.1B',[record],ns['power_run'],helpers)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('codex_rs','models','supplement'):
        p.add_argument(field,type=Path)
    a=p.parse_args()
    launch(a.codex_rs,a.models,a.supplement)
