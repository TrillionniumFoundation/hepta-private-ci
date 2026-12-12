"""Generate and verify the single control.engineering STATUS.json projection."""

import argparse
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

from .control_plane import EngineeringError
from .git_security import run_git

STATUS_SCHEMA = "hepta.control-engineering-status.v1"
API_SCHEMA = "hepta.control-engineering-api-compatibility.v1"


def _load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _git(root: Path, *args: str) -> str:
    return run_git(root, *args)


def _source_object(root: Path, path: str, *, head: str = "HEAD") -> str:
    if (
        not isinstance(path, str)
        or not path
        or "\\" in path
        or PurePosixPath(path).is_absolute()
        or any(part in {"", ".", ".."} for part in path.split("/"))
    ):
        raise ValueError("control.engineering source path")
    value = _git(root, "rev-parse", f"{head}:{path}")
    if re.fullmatch(r"[0-9a-f]{40}", value) is None:
        raise ValueError(f"invalid Git object for {path}")
    return value


def _public_exports(root: Path, *, head: str = "HEAD") -> list[str]:
    path = "tools/hepta-engineering-control/control_engineering_v2/__init__.py"
    tree = ast.parse(_git(root, "show", f"{head}:{path}"), filename=path)
    exports: list[str] | None = None
    for node in tree.body:
        value_node = None
        extending = False
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__all__"
            for target in node.targets
        ):
            if len(node.targets) != 1:
                raise ValueError("control.engineering dynamic __all__ alias")
            value_node = node.value
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "__all__"
        ):
            value_node = node.value
        elif (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Attribute)
            and isinstance(node.value.func.value, ast.Name)
            and node.value.func.value.id == "__all__"
            and node.value.func.attr == "extend"
        ):
            call = node.value
            if len(call.args) != 1 or call.keywords or exports is None:
                raise ValueError("control.engineering dynamic __all__.extend")
            value_node = call.args[0]
            extending = True
        elif any(
            (isinstance(part, ast.Name) and part.id == "__all__")
            or (isinstance(part, ast.Attribute) and part.attr == "__all__")
            or (isinstance(part, ast.Constant) and part.value == "__all__")
            or (isinstance(part, ast.alias) and (part.asname or part.name) == "__all__")
            for part in ast.walk(node)
        ):
            raise ValueError("control.engineering dynamic __all__ mutation")
        else:
            continue
        try:
            value = ast.literal_eval(value_node)
        except (ValueError, TypeError):
            raise ValueError(
                "control.engineering __all__ must be a literal string list"
            ) from None
        if not isinstance(value, list) or any(
            not isinstance(item, str) or not item for item in value
        ):
            raise ValueError(
                "control.engineering __all__ must be a literal string list"
            )
        if extending:
            assert exports is not None
            exports.extend(value)
        else:
            exports = list(value)
    if exports is None:
        raise ValueError("control.engineering __all__ is missing")
    if len(exports) != len(set(exports)):
        raise ValueError("control.engineering __all__ contains duplicates")
    return sorted(exports)


def api_compatibility_projection(
    root: Path, *, head: str = "HEAD"
) -> dict[str, object]:
    exports = _public_exports(root, head=head)
    value: dict[str, object] = {
        "schema": API_SCHEMA,
        "module": "control.engineering",
        "mode": "exact_public_export_set",
        "exports": exports,
        "additiveChangesRequireManifestUpdate": True,
        "removalsRequireExplicitCompatibilityReview": True,
    }
    value["manifestDigest"] = hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return value


def status_projection(map_value: dict[str, object]) -> dict[str, object]:
    boundary = map_value.get("claimBoundary")
    if not isinstance(boundary, dict):
        raise ValueError("control.engineering claim boundary missing")
    source_present = map_value.get("sourceRootPresent")
    if type(source_present) is not bool:
        raise ValueError("control.engineering source root boolean")
    boundary = dict(boundary)
    if not source_present:
        boundary["nativeSourceMappingComplete"] = False
        boundary["implementedOperationMappingComplete"] = False
    external = {
        "distributedLeaseFenceProvider": False,
        "immutableAuditLog": False,
        "hsmKmsRoleSeparatedCustody": False,
        "independentCiCompletionObserver": False,
        "externalTerminalObserver": False,
        "targetDeploymentObserved": False,
        "backupRestoreRehearsed": False,
        "rollbackRehearsed": False,
        "operatorAcceptance": False,
    }
    repository = {
        "exactBlobObservationBound": False,
        "mergeCommitRequired": True,
        "pullRequestDualLaneReceiptRequired": True,
        "postMergeMainReceiptRequired": True,
        "currentHeadIndependentGithubApprovalRequired": True,
        "qualityGateRequired": True,
        "stressProfileRequired": True,
        "mutationCampaignRequired": True,
    }
    source_objects = map_value.get("sourceObjects", [])
    if not isinstance(source_objects, list):
        raise ValueError("control.engineering source objects")
    generated_from = [
        "docs/modules/control.engineering/IMPLEMENTATION_MAP.json",
        "docs/modules/control.engineering/API_COMPATIBILITY.json",
    ]
    if map_value.get("implementationExtensions"):
        generated_from.append("docs/modules/control.engineering/EXTENSIONS.json")
    value: dict[str, object] = {
        "schema": STATUS_SCHEMA,
        "schemaVersion": 1,
        "module": "control.engineering",
        "generatedFrom": generated_from,
        "sourceObservation": map_value.get("observedAtHead"),
        "sourceObjectsDigest": hashlib.sha256(
            json.dumps(source_objects, sort_keys=True, separators=(",", ":")).encode(
                "utf-8"
            )
        ).hexdigest(),
        "sourceRootPresent": source_present,
        "productionImplementation": False,
        "productCallerState": map_value.get("productCallerState"),
        "productionWriterState": map_value.get("productionWriterState"),
        "claimBoundary": {
            **boundary,
            "sourceRootPresent": source_present,
            "productionImplementation": False,
            "productExecutionProved": False,
            "independentAcceptance": False,
            "activation": False,
            "release": False,
        },
        "repositoryQualificationGates": repository,
        "repositoryQualificationEvidenceObserved": False,
        "externalProductionGates": external,
        "canonicalState": (
            "source_present_execution_unverified"
            if source_present
            else "source_root_missing"
        ),
        "trackedStatusSelfReferenceSafe": True,
        "runtimeAuthority": False,
        "mergeAuthority": False,
        "activationAuthority": False,
        "promotionAuthority": False,
        "releaseAuthority": False,
        "externalEffectAuthority": False,
    }
    value["statusDigest"] = hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return value


def prepare_projection(repository: str | Path) -> dict[str, object]:
    """Prepare derived identities without executing qualification gates.

    Current map operations work without a historical EXTENSIONS file. An
    optional, separately reviewed EXTENSIONS input adds its named operations.
    """
    root = Path(repository).resolve()
    head = _git(root, "rev-parse", "HEAD")
    module_dir = root / "docs/modules/control.engineering"
    map_path = module_dir / "IMPLEMENTATION_MAP.json"
    extension_path = module_dir / "EXTENSIONS.json"
    map_value = _load(map_path)
    if (
        not isinstance(map_value, dict)
        or map_value.get("module") != "control.engineering"
    ):
        raise ValueError("control.engineering projection input")
    operations = map_value.get("operations")
    if not isinstance(operations, list) or not operations:
        raise ValueError("control.engineering map operations")
    combined: dict[str, dict[str, object]] = {}
    for row in operations:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("operation"), str)
            or not row["operation"]
        ):
            raise ValueError("control.engineering map operation")
        if row["operation"] in combined:
            raise ValueError("control.engineering duplicate operation")
        combined[row["operation"]] = dict(row)
    has_extensions = extension_path.is_file()
    if has_extensions:
        extensions = _load(extension_path)
        extra = extensions.get("operations") if isinstance(extensions, dict) else None
        if not isinstance(extra, list) or not extra:
            raise ValueError("control.engineering extension operations")
        seen: set[str] = set()
        for extension in extra:
            if not isinstance(extension, dict):
                raise ValueError("control.engineering extension operation")
            operation = extension.get("operation")
            if not isinstance(operation, str) or not operation or operation in seen:
                raise ValueError(
                    "control.engineering duplicate or invalid extension operation"
                )
            seen.add(operation)
            combined[operation] = {
                **extension,
                "designOperation": extension.get("designOperation", operation),
                "state": extension.get("state", "source_implemented"),
                "mappingClass": "owner_native",
            }
    evidence_paths: set[str] = set()
    for row in combined.values():
        source = row.get("sourcePath")
        symbol = row.get("nativeSymbol")
        tests = row.get("tests", [])
        if not isinstance(symbol, str) or not symbol or not isinstance(tests, list):
            raise ValueError("control.engineering operation")
        row["sourceBlob"] = _source_object(root, source, head=head)
        row["sourcePathExists"] = True
        row["authority"] = "none"
        evidence_paths.add(source)
        normalized = []
        for test in tests:
            path = test.get("path") if isinstance(test, dict) else test
            _source_object(root, path, head=head)
            normalized.append(
                {**test, "path": path} if isinstance(test, dict) else {"path": path}
            )
            evidence_paths.add(path)
        row["tests"] = normalized
    map_value["operations"] = list(combined.values())
    map_value["observedAtHead"] = {
        "commit": head,
        "tree": _git(root, "rev-parse", f"{head}^{{tree}}"),
    }
    map_value["statusFile"] = "docs/modules/control.engineering/STATUS.json"
    if has_extensions:
        map_value["implementationExtensions"] = (
            "docs/modules/control.engineering/EXTENSIONS.json"
        )
        evidence_paths.add("docs/modules/control.engineering/EXTENSIONS.json")
    else:
        map_value.pop("implementationExtensions", None)
    map_value["productionImplementation"] = False
    boundary = map_value.setdefault("claimBoundary", {})
    if not isinstance(boundary, dict):
        raise ValueError("control.engineering claim boundary")
    boundary.update(
        {
            "productionImplementation": False,
            "productExecutionProved": False,
            "independentAcceptance": False,
            "activation": False,
            "release": False,
        }
    )
    source_objects = map_value.get("sourceObjects", [])
    if not isinstance(source_objects, list):
        raise ValueError("control.engineering source objects")
    paths = set(evidence_paths)
    for entry in source_objects:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("control.engineering source object")
        paths.add(entry["path"])
    map_value["sourceObjects"] = [
        {"path": path, "object": _source_object(root, path, head=head)}
        for path in sorted(paths)
    ]
    api = api_compatibility_projection(root, head=head)
    status = status_projection(map_value)
    if _git(root, "rev-parse", "HEAD") != head:
        raise ValueError("control.engineering head changed")
    _write(map_path, map_value)
    _write(module_dir / "API_COMPATIBILITY.json", api)
    _write(module_dir / "STATUS.json", status)
    return {
        "map": str(map_path.relative_to(root)),
        "status": str((module_dir / "STATUS.json").relative_to(root)),
        "api": str((module_dir / "API_COMPATIBILITY.json").relative_to(root)),
        "observation": map_value["observedAtHead"],
    }


def verify_projection(repository: str | Path) -> dict[str, object]:
    root = Path(repository).resolve()
    head = _git(root, "rev-parse", "HEAD")
    module_dir = root / "docs/modules/control.engineering"
    map_value = _load(module_dir / "IMPLEMENTATION_MAP.json")
    if (
        not isinstance(map_value, dict)
        or map_value.get("module") != "control.engineering"
    ):
        raise ValueError("control.engineering map")
    if map_value.get("productionImplementation") is not False:
        raise ValueError("control.engineering source-only projection claim")
    expected_status = status_projection(map_value)
    if _load(module_dir / "STATUS.json") != expected_status:
        raise ValueError("control.engineering STATUS.json drift")
    expected_api = api_compatibility_projection(root, head=head)
    if _load(module_dir / "API_COMPATIBILITY.json") != expected_api:
        raise ValueError("control.engineering API compatibility drift")
    rows = map_value.get("operations")
    if not isinstance(rows, list) or not rows:
        raise ValueError("control.engineering map operations")
    operations: dict[str, dict[str, object]] = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("operation"), str):
            raise ValueError("control.engineering operation")
        name = row["operation"]
        if not name or name in operations:
            raise ValueError("control.engineering duplicate operation")
        operations[name] = row
        if row.get("sourceBlob") != _source_object(
            root, row.get("sourcePath"), head=head
        ):
            raise ValueError(f"control.engineering source blob drift: {name}")
    extension_path = module_dir / "EXTENSIONS.json"
    if extension_path.is_file():
        extensions = _load(extension_path)
        extra = extensions.get("operations") if isinstance(extensions, dict) else None
        if not isinstance(extra, list) or not extra:
            raise ValueError("control.engineering extension operations")
        for row in extra:
            if not isinstance(row, dict) or row.get("operation") not in operations:
                raise ValueError("control.engineering map extensions missing")
            mapped = operations[row["operation"]]
            if any(
                mapped.get(key) != row.get(key)
                for key in ("sourcePath", "nativeSymbol")
            ):
                raise ValueError("control.engineering extension mapping drift")
    for row in map_value.get("sourceObjects", []):
        if not isinstance(row, dict) or row.get("object") != _source_object(
            root, row.get("path"), head=head
        ):
            raise ValueError("control.engineering source object drift")
    observation = map_value.get("observedAtHead")
    if not isinstance(observation, dict) or any(
        not isinstance(observation.get(key), str)
        or re.fullmatch(r"[0-9a-f]{40}", observation[key]) is None
        for key in ("commit", "tree")
    ):
        raise ValueError("control.engineering source observation")
    if (
        _git(root, "rev-parse", observation["commit"] + "^{tree}")
        != observation["tree"]
    ):
        raise ValueError("control.engineering observation tree")
    _git(root, "merge-base", "--is-ancestor", observation["commit"], head)
    if _git(root, "rev-parse", "HEAD") != head:
        raise ValueError("control.engineering head changed")
    return {
        "schema": STATUS_SCHEMA,
        "status": "verified",
        "statusDigest": expected_status["statusDigest"],
        "apiManifestDigest": expected_api["manifestDigest"],
        "operations": len(operations),
        "verifiedHead": head,
        "qualificationExecutionObserved": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "verify"))
    parser.add_argument("--repository", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        result = (
            prepare_projection(args.repository)
            if args.command == "prepare"
            else verify_projection(args.repository)
        )
    except (
        OSError,
        ValueError,
        EngineeringError,
        subprocess.CalledProcessError,
        json.JSONDecodeError,
    ) as error:
        print(
            json.dumps(
                {"schema": STATUS_SCHEMA, "status": "rejected", "error": str(error)}
            )
        )
        return 1
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(rendered, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
