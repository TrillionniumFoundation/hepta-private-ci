"""Locked local module sources over the existing typed HIA native graph.

This loader has no network resolver, search path, version solver or implicit
imports. The operator supplies a directory and native graph. An ordered
manifest names every source and contract; the graph still owns symbol
resolution and the independent Core verifier still admits the linked result.
"""
from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import re
import stat

from .hia_module_interface import (
    TARGET, WORKSPACE_SCHEMA, _build_linked_module, _interface,
    _module_build_deadline, _target, link_module_workspace,
)
from .hia_program_tools import bounded_json_wire, decode_json
from .hia_module_package_diagnostics import (
    ORIGIN_SCHEMA as SOURCE_ORIGIN_SCHEMA,
    bind_package_core_refusal, bind_package_parse_refusal, package_diagnostic,
)

PACKAGE_SCHEMA = "hepta.hia.module-package.v1"
LOCK_SCHEMA = "hepta.hia.module-package-lock.v1"
MAX_MODULES = 64
MAX_BYTES = 8 << 20
SOURCE_FORMATS = ("core-json", "hia-asm.v1", "hia-asm.v2")
_SEGMENT = re.compile(r"[A-Za-z0-9_.-]{1,255}\Z", re.ASCII)
_DIGEST = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)


class ModulePackageRejected(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(code + ": " + message)


def _require(condition, message, code="E_HIA_MODULE_PACKAGE"):
    if not condition:
        raise ModulePackageRejected(code, message)


def _keys(value, expected, label):
    _require(type(value) is dict and set(value) == set(expected),
             label + " requires exactly " + ", ".join(sorted(expected)))


def _wire(value):
    return bounded_json_wire(value, MAX_BYTES, ensure_ascii=False)


def _path(value):
    _require(type(value) is str and 0 < len(value) <= 4096,
             "a bounded package-relative POSIX path is required", "E_HIA_MODULE_PACKAGE_PATH")
    parts = value.split("/")
    _require(len(parts) <= 32 and all(part not in {".", ".."} and _SEGMENT.fullmatch(part)
                                    for part in parts),
             "paths must contain only ordinary relative ASCII components", "E_HIA_MODULE_PACKAGE_PATH")
    return parts


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


class _PackageDirectory:
    """Read anchored regular files, never following any interior symlink."""
    def __init__(self, directory):
        self.path = Path(directory)
        _require(self.path.is_absolute(), "package directory must be explicit and absolute",
                 "E_HIA_MODULE_PACKAGE_PATH")
        _require(all(hasattr(os, name) for name in ("O_NOFOLLOW", "O_DIRECTORY", "O_NONBLOCK"))
                 and os.open in os.supports_dir_fd,
                 "this package loader requires descriptor-relative no-follow reads",
                 "E_HIA_MODULE_PACKAGE_PATH")
        self.fd = None
        self.files = {}
        self.total = 0

    def __enter__(self):
        try:
            self.fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            self.root_identity = _identity(os.fstat(self.fd))[:2]
        except OSError as error:
            raise ModulePackageRejected("E_HIA_MODULE_PACKAGE_PATH",
                                        "cannot open the selected ordinary directory") from error
        return self

    def __exit__(self, *_):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def _read(self, relative):
        parts = _path(relative)
        folder = os.dup(self.fd)
        descriptor = None
        try:
            for component in parts[:-1]:
                following = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                    dir_fd=folder)
                os.close(folder)
                folder = following
            descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 dir_fd=folder)
            before = os.fstat(descriptor)
            _require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                     "package inputs must be regular files with one link: " + relative,
                     "E_HIA_MODULE_PACKAGE_PATH")
            _require(0 < before.st_size <= MAX_BYTES,
                     "package input is empty or exceeds 8 MiB: " + relative,
                     "E_HIA_MODULE_PACKAGE_LIMIT")
            chunks, size = [], 0
            while size <= MAX_BYTES:
                chunk = os.read(descriptor, min(65536, MAX_BYTES + 1 - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
            after = os.fstat(descriptor)
            _require(size <= MAX_BYTES and size == before.st_size
                     and _identity(before) == _identity(after),
                     "package input changed while being read: " + relative,
                     "E_HIA_MODULE_PACKAGE_CHANGED")
            return b"".join(chunks), _identity(before)
        except OSError as error:
            raise ModulePackageRejected("E_HIA_MODULE_PACKAGE_PATH",
                                        "cannot read ordinary relative package input: " + relative) from error
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(folder)

    def read(self, relative):
        _path(relative)
        _require(relative not in self.files, "duplicate package input path: " + relative,
                 "E_HIA_MODULE_PACKAGE_PATH")
        raw, identity = self._read(relative)
        _require(all(identity[:2] != old[1][:2] for old in self.files.values()),
                 "package inputs alias the same file", "E_HIA_MODULE_PACKAGE_PATH")
        self.total += len(raw)
        _require(self.total <= MAX_BYTES, "total package input exceeds 8 MiB",
                 "E_HIA_MODULE_PACKAGE_LIMIT")
        self.files[relative] = raw, identity
        return raw

    def unchanged(self):
        # The result is bound to retained bytes, not to a future filesystem
        # state. Check this snapshot again before handing it to publication.
        try:
            selected = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                _require(_identity(os.fstat(selected))[:2] == self.root_identity,
                         "selected package directory changed", "E_HIA_MODULE_PACKAGE_CHANGED")
            finally:
                os.close(selected)
            for relative, expected in self.files.items():
                _require(self._read(relative) == expected,
                         "package input changed before admission completed: " + relative,
                         "E_HIA_MODULE_PACKAGE_CHANGED")
        except OSError as error:
            raise ModulePackageRejected("E_HIA_MODULE_PACKAGE_CHANGED",
                                        "selected package directory changed") from error


def _source(raw, source_format, *, locations=None):
    _require(type(source_format) is str and source_format in SOURCE_FORMATS,
             "source format must explicitly name core-json, hia-asm.v1 or hia-asm.v2")
    if source_format == "core-json":
        core = decode_json(raw)
    else:
        from .hia_agent_assembly import _parse_assembly_document, declared_assembly_header
        _require(declared_assembly_header(raw) == source_format,
                 "assembly header differs from the declared source format")
        # Open modules cannot be admitted alone: their calls deliberately name
        # imports. Parse syntax now, then admit only the graph's entire Core.
        core = _parse_assembly_document(raw, locations=locations)
    _keys(core, {"schema", "module", "functions"}, "module source")
    return core


def _load_package(directory, package_path, target):
    raw = directory.read(package_path)
    package_identity = {"path": package_path, "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    package = decode_json(raw)
    _keys(package, {"schema", "target", "entry", "modules"}, "module package")
    _require(package["schema"] == PACKAGE_SCHEMA, "explicit module-package.v1 required")
    _require(type(package["target"]) is str and package["target"] == target,
             "package target differs from the explicit target", "E_HIA_MODULE_PACKAGE_TARGET")
    modules = package["modules"]
    _require(type(modules) is list and 1 <= len(modules) <= MAX_MODULES,
             "a package requires 1..64 explicitly listed modules", "E_HIA_MODULE_PACKAGE_LIMIT")
    paths, namespaces, contracts = set(), set(), []
    for item in modules:
        _keys(item, {"path", "format", "interface"}, "package module")
        _path(item["path"])
        _require(item["path"] != package_path and item["path"] not in paths,
                 "module paths must be distinct from each other and the package manifest",
                 "E_HIA_MODULE_PACKAGE_PATH")
        paths.add(item["path"])
        _require(type(item["format"]) is str and item["format"] in SOURCE_FORMATS,
                 "module source format must be explicit")
        contract = _interface(item["interface"])
        _require(target in contract["targets"], "module excludes the selected target",
                 "E_HIA_MODULE_PACKAGE_TARGET")
        _require(contract["namespace"] not in namespaces, "duplicate module namespace",
                 "E_HIA_MODULE_PACKAGE_NAMESPACE")
        namespaces.add(contract["namespace"])
        contracts.append(contract)
    sources, typed, captures = [], [], []
    for index, (item, contract) in enumerate(zip(modules, contracts, strict=True)):
        source = directory.read(item["path"])
        capture = {"path": item["path"], "format": item["format"], "raw": source, "locations": []}
        try:
            core = _source(source, item["format"], locations=capture["locations"])
            _require(core["module"] == contract["namespace"] and core["schema"] == contract["core_schema"],
                     "module source namespace/schema differs from its contract")
        except ValueError as error:
            bind_package_parse_refusal(error, capture, package=package_identity, module_index=index)
            raise
        sources.append({"path": item["path"], "format": item["format"],
                        "namespace": contract["namespace"], "bytes": len(source),
                        "sha256": sha256(source).hexdigest()})
        typed.append({"core": core, "interface": contract})
        capture["core"] = core
        captures.append(capture)
    workspace = {"schema": WORKSPACE_SCHEMA, "target": target, "entry": package["entry"],
                 "modules": typed}
    workspace_bytes = _wire(workspace)
    snapshot = {"package": package_identity,
                "target": target, "sources": sources,
                "workspace_sha256": sha256(workspace_bytes).hexdigest()}
    return workspace_bytes, snapshot, captures


def _link_snapshot(workspace, snapshot, captures, *, native, target, include_provenance=False):
    try:
        return link_module_workspace(workspace, native=native, target=target,
                                     include_provenance=include_provenance)
    except ValueError as error:
        bind_package_core_refusal(error, captures, workspace, package=snapshot["package"])
        raise


def _lock_document(value, target):
    raw = value.encode("utf-8") if type(value) is str else value if type(value) is bytes else _wire(value)
    _require(0 < len(raw) <= MAX_BYTES, "lock exceeds the package byte limit",
             "E_HIA_MODULE_PACKAGE_LOCK")
    lock = decode_json(raw)
    _keys(lock, {"schema", "package", "target", "sources", "workspace_sha256", "linked_core_sha256"},
          "package lock")
    _require(lock["schema"] == LOCK_SCHEMA and type(lock["target"]) is str and lock["target"] == target,
             "lock schema/target differs from the selected profile", "E_HIA_MODULE_PACKAGE_LOCK")
    _keys(lock["package"], {"path", "bytes", "sha256"}, "locked package")
    _require(type(lock["sources"]) is list and 1 <= len(lock["sources"]) <= MAX_MODULES,
             "invalid locked source inventory", "E_HIA_MODULE_PACKAGE_LOCK")
    for pin in [lock["package"], *lock["sources"]]:
        if pin is not lock["package"]:
            _keys(pin, {"path", "bytes", "sha256", "format", "namespace"}, "locked source")
            _require(type(pin["format"]) is str and pin["format"] in SOURCE_FORMATS
                     and type(pin["namespace"]) is str,
                     "invalid locked source format/namespace", "E_HIA_MODULE_PACKAGE_LOCK")
        _path(pin["path"])
        _require(type(pin["bytes"]) is int and 0 < pin["bytes"] <= MAX_BYTES
                 and type(pin["sha256"]) is str and _DIGEST.fullmatch(pin["sha256"]),
                 "invalid locked source byte identity", "E_HIA_MODULE_PACKAGE_LOCK")
    for field in ("workspace_sha256", "linked_core_sha256"):
        _require(type(lock[field]) is str and _DIGEST.fullmatch(lock[field]),
                 "invalid locked " + field, "E_HIA_MODULE_PACKAGE_LOCK")
    return lock, raw


def _receipt(lock, lock_input, interfaces):
    return {"schema": "hepta.hia.module-package-link.v1", "status": "VERIFIED_PACKAGE_UNPUBLISHED",
            "target": lock["target"], "package": lock["package"], "sources": lock["sources"],
            "workspace_sha256": lock["workspace_sha256"], "linked_core_sha256": lock["linked_core_sha256"],
            "lock_sha256": sha256(_wire(lock)).hexdigest(),
            "lock_input_sha256": sha256(lock_input).hexdigest(), "interfaces": interfaces,
            "claims": {"exact_source_bytes_locked": True, "local_explicit_dependencies_only": True,
                       "source_snapshot_rechecked": True, "native_graph_resolution_used": True,
                       "whole_core_admission_checked": True, "network_resolution_used": False,
                       "package_selects_native_image": False, "execution_authority_granted": False,
                       "backend_refinement_proved": False, "whole_language_self_hosted": False}}


def create_module_package_lock(directory, package_path, *, native, target):
    """Admit actual local sources and return their deterministic dependency lock.

    The caller publishes the returned lock explicitly. This function does not
    create or update files and never accepts a previously admitted Core cache.
    """
    _target(target)
    with _PackageDirectory(directory) as selected:
        workspace, snapshot, captures = _load_package(selected, package_path, target)
        checked, interfaces = _link_snapshot(workspace, snapshot, captures, native=native, target=target)
        selected.unchanged()
    lock = {"schema": LOCK_SCHEMA, **snapshot, "linked_core_sha256": checked.sha256}
    receipt = _receipt(lock, _wire(lock), interfaces)
    receipt["status"] = "VERIFIED_PACKAGE_LOCK_CREATED"
    return lock, receipt


def link_locked_module_package(directory, lock, *, native, target, include_provenance=False):
    """Reject changed inputs before the native graph, then re-admit the same Core."""
    _target(target)
    expected, raw = _lock_document(lock, target)
    with _PackageDirectory(directory) as selected:
        workspace, snapshot, captures = _load_package(selected, expected["package"]["path"], target)
        for field, observed in snapshot.items():
            _require(expected[field] == observed, "locked package differs in " + field,
                     "E_HIA_MODULE_PACKAGE_LOCK")
        checked, interfaces = _link_snapshot(
            workspace, snapshot, captures, native=native, target=target, include_provenance=include_provenance)
        _require(checked.sha256 == expected["linked_core_sha256"],
                 "native graph/whole-Core result differs from the locked Core",
                 "E_HIA_MODULE_PACKAGE_LOCK")
        selected.unchanged()
    return checked, _receipt(expected, raw, interfaces)


def build_locked_module_package(directory, lock, output, *, native, target, kind="object",
                                linker="ld", timeout_seconds=60):
    """Build exactly one locked admitted snapshot with the existing direct backend."""
    deadline = _module_build_deadline(target, kind, timeout_seconds)
    checked, package = link_locked_module_package(directory, lock, native=native, target=target)
    built = _build_linked_module(checked, package["interfaces"], output, target=target, kind=kind,
                                 linker=linker, deadline=deadline)
    return {"schema": "hepta.hia.module-package-build.v1", "status": "VERIFIED_PACKAGE_DIRECT_BUILD",
            "target": target, "kind": kind, "package": package, "build": built,
            "binding": {**built["binding"], "lock_sha256": package["lock_sha256"],
                        "package_input_sha256": package["package"]["sha256"]},
            "claims": {**built["claims"], "exact_source_bytes_locked": True,
                       "local_explicit_dependencies_only": True, "network_resolution_used": False}}


def module_package_profile():
    """Declare this opt-in hosted loader; discovery never opens package files."""
    return {"profile": "hia.module-package.local-lock.v1", "package_schema": PACKAGE_SCHEMA,
            "lock_schema": LOCK_SCHEMA, "workspace_schema": WORKSPACE_SCHEMA, "targets": [TARGET],
            "source_formats": list(SOURCE_FORMATS), "max_modules": MAX_MODULES,
            "max_total_input_bytes": MAX_BYTES, "relative_paths_only": True,
            "symlinks_allowed": False, "hardlinks_allowed": False, "network_resolution": False,
            "automatic_dependency_selection": False, "hosted_filesystem_adapter": True,
            "native_graph_required": True, "whole_linked_core_admission_required": True,
            "source_diagnostics": {
                "origin_schema": SOURCE_ORIGIN_SCHEMA,
                "api": "hepta.hia_module_package_diagnostics.package_diagnostic",
                "original_assembly_spans": True, "original_utf8_and_crlf": True,
                "core_json_structural_paths": True, "core_json_text_spans": False,
                "semantic_locations_require_checked_workspace_origin": True,
                "reparse_for_diagnostics": False, "error_message_location_inference": False,
                "mapping_grants_admission": False,
            },
            "create_lock_api": "hepta.hia_module_package.create_module_package_lock",
            "link_api": "hepta.hia_module_package.link_locked_module_package",
            "build_api": "hepta.hia_module_package.build_locked_module_package",
            "cli": "python -m hepta.hia_module_package", "MCP_import_format": None,
            "package_selects_native_image": False, "backend_refinement_proved": False,
            "whole_language_self_hosted": False}


def main(argv=None):
    import argparse
    import json
    import sys
    from .hia_core_module_graph_native import installed_module_graph
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("lock", "check", "core", "build"))
    parser.add_argument("--directory", required=True)
    parser.add_argument("--package", default="hia.package.json")
    parser.add_argument("--lock", default="hia.lock.json")
    parser.add_argument("--target", default=TARGET, choices=(TARGET,))
    parser.add_argument("--graph-manifest", required=True)
    parser.add_argument("--graph-manifest-sha256", required=True,
                        help="independently selected installed graph manifest identity")
    parser.add_argument("--output")
    parser.add_argument("--kind", choices=("object", "shared"), default="object")
    parser.add_argument("--linker", default="ld")
    parser.add_argument("--timeout-seconds", type=float, default=60)
    args = parser.parse_args(argv)
    if (args.action == "build") != (args.output is not None):
        parser.error("--output is required only for build")
    try:
        _require(_DIGEST.fullmatch(args.graph_manifest_sha256) is not None,
                 "graph manifest identity must be lowercase SHA-256")
        native = installed_module_graph(args.graph_manifest)
        _require(getattr(native, "admitted_manifest_sha256", None) == args.graph_manifest_sha256,
                 "selected graph manifest differs from its explicit pin", "E_HIA_MODULE_PACKAGE_GRAPH")
        directory = Path(args.directory).absolute()
        if args.action == "lock":
            result, _ = create_module_package_lock(directory, args.package, native=native, target=args.target)
        else:
            with _PackageDirectory(directory) as selected:
                lock = selected.read(args.lock)
                selected.unchanged()
            if args.action == "build":
                result = build_locked_module_package(
                    directory, lock, args.output, native=native, target=args.target, kind=args.kind,
                    linker=args.linker, timeout_seconds=args.timeout_seconds)
            else:
                checked, result = link_locked_module_package(directory, lock, native=native, target=args.target)
                if args.action == "core":
                    sys.stdout.buffer.write(checked.canonical_bytes + b"\n")
                    return 0
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
        return 0
    except (ValueError, OSError) as error:
        refused = {"status": "REJECTED", "code": getattr(error, "code", "E_HIA_MODULE_PACKAGE"),
                   "message": str(error)}
        diagnostic = package_diagnostic(error)
        if diagnostic is not None:
            refused["diagnostic"] = diagnostic
        print(json.dumps(refused, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
