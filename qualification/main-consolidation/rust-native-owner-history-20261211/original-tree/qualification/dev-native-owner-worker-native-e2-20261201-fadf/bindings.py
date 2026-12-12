"""Bind every frozen test executable and the actual non-test package binaries."""
import json
from pathlib import Path

from report import require

PRODUCTION = {
    "codex-hepta-agentd": ["codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner"],
    "codex-hepta-infer-worker-host": ["test_final_use_issuer", "hepta-infer-worker"],
}


def bind_all(repo, metadata, inventory, target, binaries, inputs):
    value = json.loads(inventory.read_bytes())
    built = value["rust-build-meta"]
    require(Path(built["target-directory"]).resolve() == target.resolve(),
            "nextest artifact target differs")
    package_ids = {}
    for name in inputs["packages"]:
        rows = [row for row in metadata["packages"] if row["name"] == name]
        require(len(rows) == 1, "ambiguous requested Cargo package: " + name)
        package_ids[name] = rows[0]["id"]
    bindings = {}
    for package, names in PRODUCTION.items():
        entries = built["non-test-binaries"].get(package_ids[package], [])
        for name in names:
            rows = [row for row in entries if row["name"] == name and row["kind"] == "bin-exe"]
            require(len(rows) == 1 and (target / rows[0]["path"]).resolve() == binaries[name].resolve(),
                    "actual nextest production executable differs: " + name)
            bindings[name] = dict(package_id=package_ids[package], entry=rows[0])
    suites = value["rust-suites"]
    test_bindings = {}
    for binary_id, suite in suites.items():
        path = Path(suite["binary-path"]).resolve()
        require(suite["package-id"] == package_ids[suite["package-name"]]
                and path.is_file() and path.is_relative_to(target.resolve()),
                "actual native test executable identity differs: " + binary_id)
        name = "test:" + binary_id
        require(name not in binaries, "duplicate executable identity")
        binaries[name] = path
        test_bindings[binary_id] = dict(package_id=suite["package-id"],
            binary_name=suite["binary-name"], kind=suite["kind"],
            path=str(path), cwd=suite["cwd"], case_count=len(suite["testcases"]))
    explicit = []
    for profile in inputs["explicit_parents"]:
        suite = suites[profile["binary_id"]]
        require(Path(suite["cwd"]).resolve() == (repo / inputs["packages"][profile["package"]]).resolve(),
                "explicit parent working directory differs")
        explicit.append(dict(profile=profile, binary_path=suite["binary-path"], cwd=suite["cwd"]))
    return dict(production=bindings, tests=test_bindings, explicit=explicit)
