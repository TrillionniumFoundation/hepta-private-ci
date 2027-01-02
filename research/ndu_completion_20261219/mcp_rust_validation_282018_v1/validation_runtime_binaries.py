"""Bind normal runtime helpers to actual Cargo JSON artifacts of this checkout."""
class RuntimeBinaries:
    def __init__(self, prerequisites):
        self.p, self.c = prerequisites, prerequisites.c
        self.records = []
        self.report = {"plans": [], "artifacts": self.records, "boundaries": [],
                       "scope": "Cargo may rebuild these outputs during normal TEST. Each phase retains before/after full-file pins; equality is reported, not invented."}
        prerequisites.report["runtime_binaries"] = self.report

    def prepare(self):
        workspace = self.c.checkout / "codex-rs"
        raw = self.c.command("PREREQ_CARGO_METADATA",
            ["cargo", "metadata", "--no-deps", "--format-version=1", "--locked"],
            60, workspace, admitted=False)
        metadata = json.loads(raw)
        actual_target = Path(metadata["target_directory"])
        require(actual_target.is_absolute() and actual_target.resolve(strict=True) == self.c.target,
                "Cargo metadata exact private target directory")
        packages = metadata["packages"]
        plan = self.p.cfg["runtime_binary_plan"]
        require([row["package"] for row in plan] ==
                ["codex-cli", "codex-code-mode-host", "codex-linux-sandbox",
                 "codex-rmcp-client", "codex-mcp-server"],
                "fixed five real runtime binary owners")
        for ordinal, entry in enumerate(plan):
            selected = [row for row in packages if row["name"] == entry["package"]]
            require(len(selected) == 1, "unique runtime package in Cargo metadata")
            package = selected[0]
            require(Path(package["manifest_path"]).resolve(strict=True) ==
                    workspace / entry["manifest"], "actual helper owning manifest")
            targets = {row["name"]: row for row in package["targets"]
                       if "bin" in row["kind"] and row["name"] in entry["binaries"]}
            require(set(targets) == set(entry["binaries"]), "all declared runtime bin targets exist")
            argv = ["cargo", "build", "--locked", "-p", entry["package"]]
            for name in entry["binaries"]:
                argv.extend(["--bin", name])
            argv.append("--message-format=json-render-diagnostics")
            record = {"package": entry["package"], "manifest": entry["manifest"],
                      "targets": targets, "argv": argv, "complete": False, "verified_prefix": []}
            self.report["plans"].append(record)
            raw = self.c.command("PREREQ_RUNTIME_BUILD_" + str(ordinal), argv,
                self.p.cfg["binary_wall_seconds"], workspace, admitted=False)
            found = {}
            for line in raw.splitlines():
                try:
                    item = json.loads(line)
                except (ValueError, UnicodeError):
                    continue
                if not isinstance(item, dict) or item.get("reason") != "compiler-artifact":
                    continue
                target = item.get("target", {})
                name = target.get("name")
                if item.get("package_id") != package["id"] or name not in targets:
                    continue
                expected = targets[name]
                require(target.get("kind") == expected["kind"]
                        and target.get("src_path") == expected["src_path"]
                        and item.get("profile", {}).get("test") is False,
                        "real non-test Cargo helper artifact")
                executable = item.get("executable")
                require(type(executable) is str and Path(executable).is_absolute(),
                        "actual helper executable path")
                path = Path(executable).resolve(strict=True)
                require(path.is_relative_to(self.c.target), "actual helper belongs to private target")
                value = {"path": str(path), "package_id": package["id"], "target": name,
                         "source_path": expected["src_path"], "target_directory": str(self.c.target)}
                require(name not in found or found[name] == value, "ambiguous Cargo artifact")
                found[name] = value
            require(set(found) == set(entry["binaries"]), "Cargo emitted every exact runtime helper")
            for name in sorted(found):
                value = found[name]
                self.records.append(value)
                self.p.binary = value
                self.p.observe_binary("AFTER_BUILD_" + name)
                record["verified_prefix"].append(name)
            record["complete"] = True
        require({row["target"] for row in self.records} ==
                {"codex", "codex-code-mode-host", "codex-linux-sandbox",
                 "test_stdio_server", "test_streamable_http_server", "codex-mcp-server"},
                "fixed complete six runtime helpers")
        for row in self.records:
            for name in {row["target"], row["target"].replace("-", "_")}:
                self.p.environment["CARGO_BIN_EXE_" + name] = row["path"]
            if row["target"] == "codex":
                self.p.environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = row["path"]

    def observe(self, label, cargo_may_have_rebuilt=False):
        boundary = {"label": label, "cargo_may_have_rebuilt": cargo_may_have_rebuilt,
                    "records": [], "complete": False}
        self.report["boundaries"].append(boundary)
        for value in self.records:
            previous = {"pin": dict(value["pin"]), "identity": list(value["identity"])}
            row = {"target": value["target"], "previous": previous, "complete": False}
            boundary["records"].append(row)
            observed = {key: field for key, field in value.items()
                        if key not in ("pin", "identity")} if cargo_may_have_rebuilt else value
            self.p.binary = observed
            self.p.observe_binary(label + "_" + value["target"])
            current = {"pin": dict(observed["pin"]), "identity": list(observed["identity"])}
            row.update({"observed": current, "unchanged": current == previous, "complete": True})
            if cargo_may_have_rebuilt:
                value.update(current)
        boundary["complete"] = True
