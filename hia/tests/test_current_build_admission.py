"""Exercise current build admission against real artifacts and controlled damage."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from native_producer_admission import admit_producer_inputs, native_mode
from native_archive_admission import selected as archive_selected
from native_archive_mutations import rejected_cases as rejected_archive_cases
from native_elf_naming_admission import selected as naming_selected
from native_elf_naming_mutations import rejected_cases as rejected_naming_cases
from native_elf_shared_admission import selected as shared_selected
from native_elf_shared_mutations import rejected_cases as rejected_shared_cases
from test_network_host_abi import native_inputs
from unified_diff_abi.admission import admit

ROOT = Path(__file__).resolve().parents[2]


def rejected_producer_cases(artifacts, original, check, damage):
    """Exercise original leaf constraints and full aggregate closure on real artifacts."""
    parent_path = artifacts / "native-producer/producer-receipt.json"
    parent = json.loads(parent_path.read_bytes())
    aggregate = parent["schema"] == "codex.hia.native-source-producer.v5"
    common = ("producer.elf", "execution.elf", "manifest.json", "cold.json", "selection.json")
    leaf_files = (*common, "sources.hiapack", "result.hiapack", "producer-receipt.json")
    leaves = ({index: parent_path.parent / "batches" / index / "producer-receipt.json"
               for index in parent["batches"]} if aggregate else {"single": parent_path})
    paths = {parent_path, *(parent_path.parent / name for name in common)}
    for path in leaves.values():
        paths.update(path.parent / name for name in leaf_files)
    for path in sorted(paths):
        damage("changed-native-producer-" + str(path.relative_to(parent_path.parent)), path,
               lambda raw: raw + b"\n")

    def producer_gate():
        return admit_producer_inputs(artifacts, json.loads((artifacts / "build.json").read_bytes()))

    def mutate(label, path, transform, replacements=None):
        replacements = {} if replacements is None else replacements
        build_path = artifacts / "build.json"
        captured = {item: item.read_bytes() for item in {path, parent_path, build_path, *replacements}}
        try:
            changed = transform(json.loads(captured[path]))
            for item, raw in replacements.items():
                item.write_bytes(raw)
            path.write_text(json.dumps(changed, indent=2, sort_keys=True) + "\n")
            if path != parent_path:
                top = json.loads(captured[parent_path])
                top["batches"][path.parent.name]["receipt_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
                parent_path.write_text(json.dumps(top, indent=2, sort_keys=True) + "\n")
            build = json.loads(captured[build_path])
            build["native_producer_receipt_sha256"] = hashlib.sha256(parent_path.read_bytes()).hexdigest()
            build_path.write_text(json.dumps(build, indent=2, sort_keys=True) + "\n")
            check(label, producer_gate, False)
        finally:
            for item, raw in captured.items():
                item.write_bytes(raw)

    for index, path in leaves.items():
        for key, value in (("budget_cpu_seconds", 11), ("seals", 0), ("returncode", 18)):
            mutate("rehashed-producer-" + index + "-" + key, path,
                   lambda data, key=key, value=value: {**data, key: value})
        mutate("rehashed-producer-" + index + "-nested-limit", path,
               lambda data: {**data, "limits": {**data["limits"], "cpu_seconds": 11}})
        mutate("rehashed-producer-" + index + "-environment", path,
               lambda data: {**data, "environment": {"PATH": "/usr/bin"}})

    if aggregate:
        mutate("rehashed-aggregate-module-count", parent_path,
               lambda data: {**data, "module_count": data["module_count"] + 1})
        mutate("rehashed-aggregate-environment", parent_path,
               lambda data: {**data, "environment": {"PATH": "/usr/bin"}})
        mutate("rehashed-aggregate-extra-environment", parent_path,
               lambda data: {**data, "environment": {**data["environment"], "EXTRA": ""}})
        mutate("rehashed-aggregate-budget-scope", parent_path,
               lambda data: {**data, "budget_scope": "aggregate"})
        sample_leaf = json.loads(next(iter(leaves.values())).read_bytes())
        for key in ("returncode", "seals", "stderr_bytes", "source_package_sha256", "result_sha256"):
            mutate("rehashed-aggregate-leaf-only-" + key, parent_path,
                   lambda data, key=key, value=sample_leaf[key]: {**data, key: value})

        def omit_batch(data):
            index = next(reversed(data["batches"]))
            lost = json.loads(leaves[index].read_bytes())["sources"]
            del data["batches"][index]
            for name in lost:
                del data["sources"][name]
                del data["objects"][name]
            data["batch_count"] = len(data["batches"])
            data["module_count"] = len(data["sources"])
            return data

        mutate("rehashed-aggregate-omits-locked-batch", parent_path, omit_batch)
        indexes = list(leaves)
        first, second = leaves[indexes[0]], leaves[indexes[1]]
        first_receipt = json.loads(first.read_bytes())
        replacements = {second.parent / name: (first.parent / name).read_bytes()
                        for name in ("sources.hiapack", "result.hiapack")}
        mutate("rehashed-aggregate-duplicates-batch-members", second,
               lambda data: first_receipt, replacements)
        mutate("rehashed-aggregate-child-is-not-original-leaf", second,
               lambda data: {**data, "schema": "codex.hia.native-source-producer.v5"})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    results = []
    report = {"schema": "codex.hia.current-build-admission.v1", "passed": False,
              "checks": results, "skipped": 0}
    try:
        with tempfile.TemporaryDirectory(prefix="hia-current-admission-") as temporary:
            artifacts = Path(temporary) / "artifacts"
            shutil.copytree(args.artifacts, artifacts)

            def network(profile="current-locked"):
                observed = {}
                native_inputs(artifacts / "network_host.so",
                              ROOT / "hia/network_host.hepta", profile, observed)
                return observed

            def unified():
                return admit(artifacts / "libcodex_hia_unified_diff.so",
                             "codex_hia_unified_diff", ROOT / "hia/unified_diff.hepta",
                             artifacts / "build.json",
                             ROOT / "hia/unified_diff_buffer_contract.json")

            def check(name, function, accepted):
                try:
                    function()
                except RuntimeError as error:
                    if accepted:
                        raise
                    results.append({"name": name, "accepted": False, "reason": str(error)})
                else:
                    if not accepted:
                        raise AssertionError(name + " accepted damaged or incompatible inputs")
                    results.append({"name": name, "accepted": True})

            def damage(name, path, transform, function=network):
                original = path.read_bytes()
                try:
                    path.write_bytes(transform(original))
                    check(name, function, False)
                finally:
                    path.write_bytes(original)

            def change_report(key, value):
                def change(raw):
                    data = json.loads(raw)
                    data[key] = value
                    return (json.dumps(data, indent=2) + "\n").encode()
                return change

            check("current-complete-network-admission", network, True)
            check("current-complete-unified-admission", unified, True)
            check("current-build-cannot-claim-historical43",
                  lambda: network("full-native43"), False)
            damage("changed-B2-image", artifacts / "bootstrap/B2.image.bin",
                   lambda raw: bytes([raw[0] ^ 1]) + raw[1:])
            damage("self-reported-compiler-without-lock-identity", artifacts / "build.json",
                   change_report("compiler_sha256", "0" * 64))
            damage("seed-only-is-not-native", artifacts / "build.json",
                   change_report("build_mode", "seed-only"))
            original = json.loads((artifacts / "build.json").read_bytes())
            incomplete = dict(original["modules"])
            incomplete.pop(next(reversed(incomplete)))
            damage("omitted-current-module", artifacts / "build.json",
                   change_report("modules", incomplete))
            toolchain = dict(original["toolchain"])
            toolchain["revision"] = "0" * 40
            damage("changed-producing-revision", artifacts / "build.json",
                   change_report("toolchain", toolchain))
            damage("changed-namespaced-library", artifacts / "libcodex_hia_network_host.so",
                   lambda raw: raw[:-1] + bytes([raw[-1] ^ 1]))
            damage("changed-static-link-record", artifacts / "network_host.link",
                   lambda raw: raw.replace(b"mode=native-selfhost", b"mode=seed-only"))
            damage("changed-unified-machine-object", artifacts / "unified_diff.o",
                   lambda raw: bytes([raw[0] ^ 1]) + raw[1:], unified)
            if native_mode(original):
                rejected_producer_cases(artifacts, original, check, damage)
            if archive_selected(original):
                rejected_archive_cases(artifacts, "network_host",
                                       lambda name: check(name, network, False))
            if naming_selected(original):
                rejected_naming_cases(artifacts, "network_host",
                                      lambda name: check(name, network, False))
            if shared_selected(original):
                rejected_shared_cases(artifacts, "network_host",
                                      lambda name: check(name, network, False))
            report["bootstrap_sha256"] = original["compiler_sha256"]
            report["build_report_sha256"] = hashlib.sha256(
                (args.artifacts / "build.json").read_bytes()).hexdigest()
            report["passed"] = True
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": len(results),
                      "report": str(args.report)}))


if __name__ == "__main__":
    main()
