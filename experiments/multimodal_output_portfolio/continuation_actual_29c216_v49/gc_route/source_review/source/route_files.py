"""Same original custody primitives, with stricter new-output byte ceilings."""
import sys
from pathlib import Path
from rm_io import Files, need, parse, pin, same
import route_contract as C

class RouteFiles(Files):
    def put(self, name, raw):
        need(self.written+len(raw) <= C.DATA_CAP, 'Complete new evidence cap, no truncation')
        return super().put(name, raw)

    def archive(self):
        # All full pre-ZIP data are bounded. ZIP_STORED headers/names are finite.
        need(len(self.outputs) < 4090 and self.written <= C.DATA_CAP, 'Fixed archive inputs')
        result = super().archive()
        need(result['bytes'] <= C.ZIP_CAP, 'Complete new archive cap')
        return result

def source(files, root, expected):
    root = Path(root)
    raw = files.take_path(root/'SOURCE_MANIFEST.json', 2 << 20)
    need(pin(raw)['sha256'] == expected, 'Exact whole new source identity')
    doc = parse(raw); rows = doc['files']
    need(type(rows) is list and 1 <= len(rows) <= 96, 'Finite source closure')
    names = set(); result = {}; total = len(raw)
    for row in rows:
        files.budget.check()
        from pathlib import PurePosixPath
        name = row['path']; p = PurePosixPath(name)
        need(set(row) == {'path','bytes','sha256'} and type(name) is str
             and not p.is_absolute() and str(p) == name and '..' not in p.parts
             and '\\' not in name and name not in names, 'Safe unique declared source')
        names.add(name)
        got = files.read(root/name, 16 << 20, keep=False)
        same(got, {k:row[k] for k in ('bytes','sha256')}, 'Exact source file '+name)
        result[name] = got; total += got['bytes']
        need(total <= 8 << 20, 'Whole new source byte cap')
    found = set()
    for p in root.rglob('*.py'):
        files.budget.check(); need(not p.is_symlink(), 'No source alias')
        found.add(p.relative_to(root).as_posix())
        need(len(found) <= 64, 'Finite Python namespace')
    need(found == {n for n in names if n.endswith('.py')}, 'No undeclared Python source')
    return {'source_manifest_sha256':expected, 'members':result, 'bytes':total}

def environment(files):
    need(sys.version_info[:2] == (3,12), 'Explicit desktop Python 3.12 profile')
    # The selected venv symlink is not mislabeled as a single-link binary file.
    executable = Path(sys.executable)
    need(str(executable) == C.PYTHON, 'Actual selected interpreter invocation')
    resolved = executable.resolve(strict=True)
    binary = files.read(resolved, 64 << 20, keep=False)
    import numpy as np
    need(np.dtype('<f8').itemsize == 8, 'Explicit little-endian binary64 arrays')
    return {'selected_python_path':str(executable), 'resolved_binary_path':str(resolved),
        'resolved_binary':binary, 'python_version':sys.version,
        'numpy_version':np.__version__, 'numpy_module_path':str(Path(np.__file__).resolve()),
        'old_whole_inventory_equality_asserted':False,
        'installed_environment_is_root_admission_not_new_preparation':True}
