"""Run exactly one experiment locally using the same checked fragments as the portable suffix."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
from pack import REPO, SIZES, formulate, owners
from archive import read


def launch(size,codex,models,supplement):
    sys.path.insert(0,str(REPO))
    from tools.hcsn.device_readout_20261228.package import pins as profile
    from tools.hcsn.rust_consume_20261228.exercise import basis,prepare,panel_input,quant,SIZES,dig
    helper=REPO/'tools/hcsn/rust_consume_20261228/crates.py'
    read(helper,'412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46')
    spec=importlib.util.spec_from_file_location('pinned_crates',helper)
    native=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    _,ns,_=formulate(size,models)
    pins=json.loads((REPO/'research/hcsn_rust_consume_20261228/tree.json').read_bytes())
    ns.update(roots=[codex],pins=pins,provided={},files=owners(REPO,codex/'hepta-agentd/src',ns),
              materialize=native.materialize,cargo=native.cargo)
    record=profile(models,supplement/'drive',REPO/'research/hcsn_brier_guard_20261228/reserve/panel.json',size)
    tools=dict(basis=basis,prepare=prepare,panel_input=panel_input,quant=quant,SIZES=SIZES,dig=dig)
    ns['isolated'](size,[record],ns['bridge_trial' if size=='0.1B' else 'run_physical'],tools)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('size',choices=SIZES)
    for k in ('codex_rs','models','supplement'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    launch(a.size,a.codex_rs,a.models,a.supplement)
