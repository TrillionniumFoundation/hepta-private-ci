"""Confined source admission before numerical module imports."""
from pathlib import Path
import sys
import gh_contract as R
import gh_io as io

def configure(root, source_sha):
    root = Path(root).resolve(strict=True)
    own = io.source_inventory(root, source_sha, R.SOURCE_CAP)
    expected = {p.stem: p for p in (root / 'source').glob('*.py')}
    for name, path in expected.items():
        m = sys.modules.get(name)
        if m is not None and Path(getattr(m, '__file__', '')).resolve() != path.resolve():
            raise ValueError('Conflicting new module ' + name)
    sys.path.insert(0, str(root / 'dependencies/gc/source'))
    import gc_bootstrap
    inherited = gc_bootstrap.configure(root / 'dependencies/gc', R.GC_SOURCE)
    sys.path.insert(0, str(root / 'source'))
    sys.dont_write_bytecode = True
    return {'own': own, 'inherited': inherited, 'candidate_imports_by_bootstrap': 0}
