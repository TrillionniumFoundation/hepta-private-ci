"""Explicit local dependency admission. Not invoked by the source review."""
from pathlib import Path
import hashlib
import importlib.util
import sys

PINS = {
    'action_ce_intervals.py': (10406, 'c5bdcc79d8f3de0c5a61bb7ed599642437dbdcdab62ed31d51e94d9759e96a37'),
    'action_ce_error_bounds.py': (6663, '5c2e8546d5aaf421f660ccd6b338c60f9ce1f13bb0f781a44da75817324cac55'),
}


def load_frozen_backends():
    """Call once, then reuse the admitted modules explicitly in both modes.

    Only exact local stdlib-only definitions are loaded. There is no model,
    target, scientific job, cache restoration, or external download here.
    """
    directory = Path(__file__).resolve().parent.parent / 'dependencies'
    modules, records = {}, {}
    for filename, expected in PINS.items():
        path = directory / filename
        raw = path.read_bytes()
        if (len(raw), hashlib.sha256(raw).hexdigest()) != expected:
            raise ValueError('frozen dependency identity mismatch: ' + filename)
        name = '_ndu_multilayer_ce_' + expected[1]
        if name in sys.modules:
            raise ValueError('backend already loaded; reuse the admitted module explicitly')
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module  # Required by the frozen dataclass definition.
        try:
            spec.loader.exec_module(module)
        except BaseException:
            del sys.modules[name]
            raise
        after = path.read_bytes()
        if after != raw:
            raise ValueError('dependency changed during definition loading')
        modules[filename] = module
        records[filename] = dict(path=str(path), bytes=expected[0], sha256=expected[1],
                                 definitions_loaded=True, API_functions_called=0)
    return (modules['action_ce_intervals.py'], modules['action_ce_error_bounds.py'],
            dict(schema='ndu.multilayer-ce.backend-admission.v1', files=records,
                 model_target_native_calls=0, numerical_API_calls=0))
