"""Prepare and re-admit a portable selection from the actual pinned cold bootstrap."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HIA = Path(__file__).resolve().parent
SCHEMA = "codex.hia.native-source-preparation.v1"
ROLES = {
    "compiler": "compiler.image.bin", "producer": "producer/hia-source-build",
    "manifest": "producer/build.json", "cold_report": "cold.json",
    "nested_report": "cold.cold/qualification.json", "sourcekit": "producer/sourcekit.bin",
    "selection": "selection.json",
}
LIMITS = {"cold_qualification_seconds": 180, "cold_cleanup_seconds": 3,
          "official_cli_bootstrap_invocation_wall_seconds": 120,
          "official_cli_bootstrap_phase_wall_seconds": None,
          "production_cpu_seconds": 10, "production_address_bytes": 256 << 20,
          "production_stack_bytes": 8 << 20, "production_file_bytes": 16 << 20,
          "production_descriptors": 32, "production_core_bytes": 0,
          "production_core_dumpable": False, "production_wall_seconds": 20,
          "production_member_bytes": 1 << 20, "production_workspace_bytes": 1 << 20}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def decode(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate source preparation field")
            result[key] = value
        return result
    def finite(value):
        raise ValueError("nonfinite preparation JSON number: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=finite)


def exact(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(exact(actual[key], value) for key, value in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def pinned(hepta):
    hepta = Path(hepta).resolve(strict=True)
    lock = decode((HIA / "toolchain.json").read_bytes())
    def git(*args):
        return subprocess.check_output(["git", "-C", str(hepta), *args], text=True).strip()
    require(git("rev-parse", "HEAD") == lock["revision"] and
            git("status", "--porcelain", "--untracked-files=normal") == "",
            "source preparation requires the clean exact Hepta pin")
    return hepta, lock, {"revision": lock["revision"], "tree": git("rev-parse", "HEAD^{tree}"), "status": ""}


def official(hepta, name):
    spelling = str(hepta)
    if spelling not in sys.path:
        sys.path.insert(0, spelling)
    module = importlib.import_module(name)
    require(Path(module.__file__).resolve() == hepta / (name.replace(".", "/") + ".py"),
            "official source preparation module came from another checkout")
    return module


def contents(directory):
    result = {}
    for role, relative in ROLES.items():
        path = directory / relative
        require(not path.is_symlink() and path.is_file(), "missing or linked preparation input: " + role)
        result[role] = path.read_bytes()
    return result


def source_identity(pin, compiler, manifest, sourcekit):
    return {"schema": "codex.hia.native-source-identity.v1", "pin": pin,
            "compiler_sha256": sha(compiler), "producer_sha256": manifest["executable_sha256"],
            "sourcekit_sha256": sha(sourcekit),
            "source_manifest_sha256": sha(canonical(manifest["source_manifest"])),
            "builder_source_sha256": manifest["source_sha256"],
            "retained_compiler_profile": manifest["retained_compiler_profile"]}


def admit(directory, hepta, *, relocated=False):
    directory = Path(directory).resolve(strict=True)
    hepta, lock, pin = pinned(hepta)
    record_bytes = (directory / "preparation.json").read_bytes()
    record = decode(record_bytes)
    require(set(record) == {"schema", "status", "root", "pin", "driver_sha256", "lock_sha256", "files",
                           "identity", "limits", "steps", "host_bootstrap_and_cold_custody_driver",
                           "whole_native_delivery_qualified"}, "preparation receipt fields differ")
    require(record["schema"] == SCHEMA and record["status"] == "prepared" and
            exact(record["pin"], pin) and exact(record["limits"], LIMITS) and
            record["driver_sha256"] == sha(Path(__file__).read_bytes()) and
            record["lock_sha256"] == sha((HIA / "toolchain.json").read_bytes()) and
            record["host_bootstrap_and_cold_custody_driver"] is True and
            record["whole_native_delivery_qualified"] is False,
            "preparation pin, source, limits, status or ownership differs")
    original = Path(record["root"])
    require(original.is_absolute() and ".." not in original.parts and
            (relocated or original == directory), "preparation root identity differs")
    require(type(record["steps"]) is list and [row.get("name") for row in record["steps"]] ==
            ["official-cold-replay", "official-source-builder"] and
            all(row.get("status") == "passed" and type(row.get("elapsed_seconds")) in (int, float)
                and row["elapsed_seconds"] >= 0 for row in record["steps"]),
            "preparation omitted an actual bootstrap phase")
    raw = contents(directory)
    expected = {role: {"path": relative, "bytes": len(raw[role]), "sha256": sha(raw[role])}
                for role, relative in ROLES.items()}
    require(exact(record["files"], expected), "preparation input bytes or role inventory changed")
    require(sha(raw["compiler"]) == lock["bootstrap_sha256"], "prepared compiler differs from the lock")
    config = decode(raw["selection"])
    require(set(config) == {"schema", "producer", "manifest", "cold_report"} and
            config["schema"] == "codex.hia.native-source-selection.v1", "prepared selection fields differ")
    for role in ("producer", "manifest", "cold_report"):
        require(exact(config[role], {"path": str(original / ROLES[role]), "sha256": sha(raw[role])}),
                "prepared selection does not bind its exact local role")
    official(hepta, "tools.build_hia_json_preflight")
    from native_source_producer import select
    # This temporary locator changes paths only for re-admitting transported bytes.
    # The original production selection above remains captured and hash-bound.
    with tempfile.TemporaryDirectory(prefix="hia-prepared-selection-") as temporary:
        path = Path(temporary) / "selection.json"
        relocated_config = {"schema": config["schema"], **{
            role: {"path": str(directory / ROLES[role]), "sha256": sha(raw[role])}
            for role in ("producer", "manifest", "cold_report")}}
        path.write_bytes(canonical(relocated_config))
        selected, captured = select(path, directory / ROLES["compiler"])
        require(all(selected[key] == raw[role] for key, role in
                    (("producer", "producer"), ("manifest", "manifest"), ("cold_report", "cold_report"))),
                "official selection admitted different captured bytes")
    cold, nested, manifest = (decode(raw[name]) for name in ("cold_report", "nested_report", "manifest"))
    owner = cold["process_owner"]
    require(cold["nested_report"] == str(original / ROLES["nested_report"]) and
            cold["nested_report_sha256"] == sha(raw["nested_report"]) and
            exact(cold["qualification_wall_limit_seconds"], 180) and exact(cold["cleanup_wall_limit_seconds"], 3) and
            owner["status"] == "OWNED_PROCESS_COMPLETED" and exact(owner["returncode"], 0) and
            owner["timed_out"] is False and owner["exit_observed_before_deadline"] is True and
            owner["cleanup"]["complete"] is True, "cold process ownership or original deadline differs")
    require(nested["status"] == "SELF_HOSTED_FIXED_CORE_PASS" and
            nested["source_manifest"] == cold["source_manifest"] == manifest["source_manifest"] and
            type(nested["checks"]) is dict and bool(nested["checks"]) and
            all(value is True for value in nested["checks"].values()) and
            [row["case"] for row in nested["generations"]] == ["B1", "B2", "B3"] and
            all(row["produced_sha256"] == lock["bootstrap_sha256"] for row in nested["generations"]) and
            nested["seed"]["artifact_sha256"] == cold["seed_sha256"] and
            manifest["sourcekit_sha256"] == sha(raw["sourcekit"]) and
            manifest["native_self_repack_equal"] is True,
            "actual cold generations, sourcekit or nested qualification differ")
    identity = source_identity(pin, raw["compiler"], manifest, raw["sourcekit"])
    require(exact(record["identity"], identity), "portable producer identity differs from admitted bytes")
    inputs = {directory / relative: sha(raw[role]) for role, relative in ROLES.items()}
    inputs[directory / "preparation.json"] = sha(record_bytes)
    return {"identity": identity, "selection_sha256": sha(raw["selection"]),
            "preparation_sha256": sha(record_bytes), "original_root": str(original), "inputs": inputs}

def prepare(hepta, output):
    hepta, lock, pin = pinned(hepta)
    requested = Path(output).absolute()
    require(not any(path.is_symlink() for path in (requested, *requested.parents)),
            "preparation output cannot traverse symbolic links")
    output = requested.resolve()
    require(not output.is_relative_to(HIA.parent) and not output.is_relative_to(hepta),
            "preparation output must be outside both source checkouts")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    steps = []
    record = {"schema": SCHEMA, "status": "running", "root": str(output), "pin": pin,
              "driver_sha256": sha(Path(__file__).read_bytes()),
              "lock_sha256": sha((HIA / "toolchain.json").read_bytes()), "limits": LIMITS,
              "steps": steps, "host_bootstrap_and_cold_custody_driver": True,
              "whole_native_delivery_qualified": False}
    try:
        started = time.monotonic()
        cold = official(hepta, "tools.replay_hia_selfhost_cold").cold_replay(output / "cold.json")
        require(cold["status"] == "COLD_SELFHOST_REPLAY_PASS", "official cold replay did not pass")
        steps.append({"name": "official-cold-replay", "status": "passed",
                      "elapsed_seconds": time.monotonic() - started,
                      "entry": "tools.replay_hia_selfhost_cold.cold_replay"})
        nested_path = output / ROLES["nested_report"]
        require(cold["nested_report"] == str(nested_path) and
                sha(nested_path.read_bytes()) == cold["nested_report_sha256"],
                "official nested cold report path or bytes differ")
        actual_b3 = output / "cold.cold/qualification.evidence/B3.image.bin"
        compiler = actual_b3.read_bytes()
        require(sha(compiler) == lock["bootstrap_sha256"] and
                cold["generation_sha256"] == [lock["bootstrap_sha256"]] * 3,
                "cold bootstrap did not produce the locked fixed point")
        (output / ROLES["compiler"]).write_bytes(compiler)
        (output / ROLES["compiler"]).chmod(0o400)
        started = time.monotonic()
        official(hepta, "tools.build_hia_source_build").build(
            output / "producer", output / ROLES["compiler"], output / "cold.json")
        steps.append({"name": "official-source-builder", "status": "passed",
                      "elapsed_seconds": time.monotonic() - started,
                      "entry": "tools.build_hia_source_build.build"})
        config = {"schema": "codex.hia.native-source-selection.v1", **{
            role: {"path": str(output / ROLES[role]), "sha256": sha((output / ROLES[role]).read_bytes())}
            for role in ("producer", "manifest", "cold_report")}}
        (output / "selection.json").write_bytes(canonical(config))
        raw = contents(output)
        manifest = decode(raw["manifest"])
        record["files"] = {role: {"path": relative, "bytes": len(raw[role]), "sha256": sha(raw[role])}
                           for role, relative in ROLES.items()}
        record["identity"] = source_identity(pin, compiler, manifest, raw["sourcekit"])
        record["status"] = "prepared"
        (output / "preparation.json").write_bytes(canonical(record))
        admitted = admit(output, hepta)
        require(admitted["identity"] == record["identity"], "prepared identity changed during admission")
        require(pinned(hepta)[2] == pin, "compiler checkout changed during preparation")
        return record
    except BaseException as error:
        record.update(status="failed", error=type(error).__name__ + ": " + str(error))
        (output / "preparation.json").write_bytes(canonical(record))
        raise


def producing_build(directory, prepared):
    """Bind the prepared bytes to the actual selected component build."""
    from native_source_producer import MODE, SOURCES
    import native_elf_naming_backend as naming
    directory = Path(directory)
    build_raw = (directory / "producing-build.json").read_bytes()
    producer_raw = (directory / "producing-receipt.json").read_bytes()
    build, receipt = decode(build_raw), decode(producer_raw)
    lock_raw = (HIA / "toolchain.json").read_bytes()
    require(build["status"] == "built" and build["build_mode"] == MODE and
            build["compiler_fixed_point"] is True and
            exact(build["toolchain"], decode(lock_raw)) and
            build["toolchain_lock_sha256"] == sha(lock_raw) and
            build["build_driver_sha256"] == sha((HIA / "build.py").read_bytes()) and
            build["compiler_sha256"] == prepared["identity"]["compiler_sha256"] and
            build["native_producer_receipt_sha256"] == sha(producer_raw),
            "component build does not bind this actual prepared producer")
    selected_layout = "source_package_framing" in build
    if selected_layout:
        require(build["source_package_framing"] == "native-hia-source-package-layout-v1" and
                build["object_naming"] == naming.MODE and
                receipt["source_package_framing"] == build["source_package_framing"] and
                receipt["legacy_package_called"] is False and
                receipt["source_layout_recipe_sha256"] == build["native_source_layout_recipe_sha256"],
                "component source layout selection or emission differs")
    expected_schema = ("codex.hia.native-source-producer.v6" if selected_layout else
                       "codex.hia.native-source-producer.v5" if build["object_naming"] == naming.MODE else
                       "codex.hia.native-source-producer.v2")
    import native_source_batches as batches
    complete_batches = receipt.get("schema") in batches.SCHEMAS
    native_batches = receipt.get("schema") == batches.NATIVE_SCHEMA
    if complete_batches:
        require((build["object_naming"] == naming.MODE) is native_batches and
                (build.get("native_producer_batch_schema") == batches.NATIVE_SCHEMA) is native_batches,
                "complete source preparation startup selection differs")
        context = directory / "producing-native"
        batch_directory = context / "native-producer" if native_batches else directory / "producing-batches"
        admitted_batches = batches.admit(batch_directory, receipt,
            compiler_sha256=prepared["identity"]["compiler_sha256"], source_root=HIA,
            names=batches.expected_names(build))
        if native_batches:
            sys.path.insert(0, str(HIA / "tests"))
            from native_producer_admission import admit as admit_producing_native
            admit_producing_native(context, build, HIA)
        for field in ("modules", "platform_components"):
            require(set(build[field]) == set(build["toolchain"].get(field, [])),
                    "complete source build omitted locked components")
            for name, row in build[field].items():
                raw, obj = admitted_batches["sources"][name], admitted_batches["objects"][name]
                expected = {"schema": "codex.hia.native-source-compilation.v1", "case": name,
                    "status": "produced", "transport": "sealed-native-source-cli",
                    "producer_receipt_sha256": sha(producer_raw),
                    "compiler_sha256": prepared["identity"]["compiler_sha256"],
                    "source_unchanged": True, "source_sha256": sha(raw), "input_sha256": sha(raw),
                    "input_bytes": len(raw), "produced_sha256": sha(obj), "produced_bytes": len(obj)}
                require(exact(row["compilation"], expected),
                        "component compilation does not bind its actual source batch")
        expected_schema = receipt["schema"]
    require(receipt["schema"] == expected_schema and receipt["status"] == "built" and
            receipt["build_mode"] == MODE and receipt["inputs_unchanged"] is True and
            receipt["compiler_sha256"] == prepared["identity"]["compiler_sha256"],
            "component producer mode, compiler or custody differs")
    for role, key in (("selection", "config_sha256"), ("producer", "producer_sha256"),
                      ("manifest", "producer_manifest_sha256"), ("cold_report", "cold_report_sha256")):
        require(receipt[key] == sha((directory / ROLES[role]).read_bytes()),
                "component producer used a different " + role)
    for key, name in SOURCES.items():
        require(receipt[key] == sha((HIA / name).read_bytes()), "component producer helper source differs")
    checks = ["complete-official-cold-preparation", "locked-real-b3", "native-source-self-repack",
              "complete-source-manifest", "original-budgets", "local-selection-roles",
              "current-component-build", "actual-producer-receipt", "selection-used-by-build",
              "producer-used-by-build", "manifest-used-by-build", "cold-report-used-by-build",
              "producer-helper-sources"]
    if complete_batches:
        checks.extend(["all-original-bounded-batches", "complete-locked-source-inventory",
                       "original-cumulative-budget", "actual-child-producer-receipts"])
    if native_batches:
        checks.extend(["shared-native-startup-image-and-original-invocations",
                       "all-native-source-layout-package-invocations" if selected_layout else
                       "original-legacy-framing-with-native-startup"])
    return {"schema": "codex.hia.native-source-preparation-check.v1", "status": "passed",
            "checks": len(checks), "checks_detail": checks, "identity": prepared["identity"],
            "selection_sha256": prepared["selection_sha256"],
            "preparation_sha256": prepared["preparation_sha256"],
            "producing_build_sha256": sha(build_raw), "producing_receipt_sha256": sha(producer_raw),
            "whole_native_delivery_qualified": False}


def capture(preparation, selection, hepta, artifacts, output):
    preparation, selection = Path(preparation).resolve(strict=True), Path(selection).resolve(strict=True)
    admitted = admit(preparation, hepta)
    require(selection == preparation / "selection.json", "selected producer is not the freshly prepared role")
    artifacts, output = Path(artifacts).resolve(strict=True), Path(output).resolve()
    require(not output.exists(), "source preparation capture requires a fresh directory")
    output.mkdir(parents=True, mode=0o700)
    captured = {}
    for role, relative in ROLES.items():
        source, target = preparation / relative, output / relative
        raw = source.read_bytes()
        require(sha(raw) == admitted["inputs"][source], "prepared input changed before capture")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        captured[source] = sha(raw)
    raw = (preparation / "preparation.json").read_bytes()
    require(sha(raw) == admitted["preparation_sha256"], "preparation receipt changed before capture")
    (output / "preparation.json").write_bytes(raw)
    captured[preparation / "preparation.json"] = sha(raw)
    for relative, name in (("build.json", "producing-build.json"),
                           ("native-producer/producer-receipt.json", "producing-receipt.json")):
        source = artifacts / relative;raw = source.read_bytes()
        (output / name).write_bytes(raw);captured[source] = sha(raw)
    for role, name in (("selection", "selection.json"), ("producer", "producer.elf"),
                       ("manifest", "manifest.json"), ("cold_report", "cold.json")):
        source = artifacts / "native-producer" / name
        require(source.read_bytes() == (output / ROLES[role]).read_bytes(),
                "actual build captured a different prepared " + role)
        captured[source] = sha(source.read_bytes())
    import native_source_batches as batches
    producer_receipt = decode((output / "producing-receipt.json").read_bytes())
    if producer_receipt.get("schema") in batches.SCHEMAS:
        native_batches = producer_receipt["schema"] == batches.NATIVE_SCHEMA
        destination = output / "producing-native/native-producer" if native_batches else output / "producing-batches"
        for relative in batches.evidence_paths(producer_receipt):
            source = artifacts / "native-producer" / relative
            target = destination / relative
            raw = source.read_bytes()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            captured[source] = sha(raw)
        if native_batches:
            sys.path.insert(0, str(HIA / "tests"))
            from native_elf_remainders_admission import fixture_inputs as remainder_inputs
            context = output / "producing-native"
            paths = remainder_inputs(artifacts, HIA, context, True)
            if "source_package_framing" in producer_receipt:
                from native_source_layout_admission import fixture_inputs as layout_inputs
                paths.update(layout_inputs(artifacts, HIA, context))
            build = decode((output / "producing-build.json").read_bytes())
            paths[context / "native-elf-naming/backend.json"] = (artifacts / "native-elf-naming/backend.json").read_bytes()
            for name in batches.expected_names(build):
                for suffix in (".o", ".input.bin"):
                    relative = name + suffix
                    paths[context / relative] = (artifacts / relative).read_bytes()
            for target, raw in paths.items():
                if not target.is_relative_to(context):
                    continue
                source = artifacts / target.relative_to(context)
                require(source.read_bytes() == raw, "native source preparation input changed before capture")
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    require(target.read_bytes() == raw, "native source preparation duplicate capture differs")
                else:
                    target.write_bytes(raw)
                captured[source] = sha(raw)
    checked = admit(output, hepta, relocated=True)
    report = producing_build(output, checked)
    report["evidence"] = {str(path.relative_to(output)): {"sha256": sha(path.read_bytes()), "bytes": path.stat().st_size}
                          for path in sorted(output.rglob("*")) if path.is_file()}
    for path, digest in captured.items():
        require(sha(path.read_bytes()) == digest, "source preparation or actual build custody changed")
    return report, captured


def replay(directory, hepta, expected):
    directory = Path(directory).resolve(strict=True)
    require(type(expected.get("evidence")) is dict, "prepared source evidence manifest missing")
    paths = {str(path.relative_to(directory)): path for path in directory.rglob("*") if path.is_file()}
    require(set(paths) == set(expected["evidence"]), "prepared source evidence inventory differs")
    for name, path in paths.items():
        raw = path.read_bytes()
        require(exact(expected["evidence"][name], {"sha256": sha(raw), "bytes": len(raw)}),
                "transported prepared source evidence changed: " + name)
    admitted = admit(directory, hepta, relocated=True)
    observed = producing_build(directory, admitted)
    require(exact(observed, {key: value for key, value in expected.items() if key != "evidence"}),
            "prepared source report differs from actual captured evidence")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = prepare(args.hepta_root, args.output)
    print(json.dumps({"status": report["status"], "selection": str(args.output.resolve() / "selection.json"),
                      "identity": report["identity"], "whole_native_delivery_qualified": False}))


if __name__ == "__main__":
    main()
