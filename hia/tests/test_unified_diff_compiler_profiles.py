"""Check exact compiler/object profiles using two complete native builds."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

FILES = ("hia/unified_diff.hepta", "hia/unified_diff_buffer_contract.json",
         "hia/toolchain.json", "hia/build.py", "hia/cargo_build.rs")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(value, message):
    if not value:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("repo", "old-repo", "old-artifacts", "new-artifacts", "output-dir", "report"):
        parser.add_argument("--" + option, type=Path, required=True)
    args = parser.parse_args()
    for name in ("repo", "old_repo", "old_artifacts", "new_artifacts"):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    args.output_dir, args.report = args.output_dir.resolve(), args.report.resolve()
    require(not args.output_dir.exists() and not args.report.exists(), "outputs must be new")
    for output in (args.output_dir, args.report):
        require(not any(output == root or output.is_relative_to(root) for root in (
            args.repo, args.old_repo, args.old_artifacts, args.new_artifacts)),
            "evidence must be outside original sources and native builds")
    require(sys.flags.optimize == 0, "qualification cannot disable assertions")
    sys.path.insert(0, str(args.repo / "hia/tests"))
    from unified_diff_abi import admission
    args.output_dir.mkdir(parents=True)
    report = {"schema": "codex.hia.unified-diff-compiler-profiles.v1", "passed": False,
              "checks": [], "skipped": 0, "whole_product_qualified": False,
              "native_semantic_qualification": False, "started_unix": time.time(),
              "sources": {}, "inputs": []}
    observed = {}
    def watch(path):
        path = Path(path).resolve(strict=True)
        value = admission.binding(path)
        require(observed.setdefault(str(path), value) == value, "original input changed")
        return value
    try:
        watch(Path(__file__))
        watch(Path(admission.__file__))
        watch(args.repo / "hia/tests/toolchain_identity.py")
        originals = {"old": (args.old_repo, args.old_artifacts), "new": (args.repo, args.new_artifacts)}
        fixtures = {}
        for name, (repo, native) in originals.items():
            lock = json.loads((repo / "hia/toolchain.json").read_bytes())
            identity = (lock["revision"], lock["bootstrap_sha256"])
            require(identity in admission.OBJECT_PROFILES, "actual compiler not admitted")
            actual = admission.admit(native / "libcodex_hia_unified_diff.so", admission.SYMBOL,
                repo / "hia/unified_diff.hepta", native / "build.json",
                repo / "hia/unified_diff_buffer_contract.json")
            for item in actual:
                watch(item["path"])
            copied_repo, copied_native = args.output_dir / name / "source", args.output_dir / name / "native"
            source_files = {repo / relative for relative in FILES}
            source_files.update(Path(item["path"]) for item in actual
                                if Path(item["path"]).is_relative_to(repo))
            build = json.loads((native / "build.json").read_bytes())
            if admission.native_mode(build):
                for section in ("modules", "platform_components"):
                    names = build["toolchain"].get(section, [])
                    require(set(build.get(section, {})) == set(names),
                            "actual source producer module inventory differs")
                    for module in names:
                        source = repo / "hia" / (module + ".hepta")
                        require(watch(source)["sha256"] == build[section][module]["source_sha256"],
                                "actual source producer module input differs")
                        source_files.add(source)
            for source in sorted(source_files):
                relative = source.relative_to(repo)
                target = copied_repo / relative
                expected = watch(source)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                require(admission.binding(target) == dict(expected, path=str(target.resolve())),
                        "fixture source copy differs from the actual producing input")
                admission.validate_binding(expected)
            shutil.copytree(native, copied_native)
            fixtures[name] = (copied_repo, copied_native, identity)
            report["sources"][name] = {"repo": str(repo), "artifacts": str(native),
                "revision": identity[0], "bootstrap_sha256": identity[1],
                "raw_object": watch(native / "unified_diff.o"),
                "namespaced_object": watch(native / "unified_diff.namespaced.o"),
                "complete_original_admission": True}
        require(fixtures["old"][2][0] == "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
                and fixtures["new"][2][0] == "dc7c2d68440cc030426054e19665b6f20a85290a",
                "actual compiler identities differ from the upgrade")

        def invoke(name, artifacts=None):
            repo, native, _ = fixtures[name]
            native = artifacts or native
            return admission.admit(native / "libcodex_hia_unified_diff.so", admission.SYMBOL,
                repo / "hia/unified_diff.hepta", native / "build.json",
                repo / "hia/unified_diff_buffer_contract.json")

        def check(name, accepted, function, expected_reason=None, changed=None):
            try:
                function()
            except RuntimeError as error:
                require(not accepted, name + " rejected original build: " + str(error))
                require(expected_reason is None or expected_reason in str(error),
                        name + " failed at a different boundary: " + str(error))
                row = {"name": name, "accepted": False, "reason": str(error)}
            else:
                require(accepted, name + " admitted incompatible compiler/object inputs")
                row = {"name": name, "accepted": True}
            if changed:
                row["mutated_inputs"] = changed
            report["checks"].append(row)

        def mutate(name, label, updates, expected_reason):
            before = {path: path.read_bytes() for path in updates}
            mutations = []
            try:
                for index, (path, data) in enumerate(updates.items()):
                    path.write_bytes(data)
                    retained = args.output_dir / "mutated-inputs" / (name + "-" + label) / (str(index) + "-" + path.name)
                    retained.parent.mkdir(parents=True, exist_ok=True)
                    retained.write_bytes(data)
                    mutations.append({"fixture_path": str(path), "retained": admission.binding(retained)})
                check(name + "-" + label, False, lambda: invoke(name), expected_reason, mutations)
            finally:
                for path, data in before.items():
                    path.write_bytes(data)
                    require(path.read_bytes() == data, "fixture restoration failed")

        for name in ("old", "new"):
            other = "new" if name == "old" else "old"
            repo, native, identity = fixtures[name]
            other_native, other_identity = fixtures[other][1:]
            lock_path = repo / "hia/toolchain.json"
            lock = json.loads(lock_path.read_bytes())
            check(name + "-complete-actual-profile", True, lambda name=name: invoke(name))
            for label, revision, bootstrap in (
                ("mixed-bootstrap", identity[0], other_identity[1]),
                ("unknown-revision", "f" * 40, identity[1]),
                ("unknown-bootstrap", identity[0], "e" * 64),
                ("uppercase-revision", identity[0].upper(), identity[1]),
                ("uppercase-bootstrap", identity[0], identity[1].upper()),
            ):
                changed = dict(lock, revision=revision, bootstrap_sha256=bootstrap)
                reason = "exact lowercase" if label.startswith("uppercase") else "no admitted object profile"
                mutate(name, label, {lock_path: (json.dumps(changed, indent=2) + "\n").encode()}, reason)
            mutate(name, "other-raw-object",
                {native / "unified_diff.o": (other_native / "unified_diff.o").read_bytes()},
                "compiled machine objects differ")
            changed_build = json.loads((native / "build.json").read_bytes())
            raw_other = (other_native / "unified_diff.namespaced.o").read_bytes()
            changed_build["modules"]["unified_diff"]["codex_link_abi"]["object_sha256"] = hashlib.sha256(raw_other).hexdigest()
            mutate(name, "other-namespaced-object-with-rebound-receipt", {
                native / "unified_diff.namespaced.o": raw_other,
                native / "build.json": (json.dumps(changed_build, indent=2) + "\n").encode(),
            }, "compiled machine objects differ")
            changed_build = json.loads((native / "build.json").read_bytes())
            changed_build["compiler_sha256"] = other_identity[1]
            mutate(name, "self-reported-other-compiler", {
                native / "build.json": (json.dumps(changed_build, indent=2) + "\n").encode(),
            }, "genuine complete fixed-point native build")
            check(name + "-other-complete-artifacts", False,
                lambda name=name, other_native=other_native: invoke(name, other_native),
                "genuine complete fixed-point native build")
            invoke(name)
        require(len(report["checks"]) == 20 and sum(row["accepted"] for row in report["checks"]) == 2,
                "complete two-profile control inventory differs")
        for record in observed.values():
            admission.validate_binding(record)
        report["inputs"] = list(observed.values())
        report["all_original_inputs_unchanged"] = True
        report["passed"] = True
    finally:
        report["finished_unix"] = time.time()
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print(json.dumps({"passed": report["passed"], "checks": len(report["checks"]),
                      "report": str(args.report), "sha256": sha(args.report)}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
