"""Run the frozen numerical panels and retain every panel outcome."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import mpmath as mp
import numpy as np

from .bounds import bank_drift, common_input_drift, weight_drift
from .reference_panels import extremal_panel, high_precision_panel, random_panel
from .stem_panel import full_stem_panel

ROOT = Path(__file__).resolve().parent
MODEL = ROOT.parent / "leased_stem_20261230/model.py"
EXPECTED_MODEL = "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b"


def sources():
    paths = list(ROOT.glob("*.py")) + list(ROOT.glob("*.md"))
    paths += [MODEL, MODEL.with_name("hia_kernel.py"), MODEL.with_name("affine_step.hepta"),
              ROOT.parent / "theta_memory_20261229/memory.py",
              ROOT.parent / "foundation_20261227/artifacts.py",
              ROOT.parent / "direct_stem_20261227/program.py",
              ROOT.parent / "direct_stem_20261227/source_profiles.py",
              ROOT.parent / "direct_stem_20261227/upstream/config.py",
              ROOT.parent / "direct_stem_20261227/upstream/model.py"]
    return {str(p.relative_to(ROOT.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(set(paths))}


def invalid_panel():
    calls = []
    for rate in (0., -1., math.inf, -math.inf, math.nan, True):
        calls.append(('rate:'+str(rate), lambda r=rate: common_input_drift(r, 1.)))
    for value in (-1., math.inf, math.nan, True):
        calls.append(('time:'+str(value), lambda t=value: common_input_drift(1., 2., t)))
    for value in (-.1, 1.1, math.nan, True):
        calls.append(('initial:'+str(value), lambda x=value: common_input_drift(1., 2., initial=x)))
    for old, new in (([], []), ([1.], [.5, .5]), ([0., 1.], [.5, .5]),
                     ([.5, .5], [.6, .6]), ([math.nan], [1.])):
        calls.append(('weights:'+repr((old, new)), lambda a=old, b=new: weight_drift(a, b)))
    calls += [('mode_count', lambda: bank_drift([1.], [1., 2.], [1.], [.5, .5])),
              ('mode_cap', lambda: bank_drift([1.]*4097, [1.]*4097, [1/4097]*4097, [1/4097]*4097))]
    records = []
    for case, call in calls:
        try:
            call()
        except (ValueError, TypeError):
            records.append(dict(case=case, rejected=True, passed=True))
        else:
            records.append(dict(case=case, rejected=False, passed=False))
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    before, started = sources(), time.perf_counter()
    if hashlib.sha256(MODEL.read_bytes()).hexdigest() != EXPECTED_MODEL:
        raise ValueError('the frozen leased model source changed')
    result = dict(schema='hepta.normalized-spectrum-drift.v1', sources_before=before,
                  environment=dict(python=sys.version, numpy=np.__version__, mpmath=mp.__version__,
                                   platform=platform.platform(), machine=platform.machine()),
                  optimizer_updates=0, hia_calls=0,
                  scope='FIXED_SPECTRA_REPLAY_AND_REAL_FORMULA_NUMERICAL_QUALIFICATION')
    for name, function in [('high_precision', high_precision_panel), ('extremal', extremal_panel),
                           ('random_history', random_panel), ('full_stem', full_stem_panel),
                           ('invalid', invalid_panel)]:
        begin = time.perf_counter()
        try:
            result[name] = function()
        except Exception as error:
            result[name] = dict(error_type=type(error).__name__, error=str(error),
                                incomplete=True, passed=False)
        result.setdefault('timings_seconds', {})[name] = time.perf_counter()-begin
    result['sources_after'] = sources()
    result['source_unchanged'] = before == result['sources_after']
    result['elapsed_seconds'] = time.perf_counter()-started
    checks = []
    for name in ['high_precision', 'extremal', 'random_history', 'full_stem', 'invalid']:
        panel = result[name]
        checks.extend(panel.get('records', [panel]) if isinstance(panel, dict) else panel)
    result['actual_forward_calls'] = result['full_stem'].get('accepted_forward_calls')
    result['checks'] = dict(passed=sum(bool(x.get('passed')) for x in checks), total=len(checks))
    result['status'] = 'passed' if result['source_unchanged'] and all(x.get('passed') for x in checks) else 'failed'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: result[k] for k in ['status', 'checks', 'actual_forward_calls', 'elapsed_seconds']}))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
