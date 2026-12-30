"""Emit a single offline JSON decision with all available modality subsets."""
import argparse
import json
from pathlib import Path
import sys
import wave

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from digit_pipeline.pipeline import ENGINE, Pipeline, Record, read_wave, log_new


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True,help='directory containing optdigits.tra')
    p.add_argument('--weights',type=Path,default=ENGINE/'weights',help='directory containing paired.npz')
    p.add_argument('--pen',type=Path,help='JSON array of 8 xy pairs in [0,100]')
    p.add_argument('--optical',type=Path,help='JSON array of 8 x 8 block counts in [0,16]')
    p.add_argument('--voice',type=Path,help='8000 Hz mono PCM16 WAV')
    p.add_argument('--demo',type=int,metavar='INDEX',help='use a label-aware diagnostic row from 0 through 499')
    p.add_argument('--control',default='aligned',help='demo only, e.g. shift_voice')
    p.add_argument('--log-dir',type=Path,help='create a new directory for independent JSONL evidence')
    args = p.parse_args()
    files = any([args.pen,args.optical,args.voice])
    if files == (args.demo is not None):
        p.error('use either sensor inputs or one demo row')
    if args.demo is not None:
        from digit_pipeline.panel import CONTROLS, panel, placement, record_at
        if not 0<=args.demo<500 or args.control not in CONTROLS:
            p.error('invalid demo index or control')
        rows,meta = panel(args.data)
        record = record_at(rows,placement(meta,args.control),args.demo)
    else:
        if args.control != 'aligned':
            p.error('control applies only to demo rows')
        load = lambda path:json.loads(path.read_text()) if path else None
        record = Record(load(args.pen),load(args.optical),read_wave(args.voice) if args.voice else None)
    pipeline = Pipeline(args.data,args.weights)
    result = pipeline(record)
    if args.log_dir:
        log_new(args.log_dir,[result])
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))


if __name__=='__main__':
    try:
        main()
    except (ValueError, OSError, wave.Error, EOFError) as exc:
        print(json.dumps(dict(authority='DENY_ALL',executed=False,hcu1=None,
                              error=str(exc)),sort_keys=True),file=sys.stderr)
        raise SystemExit(2) from None
