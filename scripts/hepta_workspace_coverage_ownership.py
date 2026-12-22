"""Join existing workspace ownership registries without granting authority.

Cargo bindings name package domains. Path ownership names source namespaces,
including narrower partitions inside a crate. Work-package write scopes are
delivery responsibilities, not replacement package-domain bindings. Neither
source aliases, dependency edges nor HIA selection create ownership here.
"""

from functools import cache
import importlib.util
import json
from pathlib import Path, PurePosixPath

from hepta_ci_dependencies import matches


PATH_OWNERSHIP = "docs/delivery/PATH_OWNERSHIP.json"
WORK_PACKAGES = "docs/delivery/WORK_PACKAGES.json"
SCHEMA = "hepta.workspace-ownership-join.v1"


@cache
def _delivery_validator():
    # Use the installed verifier, never code supplied by the inspected commit.
    spec = importlib.util.spec_from_file_location(
        "_workspace_coverage_delivery", Path(__file__).with_name("hepta-docs.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate ownership registry key: " + key)
        result[key] = value
    return result


def _load(snapshot, path, schema):
    if path not in snapshot.tree.entries:
        return None
    value = json.loads(snapshot.copy(path), object_pairs_hook=_pairs)
    if not isinstance(value, dict) or value.get("schema") != schema:
        raise ValueError("unsupported ownership registry schema: " + path)
    return value


def _path(value, *, pattern=False):
    if (
        not isinstance(value, str)
        or not value
        or any(c in value for c in ("\\", ":", "\0"))
        or PurePosixPath(value).is_absolute()
        or any(part in ("", ".", "..") for part in value.split("/"))
        or (not pattern and any(c in value for c in "*?[]"))
    ):
        raise ValueError("non-canonical ownership scope: " + repr(value))
    validator = _delivery_validator()
    try:
        if pattern:
            validator.validate_allowed_path_pattern(value, "ownership delivery scope")
        else:
            validator.canonical_exact_path(value, "ownership namespace")
    except SystemExit as error:
        raise ValueError(str(error)) from error
    return value


def _within(path, root):
    return path == root or path.startswith(root + "/")


def _whole_package(pattern, folder):
    # The shared verifier permits only an exact directory prefix before /**.
    return pattern.endswith("/**") and _within(folder, pattern[:-3])


def _registries(snapshot, modules):
    canonical = {row["id"] for row in modules}
    paths = _load(snapshot, PATH_OWNERSHIP, "hepta.path-ownership.v3")
    work = _load(snapshot, WORK_PACKAGES, "hepta.work-package-registry.v4")
    namespaces, seen, claims = [], set(), set()
    if paths is not None:
        if not isinstance(paths.get("moduleNamespaces"), list):
            raise ValueError("path ownership requires moduleNamespaces")
        for row in paths["moduleNamespaces"]:
            if not isinstance(row, dict):
                raise ValueError("path ownership namespace must be an object")
            module = row.get("module")
            if module not in canonical or module in seen:
                raise ValueError(
                    "unknown or duplicate path ownership module: " + str(module)
                )
            seen.add(module)
            if not isinstance(row.get("rootBindings"), list):
                raise ValueError("path ownership requires explicit rootBindings")
            for binding in row["rootBindings"]:
                if not isinstance(binding, dict):
                    raise ValueError("path ownership binding must be an object")
                path = _path(binding.get("path"))
                if binding.get("mode") != "exclusive" or (module, path) in claims:
                    raise ValueError(
                        "duplicate or unreviewed namespace binding: " + path
                    )
                claims.add((module, path))
                namespaces.append({"module": module, "path": path, "mode": "exclusive"})
    packages, ids = [], set()
    if work is not None:
        if not isinstance(work.get("packages"), list):
            raise ValueError("work packages require a package list")
        for row in work["packages"]:
            if not isinstance(row, dict):
                raise ValueError("delivery package must be an object")
            name, module = row.get("id"), row.get("module")
            if (
                not isinstance(name, str)
                or not name
                or name in ids
                or module not in canonical
            ):
                raise ValueError("unknown or duplicate delivery package: " + str(name))
            ids.add(name)
            coowners = row.get("coOwnerModules")
            scopes = row.get("allowedWritePaths")
            if (
                not isinstance(coowners, list)
                or any(owner not in canonical for owner in coowners)
                or len(coowners) != len(set(coowners))
                or not isinstance(scopes, list)
                or not isinstance(row.get("owner"), str)
                or not row["owner"]
                or type(row.get("sourceMutationAllowed")) is not bool
            ):
                raise ValueError("unbound delivery scope: " + name)
            scopes = [_path(path, pattern=True) for path in scopes]
            if len(scopes) != len(set(scopes)):
                raise ValueError("duplicate delivery write scope: " + name)
            packages.append(
                {
                    "id": name,
                    "module": module,
                    "owner": row["owner"],
                    "state": row.get("state"),
                    "sourceMutationAllowed": row["sourceMutationAllowed"],
                    "coOwnerModules": sorted(coowners),
                    "allowedWritePaths": sorted(scopes),
                }
            )
    return (
        namespaces,
        sorted(packages, key=lambda row: row["id"]),
        {
            "pathOwnership": "available" if paths is not None else "missing",
            "workPackages": "available" if work is not None else "missing",
            "missingCanonicalNamespaces": sorted(canonical - seen),
            "exactCanonicalNamespaceCoverage": seen == canonical,
        },
    )


def ownership_coverage(snapshot, modules, members):
    """Account for every effective member and every canonical identity once."""
    namespaces, work_packages, registries = _registries(snapshot, modules)
    result = []
    tracked = sorted(snapshot.tree.entries)
    prefixes = {}
    for package in work_packages:
        for pattern in package["allowedWritePaths"]:
            literal = []
            for part in pattern.split("/"):
                if any(character in part for character in "*?[]"):
                    break
                literal.append(part)
            prefixes[pattern] = "/".join(literal)
    for member in members:
        folder = member["path"]
        package_files = [path for path in tracked if _within(path, folder)]
        partitions = [
            {
                **row,
                "extent": "whole-package"
                if _within(folder, row["path"])
                else "partial-path",
                "present": row["path"] in snapshot.tree.entries
                or row["path"] in snapshot.directories,
            }
            for row in namespaces
            if _within(folder, row["path"]) or _within(row["path"], folder)
        ]
        partitions.sort(key=lambda row: (row["path"], row["module"]))
        full_modules = {
            row["module"] for row in partitions if row["extent"] == "whole-package"
        }
        conflicts = []
        canonical = member["canonicalBinding"]
        declared = canonical["modules"]
        if canonical["status"] in ("ambiguous", "unknown-module"):
            conflicts.append({"kind": "invalid-cargo-binding", "modules": declared})
        if len(full_modules) > 1 or (declared and full_modules - set(declared)):
            conflicts.append(
                {
                    "kind": "whole-package-domain-conflict",
                    "modules": sorted(set(declared) | full_modules),
                }
            )
        for index, left in enumerate(partitions):
            for right in partitions[index + 1 :]:
                if left["module"] != right["module"] and (
                    _within(left["path"], right["path"])
                    or _within(right["path"], left["path"])
                ):
                    conflicts.append(
                        {
                            "kind": "overlapping-exclusive-namespaces",
                            "bindings": [left, right],
                        }
                    )
        deliveries = []
        for package in work_packages:
            scopes = []
            for pattern in package["allowedWritePaths"]:
                prefix = prefixes[pattern]
                if prefix and not (_within(folder, prefix) or _within(prefix, folder)):
                    continue
                whole = _whole_package(pattern, folder)
                # Exact committed members, not a directory-name heuristic.
                if whole or any(matches(path, pattern) for path in package_files):
                    scopes.append(
                        {
                            "path": pattern,
                            "extent": "whole-package" if whole else "partial-path",
                        }
                    )
            if scopes:
                deliveries.append({**package, "matchedScopes": scopes})
        engineering = [
            row["id"]
            for row in deliveries
            if row["module"] == "control.engineering"
            and row["sourceMutationAllowed"]
            and any(
                scope["extent"] == "whole-package" for scope in row["matchedScopes"]
            )
        ]
        # A source alias and a foreign task's allowedWritePaths are not a new
        # primary source owner. Explicit narrower namespace partitions stay visible.
        if conflicts:
            status, primary = "conflict", None
        elif canonical["status"] == "bound":
            status, primary = "canonical-module", declared[0]
        elif len(full_modules) == 1:
            status, primary = "source-namespace", next(iter(full_modules))
        elif engineering:
            status, primary = "engineering-delivery", None
        elif any(row["present"] for row in partitions) or deliveries:
            status, primary = "partial-only", None
        else:
            status, primary = "unassigned", None
        result.append(
            {
                "package": member["package"],
                "path": folder,
                "status": status,
                "primaryModule": primary,
                "engineeringDeliveryPackages": engineering,
                "namespacePartitions": partitions,
                "deliveryPackages": deliveries,
                "conflicts": conflicts,
                "openReason": {
                    "conflict": "Conflicting or invalid explicit ownership requires registry review.",
                    "partial-only": "Named paths or delivery tasks do not assign the remaining whole package.",
                    "unassigned": "No explicit package, whole source namespace or engineering delivery scope assigns this member.",
                }.get(status),
            }
        )
    unresolved = [
        row
        for row in result
        if row["status"] in ("conflict", "partial-only", "unassigned")
    ]
    counts = {
        status: sum(row["status"] == status for row in result)
        for status in (
            "canonical-module",
            "source-namespace",
            "engineering-delivery",
            "partial-only",
            "unassigned",
            "conflict",
        )
    }
    return {
        "schema": SCHEMA,
        "status": "open"
        if unresolved
        or not registries["exactCanonicalNamespaceCoverage"]
        or registries["workPackages"] != "available"
        else "mapped",
        "registries": registries,
        "authority": {
            "sourceEvidenceIsOwnership": False,
            "dependencyIsOwnership": False,
            "nativeSelectionIsOwnership": False,
            "deliveryScopeChangesPrimaryDomain": False,
            "runtimeOrWriterAuthorityGranted": False,
            "activationOrQualificationGranted": False,
        },
        "summary": {
            "workspaceMembers": len(result),
            "mappedMembers": len(result) - len(unresolved),
            "unresolvedMembers": len(unresolved),
            "byStatus": counts,
        },
        "canonicalDomains": [
            {
                "id": module["id"],
                "owner": module.get("owner"),
                "deputy": module.get("deputy"),
                "namespaceBindings": [
                    row for row in namespaces if row["module"] == module["id"]
                ],
                "primaryWorkspacePackages": sorted(
                    row["package"]
                    for row in result
                    if row["primaryModule"] == module["id"]
                ),
                "namespaceWorkspacePackages": sorted(
                    row["package"]
                    for row in result
                    if any(
                        p["module"] == module["id"] for p in row["namespacePartitions"]
                    )
                ),
                "deliveryPackages": [
                    row["id"] for row in work_packages if row["module"] == module["id"]
                ],
            }
            for module in sorted(modules, key=lambda row: row["id"])
        ],
        "unresolvedMembers": [
            {key: row[key] for key in ("package", "path", "status", "openReason")}
            for row in unresolved
        ],
        "members": result,
    }
