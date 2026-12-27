"""Pinned existing Python/NumPy environment; no SciPy or encoder import."""
import json
from pathlib import Path
import sys
from actor72_io import read, record, save, identity
import natural400_runtime as runtime


def before(source, output):
    raw = read(Path(source)/'bindings/ENVIRONMENT_LOCK.json', 65536)
    lock = json.loads(raw)
    observed = runtime.preflight(lock)
    save(Path(output)/'ENVIRONMENT_PREFLIGHT_RETURN.json', observed)
    runtime.locked_files(lock)
    import numpy as np
    actual = runtime.before(lock, np)
    save(Path(output)/'ENVIRONMENT_BEFORE_RETURN.json', actual)
    return {'lock': lock, 'lock_record': identity(raw), 'before': actual}


def after(state, output):
    actual = runtime.after(state['lock'], state['before'])
    save(Path(output)/'ENVIRONMENT_AFTER_RETURN.json', actual)
    return actual


def imported_source_files(source, files):
    source = Path(source).resolve(); found = {}
    for name, module in sorted(sys.modules.copy().items()):
        path = getattr(module, '__file__', None)
        if path is None:
            continue
        p = Path(path).resolve()
        if p.is_relative_to(source):
            rel = p.relative_to(source).as_posix()
            if rel not in files or record(p, 1 << 20) != files[rel]:
                raise ValueError('Every actual research import belongs to the frozen source manifest')
            found[name] = {'relative': rel, **files[rel]}
    forbidden = ('torch', 'transformers', 'scipy')
    if any(any(n == x or n.startswith(x + '.') for x in forbidden) for n in sys.modules):
        raise ValueError('No new encoder, external optimizer, or SciPy process in this profile')
    return {'files': found, 'imports_recorded_after_execution': True,
            'whole_OS_prehash_claimed': False, 'encoder_imported': False}
