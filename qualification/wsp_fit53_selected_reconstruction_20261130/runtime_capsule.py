"""Read-only full current runtime provenance; no array/solver/model operations."""
import contextlib
import hashlib
import importlib.machinery
import io
import json
import os
import resource  # Included by both metadata and scientific processes before mapping.
from pathlib import Path
import sys
import zlib


def file_pin(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def mapped_files():
    """Hash unique current file-backed mappings, without unstable addresses."""
    paths = {}
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts = line.split(maxsplit=5)
        if len(parts) != 6 or not parts[5].startswith("/"):
            continue
        if parts[5].endswith(" (deleted)"):
            raise ValueError("mapped file no longer available for provenance")
        path = Path(parts[5]).resolve()
        previous = paths.setdefault(path.name, path)
        if previous != path:
            raise ValueError("ambiguous mapped binary basename")
    return {name: file_pin(paths[name]) for name in sorted(paths)}


def zlib_provenance(observed, mappings):
    spec = getattr(zlib, "__spec__", None)
    if spec is None or spec.name != "zlib" or sys.modules.get("zlib") is not zlib:
        raise ValueError("actual zlib module spec")
    executable = file_pin(Path(sys.executable).resolve())
    if executable["sha256"] != observed["python_executable_sha256"]:
        raise ValueError("zlib interpreter differs from observed numeric interpreter")
    runtime = {name: pin for name, pin in mappings.items()
               if name.startswith("libpython") or name.startswith("libz.so")}
    common = dict(module="zlib", spec_origin=spec.origin,
        python_executable=executable, linked_python_and_zlib_files=runtime,
        builtin_name_present="zlib" in sys.builtin_module_names,
        standalone_libz_mapping_observed=any(n.startswith("libz.so") for n in runtime))
    if spec.origin == "built-in":
        if (not common["builtin_name_present"]
                or getattr(zlib, "__file__", None) is not None
                or spec.loader is not importlib.machinery.BuiltinImporter
                or zlib.__loader__ is not spec.loader):
            raise ValueError("inconsistent built-in zlib provenance")
        return dict(common, kind="BUILTIN", loader="BuiltinImporter",
            extension_file=None,
            scope="Built-in module tied to this interpreter and all actual mapped files; no invented extension pathname or unobserved static-link claim.")
    path = getattr(zlib, "__file__", None)
    if (common["builtin_name_present"] or not isinstance(path, str)
            or not isinstance(spec.origin, str)
            or not isinstance(spec.loader, importlib.machinery.ExtensionFileLoader)
            or zlib.__loader__ is not spec.loader
            or Path(path).resolve() != Path(spec.origin).resolve()):
        raise ValueError("inconsistent dynamic zlib provenance")
    return dict(common, kind="EXTENSION", loader="ExtensionFileLoader",
        extension_file=file_pin(path),
        scope="Observed complete dynamic extension and all actual mapped files.")


def capture(np, linalg_extension, fresh_io, reader_path, reader_sha, writer_sha):
    """The exact same complete capsule path is used by metadata and science."""
    observed = fresh_io.runtime_record(reader_path, reader_sha)
    if np.__version__ != "2.3.5" or len(list(Path("/proc/self/task").iterdir())) != 1:
        raise ValueError("fixed NumPy2.3.5 and no hidden science threads")
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream):
        np.__config__.show()
    mappings = mapped_files()
    libraries = {name: pin for name, pin in mappings.items()
                 if any(k in name.lower() for k in
                        ("openblas", "libblas", "lapack", "gfortran", "quadmath"))}
    return dict(schema="hepta-selected-rebuild-current-runtime-v2",
        numeric=observed, linalg_extension=file_pin(linalg_extension.__file__),
        blas_libraries=libraries, numpy_configuration=stream.getvalue(),
        mapped_files=mappings, zlib_provenance=zlib_provenance(observed, mappings),
        zlib_compile_version=zlib.ZLIB_VERSION, zlib_runtime_version=zlib.ZLIB_RUNTIME_VERSION,
        gzip_writer_source_sha256=writer_sha,
        writer_scope="Original CPython3.12.14 gzip.py source under this current interpreter/zlib; not the old runtime")


def commitment(capsule):
    normalized = dict(capsule, numeric={k: v for k, v in capsule["numeric"].items()
                                       if k != "mxcsr_hex"})
    raw = (json.dumps(normalized, sort_keys=True, separators=(",", ":"),
                      allow_nan=False)+"\n").encode()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
