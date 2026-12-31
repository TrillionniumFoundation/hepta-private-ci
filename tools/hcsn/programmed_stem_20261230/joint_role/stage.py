from pathlib import Path
import os,sys,subprocess,json,tempfile
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(E/'joint_rust'),str(E/'neuron_consumer')]
import build as B
from reproduce import weights,independent,identity,PAGE,Q
def init(tree,source):
    from contextlib import redirect_stdout
    with redirect_stdout(sys.stderr):
        B.prepare(tree,source)
    extra='codex-hepta-infer-core = { path = "hepta-infer-core" }\n'
    (tree/'Cargo.toml').write_text(B.CARGO.replace('[dependencies]\n','[dependencies]\n'+extra))
    old=(B.ROOT/'Cargo.lock').read_text()
    start='name = "neuron-consumer"\nversion = "0.0.1"\ndependencies = [\n'
    assert old.count(start)==1
    (tree/'Cargo.lock').write_text(old.replace(start,start+' "codex-hepta-infer-core",\n'))
    B.cargo(tree,'build','--locked','--quiet')
