"""Replay sealed studies without modifying their source-pinned absolute paths."""
import argparse
import importlib
import json
from pathlib import Path
import tarfile
import hashlib

import run_study


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('round', choices=('1', '2'))
    parser.add_argument('mode', choices=('fit', 'confirm', 'numerical'))
    parser.add_argument('--inputs', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    module = run_study if args.round == '1' else importlib.import_module('round2')
    protocol_name = 'PROTOCOL.json' if args.round == '1' else 'ROUND2_PROTOCOL.json'
    protocol = json.loads((Path(__file__).parent / protocol_name).read_text())
    if args.mode == 'numerical':
        result = module.numerical() if args.round == '1' else module.gradient_check()
        print(json.dumps(result, indent=2))
        return
    if args.inputs is None:
        parser.error('--inputs is required for fitting or confirmation')
    run_study.SOURCES = {seed: args.inputs / f'basis-parent-{seed}.tar'
                         for seed in run_study.SEEDS}
    for seed, source in run_study.SOURCES.items():
        with tarfile.open(source, 'r') as archive:
            checkpoint = archive.extractfile('parent.pt').read()
        actual = hashlib.sha256(checkpoint).hexdigest()
        if actual != protocol['inputs'][str(seed)]['parent.pt']:
            raise ValueError(('parent checkpoint identity', seed))
    getattr(module, args.mode)(protocol, args.output)


if __name__ == '__main__':
    main()
