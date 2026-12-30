from pathlib import Path
import argparse,sys,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from neuron_task import check,compile as C,events as E,interaction as I


def run(here):
    check.lock(False)
    frames,meta,_=E.packets()
    native=C.native(here,(ROOT/'task.rs').read_bytes(),frames)
    check.save('NATIVE',False,lock=check.lock(False),native=native)
    actions=E.decisions(meta,native['classes'],0,frames)
    ui=I.launch([x for x in actions if x['status']=='draft'])
    check.validate(native,ui)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--source',type=Path,help='local checkout containing codex-rs')
    group.add_argument('--fetch',action='store_true',help='fixed public sources')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        work=Path(folder)
        C.init(work,args.source)
        run(work)
