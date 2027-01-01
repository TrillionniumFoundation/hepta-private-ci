"""Select the explicit module producer's repository namespace imports.

An earlier namespace directory does not override a later regular Python
package. Refuse that ambiguity before importing experiment or tool code and
pin the namespace paths used by this explicit repository-installed profile.
This is not an attestation of the interpreter or arbitrary Python execution.
"""
from __future__ import annotations

from importlib.machinery import ModuleSpec, NamespaceLoader, PathFinder, SourceFileLoader
from importlib.util import module_from_spec
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
NAMES = ('tools', 'experiments', 'experiments.hia_compiler_modules_v5_install',
         'experiments.hia_compiler_modules_v5_worker')


def reject(message):
    raise ValueError('E_HIA_MODULE_IMPORT: ' + message)


def namespace_path(name):
    directory = ROOT.joinpath(*name.split('.'))
    if not directory.is_dir() or directory.resolve(strict=True) != directory:
        reject('repository namespace directory differs: ' + name)
    if (directory / '__init__.py').exists():
        reject('the selected repository profile requires namespace packages: ' + name)
    return str(directory)


def check_namespace_spec(spec, name, expected, *, loaded=False):
    allowed_loader = spec is not None and (spec.loader is None or
        loaded and type(spec.loader) is NamespaceLoader)
    if (type(spec) is not ModuleSpec or spec.name != name or not allowed_loader
            or spec.origin is not None
            or set(spec.submodule_search_locations or ()) != {expected}):
        reject('foreign or ambiguous namespace resolution: ' + name)


def check_loaded(name, module):
    if type(module) is not ModuleType:
        reject('cached repository module has an unexpected type: ' + name)
    expected = ROOT.joinpath(*name.split('.'))
    spec = getattr(module, '__spec__', None)
    filename = getattr(module, '__file__', None)
    if filename is None:
        check_namespace_spec(spec, name, namespace_path(name), loaded=True)
        if set(getattr(module, '__path__', ())) != {str(expected)}:
            reject('cached namespace search path differs: ' + name)
        return
    path = Path(filename)
    valid_files = (expected.with_suffix('.py'), expected / '__init__.py')
    if (path not in valid_files or not path.is_file() or path.resolve(strict=True) != path
            or type(spec) is not ModuleSpec or spec.name != name or spec.origin != str(path)
            or type(spec.loader) is not SourceFileLoader or spec.loader.path != str(path)):
        reject('cached module did not originate in the selected repository: ' + name)


def select_repository_namespaces():
    selected = {}
    for name in NAMES:
        expected = namespace_path(name)
        if '.' not in name:
            spec = PathFinder.find_spec(name, sys.path)
            check_namespace_spec(spec, name, expected)
            selected[name] = spec
    # A correct fresh spec cannot override an already cached foreign module.
    # Check every cached descendant before changing any namespace selection.
    for name, module in tuple(sys.modules.items()):
        if name in ('tools', 'experiments') or name.startswith(('tools.', 'experiments.')):
            check_loaded(name, module)
    for name in NAMES:
        expected = namespace_path(name)
        if name not in selected:
            # PathFinder constructs nested namespace specs using the already
            # selected parent. The parent is a no-code namespace, never a
            # package initializer executed to discover the child.
            spec = PathFinder.find_spec(name, [namespace_path(name.rsplit('.', 1)[0])])
            check_namespace_spec(spec, name, expected)
        else:
            spec = selected[name]
        module = sys.modules.get(name)
        if module is None:
            module = module_from_spec(spec)
            sys.modules[name] = module
        # Use one fixed ordinary path, not a dynamically extending _NamespacePath.
        module.__path__ = [expected]
        module.__spec__.submodule_search_locations = [expected]


def check_repository_imports():
    """Recheck the selected paths and actual cached origins without executing code."""
    for name in NAMES:
        if name not in sys.modules:
            reject('selected namespace is missing: ' + name)
    for name, module in tuple(sys.modules.items()):
        if name in ('tools', 'experiments') or name.startswith(('tools.', 'experiments.')):
            check_loaded(name, module)
