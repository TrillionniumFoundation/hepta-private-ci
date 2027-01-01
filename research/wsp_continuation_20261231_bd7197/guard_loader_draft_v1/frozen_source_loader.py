"""Draft: compile only frozen source bytes; keep the existing open guard enabled."""
import hashlib
import importlib.machinery
import importlib.util
from pathlib import Path
import sys
from types import MappingProxyType


class FrozenSourceLoader(importlib.machinery.SourceFileLoader):
    def __init__(self, fullname, path, expected_sha256):
        source = Path(path)
        if not source.is_absolute() or source.is_symlink():
            raise ValueError("An absolute, non-symlink source path is required")
        if source.resolve(strict=True) != source:
            raise ValueError("The source path must already be canonical")
        if len(expected_sha256) != 64 or any(c not in "0123456789abcdef" for c in expected_sha256):
            raise ValueError("A lowercase SHA-256 identity is required")
        super().__init__(fullname, str(source))
        self.expected_sha256 = expected_sha256

    def get_code(self, fullname):
        if fullname != self.name or sys.flags.optimize:
            raise ImportError("Frozen import identity or assertion mode changed")
        source = Path(self.path)
        if source.is_symlink() or source.resolve(strict=True) != source:
            raise ImportError("Frozen source path changed")
        # SourceFileLoader.get_data issues an audited source-file open.
        # No bytecode-cache path is consulted or added to the input allowlist.
        data = self.get_data(self.path)
        if hashlib.sha256(data).hexdigest() != self.expected_sha256:
            raise ImportError("Frozen source bytes changed")
        return compile(data, self.path, "exec", dont_inherit=True, optimize=0)


class FrozenSourceFinder:
    def __init__(self, package, descriptors):
        if not package or not all(part.isidentifier() for part in package.split(".")):
            raise ValueError("An explicit package namespace is required")
        self.package = package
        copied = {}
        for name, descriptor in descriptors.items():
            if name != package and not name.startswith(package + "."):
                raise ValueError("Descriptor lies outside the explicit package")
            if not all(part.isidentifier() for part in name.split(".")):
                raise ValueError("Invalid module name")
            path, expected_sha256 = descriptor
            loader = FrozenSourceLoader(name, path, expected_sha256)
            copied[name] = (loader.path, expected_sha256)
        if package not in copied or Path(copied[package][0]).name != "__init__.py":
            raise ValueError("The explicit package initializer is required")
        self.descriptors = MappingProxyType(copied)

    def find_spec(self, fullname, path=None, target=None):
        if fullname not in self.descriptors:
            if fullname == self.package or fullname.startswith(self.package + "."):
                raise ModuleNotFoundError("Unregistered module in frozen package: " + fullname)
            return None
        filename, expected_sha256 = self.descriptors[fullname]
        loader = FrozenSourceLoader(fullname, filename, expected_sha256)
        is_package = Path(filename).name == "__init__.py"
        return importlib.util.spec_from_file_location(
            fullname, filename, loader=loader,
            submodule_search_locations=[str(Path(filename).parent)] if is_package else None
        )


def install_source_only_finder(package, descriptors):
    if any(name == package or name.startswith(package + ".") for name in sys.modules):
        raise RuntimeError("Frozen package was already imported")
    finder = FrozenSourceFinder(package, descriptors)
    sys.meta_path.insert(0, finder)
    return finder
