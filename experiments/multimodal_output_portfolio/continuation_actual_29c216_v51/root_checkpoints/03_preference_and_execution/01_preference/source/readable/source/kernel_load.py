"""Load only the ten exact arithmetic files from reviewed f3148.

This function is for a future root-owned mathematical evaluation. The author
does not invoke it, or any imported arithmetic function, during source review.
"""
import hashlib
import importlib
import json
from pathlib import Path
import sys

KERNEL_SHA = 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773'
NAMES = ('__init__', 'profile', 'words', 'dyadic', 'de_math', 'contract',
         'math_cells', 'records', 'evaluate', 'compare')


def load():
    root = Path(__file__).resolve().parents[1] / 'dependencies/kernel'
    raw = (root / 'PARENT_SOURCE_MANIFEST.original.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != KERNEL_SHA:
        raise ValueError('Exact original reviewed kernel manifest')
    manifest = json.loads(raw)['files']
    wanted = {'strict_n2/' + name + '.py' for name in NAMES}
    actual = {str(p.relative_to(root)) for p in (root / 'strict_n2').iterdir()
              if p.is_file() or p.is_symlink()}
    if actual != wanted:
        raise ValueError('Only the ten explicit arithmetic source files')
    for relative in wanted:
        path = root / relative
        if path.is_symlink():
            raise ValueError('No substituted arithmetic source link')
        body = path.read_bytes()
        if {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()} != manifest[relative]:
            raise ValueError('Whole original arithmetic source identity: ' + relative)
    for name, module in tuple(sys.modules.items()):
        if name == 'strict_n2' or name.startswith('strict_n2.'):
            path = Path(getattr(module, '__file__', '')).resolve()
            if path.parent != (root / 'strict_n2').resolve():
                raise ValueError('A different strict_n2 package is already imported')
    sys.path.insert(0, str(root))
    return {name: importlib.import_module('strict_n2' if name == '__init__'
                                          else 'strict_n2.' + name) for name in NAMES}
