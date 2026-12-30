from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import clock
import compile as C


def run(here,collect=False):
    raw=(HERE/'elapsed.rs').read_bytes()
    output=C.drive(here,raw)
    clock.verify(output,collect)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--source',type=Path,help='local checkout containing codex-rs')
    group.add_argument('--fetch',action='store_true',help='fixed public blobs only')
    args=p.parse_args()
    with TemporaryDirectory(dir=HERE) as folder:
        here=Path(folder)
        C.init(here,args.source)
        run(here)
