"""Replay both Calc engines on the same sealed development forecasts."""
from pathlib import Path
import argparse, hashlib, os, sys

HERE = Path(__file__).resolve().parent
PINS = {
    'rq_xcalc.py': '20b1c4bb564b4654416cd6f9f61f29577ad7c3512d3a691b1202427dd106a0b9',
    'calc_local.py': 'd9114867bfab337de38748ee2ccb60c88115421f408cc57d30be048f1dae7327',
}

def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    for k in ('run', 'archive', 'corpus', 'dest', 'data', 'sheet', 'clock', 'direct',
              'tools', 'legacy', 'deps', 'pack', 'calc', 'out'):
        parser.add_argument('--' + k, type=Path, required=True)
    a = parser.parse_args()
    a.split = 'dev'
    a.release = None
    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    a.expected = digest(HERE / 'r4q_lock.json')
    a.seal = digest(HERE / 'r4q_dev_seal.json')
    a.policy = digest(HERE / 'r4q_veto.json')
    for name, pin in PINS.items():
        if digest(a.calc / name) != pin:
            raise ValueError(name)
    sys.path[:0] = [str(p.resolve()) for p in
                    (HERE, a.legacy, a.sheet, a.direct, a.clock, a.tools, a.calc)]
    import r4q_calc_dev, r4q_calc_typed, rq_xcalc, calc_local
    for module in (rq_xcalc, calc_local):
        name = Path(module.__file__)
        if digest(name) != PINS[name.name]:
            raise ValueError('office dependency')
    a.out.mkdir(mode=0o700)
    for executor in (r4q_calc_dev, r4q_calc_typed):
        executor.inspect(a, a.out)
        name = executor.__name__ + '.json'
        if digest(a.out / name) != digest(HERE / name):
            raise ValueError('office aggregate mismatch ' + name)

if __name__ == '__main__':
    main()
