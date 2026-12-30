"""Compile the pinned Rust modules and run only in an owned empty temporary directory."""
from pathlib import Path
import argparse,json,subprocess,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import build as B
import check


def run(tree):
    B.need(B.digest((tree/'Cargo.lock').read_bytes())==B.digest((ROOT/'Cargo.lock').read_bytes()))
    for src,dest in [('driver.rs','main.rs'),('adapter.rs','adapter.rs')]:
        (tree/'src'/dest).write_bytes((ROOT/src).read_bytes())
    B.cargo(tree,'build','--locked','--quiet')
    with B.TemporaryDirectory(dir=tree) as trial:
        raw=subprocess.check_output([tree/'target/debug/neuron-consumer'],cwd=trial)
    return json.loads(raw)


def verify(build):
    actual=run(build)
    expected=json.loads((ROOT/'RESULTS.json').read_bytes())['run']
    for left,right in zip(actual['panels'],expected['panels'],strict=True):
        for metric in ('min_signed_feature','max_mass_error','min_probability'):
            B.need(abs(left[metric]-right[metric])<=1e-12)
            left[metric]=right[metric]
    B.need(actual==expected)
    check.verify(actual)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--source',type=Path,help='parent of codex-rs in the pinned checkout')
    group.add_argument('--fetch',action='store_true',help='read only the fixed public source files')
    args=p.parse_args()
    check.lock(False)
    with B.TemporaryDirectory(dir=ROOT) as tmp:
        tree=Path(tmp)
        B.prepare(tree,args.source)
        verify(tree)
