"""Verify a reviewed HIA compile input without inventing another module owner."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from pathlib import Path
from typing import Any

from verify_hepta_callers import _strip_cfg_test_items, _strip_rust_non_code

BRIDGE_ROOT = "codex-rs/utils/hia-native"
BRIDGE_PACKAGE = "codex-utils-hia-native"
BUILD_SCRIPT = f"{BRIDGE_ROOT}/build.rs"
BUILD_HELPER = "hia/cargo_build.rs"
BINDING_KEYS = {
    "kind",
    "hostManifest",
    "hostFeature",
    "dependency",
    "dependencyFeature",
    "module",
    "bridge",
    "buildScript",
    "buildHelper",
    "sourceSha256",
    "bridgeSha256",
    "buildScriptSha256",
    "buildHelperSha256",
}


def _exact_file(root: Path, value: Any) -> Path | None:
    if not isinstance(value, str) or not value:
        return None
    relative = Path(value)
    if (
        relative.is_absolute()
        or relative.as_posix() != value
        or any(part in {".", ".."} for part in value.split("/"))
    ):
        return None
    path = root / relative
    if path.resolve() != path or not path.is_file():
        return None
    return path


def _hashed_text(path: Path, expected: Any) -> str | None:
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        return None
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        return None
    return content.decode("utf-8")


def _feature_closure(features: dict[str, Any], selected: str) -> set[str] | None:
    if not isinstance(features, dict) or selected not in features:
        return None
    result: set[str] = set()
    pending = [selected]
    while pending:
        value = pending.pop()
        if value in result:
            continue
        result.add(value)
        if value in features:
            children = features[value]
            if not isinstance(children, list) or not all(
                isinstance(child, str) for child in children
            ):
                return None
            pending.extend(children)
    return result


def _code(text: str) -> str:
    return _strip_cfg_test_items(_strip_rust_non_code(text))


def _function(text: str, name: str) -> str | None:
    """Read one real function body, excluding comments, literals and test items."""
    code = _code(text)
    matches = list(re.finditer(r"\bfn\s+" + re.escape(name) + r"\s*\(", code))
    if len(matches) != 1:
        return None
    start = matches[0].start()
    opening = code.find("{", matches[0].end())
    semicolon = code.find(";", matches[0].end())
    if opening < 0 or 0 <= semicolon < opening:
        return None
    depth = 1
    position = opening + 1
    while position < len(code) and depth:
        if code[position] == "{":
            depth += 1
        elif code[position] == "}":
            depth -= 1
        position += 1
    return text[start:position] if depth == 0 else None


def _live_match(text: str, pattern: str) -> bool:
    code = _code(text)
    return any(
        code[match.start("live") : match.end("live")] == match.group("live")
        for match in re.finditer(pattern, text, re.DOTALL)
    )


def matches_hia_source_input(
    root: Path, owner: str, packages: list[Path], anchor: dict[str, Any]
) -> bool:
    """Prove registered host -> direct Cargo bridge -> feature -> exact input.

    This proves source/build navigation only. The host remains the writer and
    permission owner; the HIA source is neither a new module nor authority.
    Ordinary owner roots and direct dependencies use their existing verifier.
    """
    try:
        return _matches(root.resolve(), owner, packages, anchor)
    except (OSError, UnicodeError, ValueError, TypeError, KeyError):
        return False


def _matches(
    root: Path, owner: str, packages: list[Path], anchor: dict[str, Any]
) -> bool:
    binding = anchor.get("sourceInput")
    if (
        not isinstance(binding, dict)
        or set(binding) != BINDING_KEYS
        or binding["kind"] != "hia-native-source-input-v1"
        or binding["hostFeature"] != "hia-native"
        or binding["dependency"] != BRIDGE_PACKAGE
        or binding["buildScript"] != BUILD_SCRIPT
        or binding["buildHelper"] != BUILD_HELPER
    ):
        return False
    module = binding["module"]
    if not isinstance(module, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", module):
        return False
    feature = module.replace("_", "-")
    if binding["dependencyFeature"] != feature:
        return False
    if (
        anchor.get("path") != f"hia/{module}.hepta"
        or anchor.get("buildTarget") != f"{BRIDGE_PACKAGE}::{module}"
        or anchor.get("ownerModule") != owner
    ):
        return False

    # Recheck the registered owner even when this helper is invoked directly.
    from hepta_module_source_roots import resolve_source_roots

    modules = json.loads((root / "docs/modules/MODULES.json").read_text())["modules"]
    owners = [row for row in modules if row["id"] == owner]
    if len(owners) != 1:
        return False
    registered = {
        (root / path).resolve() for path in resolve_source_roots(root, owners[0])
    }
    if set(packages) != registered:
        return False
    host_manifest = _exact_file(root, binding["hostManifest"])
    if host_manifest is None or host_manifest.name != "Cargo.toml":
        return False
    if host_manifest.parent not in registered:
        return False
    host = tomllib.loads(host_manifest.read_text())
    enabled = _feature_closure(host.get("features", {}), binding["hostFeature"])
    if enabled is None:
        return False
    dependency = host.get("dependencies", {}).get(BRIDGE_PACKAGE)
    if not isinstance(dependency, dict):
        return False
    local_dependency = dependency
    base = host_manifest.parent
    if dependency.get("workspace") is True:
        workspace = tomllib.loads((root / "codex-rs/Cargo.toml").read_text())
        dependency = workspace["workspace"]["dependencies"].get(BRIDGE_PACKAGE)
        base = root / "codex-rs"
    if not isinstance(dependency, dict) or not isinstance(dependency.get("path"), str):
        return False
    dependency_root = (base / dependency["path"]).resolve()
    if dependency_root != root / BRIDGE_ROOT:
        return False
    bridge_manifest = _exact_file(root, f"{BRIDGE_ROOT}/Cargo.toml")
    if bridge_manifest is None:
        return False
    bridge_package = tomllib.loads(bridge_manifest.read_text())
    if bridge_package.get("package", {}).get("name") != BRIDGE_PACKAGE:
        return False
    # Weak dependency features cannot activate an optional bridge on their own.
    strong = f"{BRIDGE_PACKAGE}/{feature}" in enabled
    explicit = f"dep:{BRIDGE_PACKAGE}" in enabled
    weak = f"{BRIDGE_PACKAGE}?/{feature}" in enabled
    declared_features = set(dependency.get("features", [])) | set(
        local_dependency.get("features", [])
    )
    optional = local_dependency.get("optional", dependency.get("optional", False))
    if not strong and not (
        (not optional or explicit) and (weak or feature in declared_features)
    ):
        return False
    bridge_features = _feature_closure(bridge_package.get("features", {}), feature)
    if bridge_features is None or "hia-native" not in bridge_features:
        return False

    source_path = _exact_file(root, anchor["path"])
    bridge_path = _exact_file(root, binding["bridge"])
    build_script = _exact_file(root, BUILD_SCRIPT)
    build_helper = _exact_file(root, BUILD_HELPER)
    if any(
        path is None for path in (source_path, bridge_path, build_script, build_helper)
    ):
        return False
    if bridge_path.parent != root / BRIDGE_ROOT / "src" or bridge_path.suffix != ".rs":
        return False
    source = _hashed_text(source_path, binding["sourceSha256"])
    bridge = _hashed_text(bridge_path, binding["bridgeSha256"])
    script = _hashed_text(build_script, binding["buildScriptSha256"])
    helper = _hashed_text(build_helper, binding["buildHelperSha256"])
    if any(text is None for text in (source, bridge, script, helper)):
        return False

    bridge_name = bridge_path.stem
    lib = (root / BRIDGE_ROOT / "src/lib.rs").read_text()
    cfg = (
        r"#\[\s*cfg\s*\(\s*feature\s*=\s*"
        + re.escape(json.dumps(feature))
        + r"\s*\)\s*\]\s*"
    )
    if not _live_match(
        lib, cfg + r"(?P<live>mod)\s+" + re.escape(bridge_name) + r"\s*;"
    ):
        return False
    if not _live_match(
        lib,
        cfg
        + r"(?P<live>pub)\s+use\s+"
        + re.escape(bridge_name)
        + r"::"
        + re.escape(module)
        + r"\s*;",
    ):
        return False
    bridge_function = _function(bridge, module)
    if bridge_function is None or not _live_match(
        bridge_function,
        r"(?P<live>borrowed)::invoke\s*\(\s*codex_hia_" + re.escape(module) + r"\s*,",
    ):
        return False

    if not _live_match(
        script,
        r'(?P<live>include)!\s*\(\s*"\.\./\.\./\.\./hia/cargo_build\.rs"\s*\)\s*;',
    ):
        return False
    main = _function(script, "main")
    if main is None or not _live_match(
        main,
        r'(?P<live>if)\s+std::env::var_os\s*\(\s*"CARGO_FEATURE_'
        + re.escape(feature.upper().replace("-", "_"))
        + r'"\s*\)\.is_some\(\)\s*\{\s*link_native\(\s*"'
        + re.escape(module)
        + r'"\s*\);\s*\}',
    ):
        return False
    link = _function(helper, "link_native")
    if link is None:
        return False
    if not _live_match(
        link,
        r'(?P<live>if)\s+std::env::var_os\(\s*"CARGO_FEATURE_HIA_NATIVE"\s*\)'
        r"\.is_none\(\)\s*\{\s*return;\s*\}",
    ):
        return False
    if not _live_match(
        link,
        r'(?P<live>hia_checked)\(\s*&root\.join\(format!\("\{module\}\.hepta"\)\),'
        r'\s*get\("source_sha256"\)\s*\);',
    ):
        return False
    # Match the repository discovery actually executed by the reviewed helper.
    return _live_match(
        link,
        r"(?P<live>manifest)\s*\.ancestors\(\)\s*"
        r'\.find\(\|p\|\s*p\.join\("hia/toolchain\.json"\)\.is_file\(\)\)'
        r'\s*\.unwrap_or_else\(\|\|[^\n]*\)\s*\.join\("hia"\)',
    )
