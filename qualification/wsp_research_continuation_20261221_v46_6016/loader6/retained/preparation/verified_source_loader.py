"""Deterministic loading of a small trusted, fully pinned source-byte bundle.
No SourceFileLoader, sys.path modification, cache read, bytecode write or file IO.
This is not a sandbox for untrusted Python; the caller owns resource/audit guards.
"""
import hashlib
import sys
from types import ModuleType


def load_verified_source_modules(specs, counts):
    """Verify/compile the full bundle, then execute in its fixed dependency order.

    Each spec has exactly name/origin/source/bytes/sha256. Source is bytes already
    read by the caller. On failure remove only names installed by this call;
    preexisting module identities are never replaced or removed. No automatic retry.
    """
    def need(ok, message):
        if not ok:
            raise ValueError(message)
    def mark(name):
        counts[name] = counts.get(name, 0) + 1
    need(type(counts) is dict, 'loader counts dictionary')
    mark('load_intents')
    created = []
    try:
        need(type(specs) is tuple and 0 < len(specs) <= 8, 'bounded fixed module tuple')
        seen, total, verified = set(), 0, []
        for spec in specs:
            mark('source_spec_intents')
            need(type(spec) is dict and set(spec) == {'name', 'origin', 'source', 'bytes', 'sha256'},
                 'closed source spec fields')
            name, origin, raw = spec['name'], spec['origin'], spec['source']
            need(type(name) is str and 0 < len(name) <= 64 and name.isascii()
                 and name.isidentifier() and name not in seen, 'closed distinct module name')
            need(name not in sys.modules, 'preexisting module collision')
            need(type(origin) is str and len(origin) <= 4096 and origin.startswith('/')
                 and '\x00' not in origin and origin.split('/')[-1] == name + '.py'
                 and all(x not in ('', '.', '..') for x in origin.split('/')[1:]),
                 'absolute canonical source origin')
            need(type(raw) is bytes and type(spec['bytes']) is int
                 and 0 < len(raw) == spec['bytes'] <= 1048576, 'complete source byte extent')
            expected = spec['sha256']
            need(type(expected) is str and len(expected) == 64
                 and all(c in '0123456789abcdef' for c in expected)
                 and hashlib.sha256(raw).hexdigest() == expected, 'complete source byte SHA')
            total += len(raw)
            need(total <= 1048576, 'total source byte cap')
            seen.add(name); verified.append((name, origin, raw, expected))
            mark('source_specs_verified')
        compiled = []
        for name, origin, raw, expected in verified:
            mark('compile_intents')
            code = compile(raw, origin, 'exec', dont_inherit=True, optimize=0)
            compiled.append((name, origin, code, expected))
            mark('compile_returns')
        loaded = {}
        for name, origin, code, expected in compiled:
            need(name not in sys.modules, 'module collision before install')
            module = ModuleType(name)
            module.__file__ = origin
            module.__package__ = ''
            module.__spec__ = None
            module.__loader__ = None
            module.__cached__ = None
            sys.modules[name] = module
            created.append(name)
            mark('modules_installed')
            mark('module_exec_intents')
            exec(code, module.__dict__)
            mark('module_exec_returns')
            need(sys.modules.get(name) is module and module.__name__ == name
                 and module.__file__ == origin and module.__package__ == ''
                 and module.__spec__ is None and module.__loader__ is None
                 and module.__cached__ is None, 'executed module identity unchanged')
            loaded[name] = module
        mark('load_returns')
        return loaded
    except BaseException:
        for name in reversed(created):
            existed = name in sys.modules
            sys.modules.pop(name, None)
            mark('failed_module_cleanup_steps')
            if existed:
                mark('failed_modules_removed')
        mark('load_failures')
        raise
