"""One isolated build and six real role streams. The prior source pin is mandatory."""
import argparse,tempfile
from pathlib import Path
import build
import reader
import score
import sensor


def replay(source,home):
    reader.lock()
    with tempfile.TemporaryDirectory(dir=sensor.ROOT) as folder:
        here=Path(folder)
        build.prepare(here,source)
        exe=build.compile_native(here)
        reader.collect(exe,here,home)
        score.collect(home,here)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--source',type=Path)
    mode.add_argument('--fetch',action='store_true')
    parser.add_argument('--data',type=Path,required=True)
    args=parser.parse_args()
    replay(args.source,args.data)
