"""Exercise current build admission against real artifacts and controlled damage."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from native_producer_admission import native_mode
from native_archive_admission import selected as archive_selected
from native_archive_mutations import rejected_cases as rejected_archive_cases
from native_elf_naming_admission import selected as naming_selected
from native_elf_naming_mutations import rejected_cases as rejected_naming_cases
from native_elf_shared_admission import selected as shared_selected
from native_elf_shared_mutations import rejected_cases as rejected_shared_cases
from native_source_layout_mutations import selected as layout_selected, rejected_cases as rejected_layout_cases
from test_network_host_abi import native_inputs
from unified_diff_abi.admission import admit

ROOT = Path(__file__).resolve().parents[2]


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
                import native_source_batches as batches
                producer = json.loads((artifacts / "native-producer/producer-receipt.json").read_bytes())
                producer_paths = (batches.evidence_paths(producer) if producer.get("schema") in batches.SCHEMAS else
                    [Path(name) for name in ("producer.elf", "execution.elf", "manifest.json", "cold.json",
                                            "selection.json", "sources.hiapack", "result.hiapack")])
                for name in [*producer_paths, Path("producer-receipt.json")]:
                    damage("changed-native-producer-" + str(name), artifacts / "native-producer" / name,
                           lambda raw: raw + b"\n")
                producer_path = artifacts / "native-producer/producer-receipt.json"
                for key, value in (("budget_cpu_seconds", 11), ("seals", 0), ("returncode", 18)):
                    producer_raw = producer_path.read_bytes()
                    build_raw = (artifacts / "build.json").read_bytes()
                    try:
                        data = json.loads(producer_raw); data[key] = value
                        producer_path.write_text(json.dumps(data, indent=2) + "\n")
                        build = json.loads(build_raw)
                        build["native_producer_receipt_sha256"] = hashlib.sha256(producer_path.read_bytes()).hexdigest()
                        (artifacts / "build.json").write_text(json.dumps(build, indent=2) + "\n")
                        check("rehashed-producer-" + key, network, False)
                    finally:
                        producer_path.write_bytes(producer_raw)
                        (artifacts / "build.json").write_bytes(build_raw)
            if archive_selected(original):
                rejected_archive_cases(artifacts, "network_host",
                                       lambda name: check(name, network, False))
            if naming_selected(original):
                rejected_naming_cases(artifacts, "network_host",
                                      lambda name: check(name, network, False))
            if shared_selected(original):
                rejected_shared_cases(artifacts, "network_host",
                                      lambda name: check(name, network, False))
            if layout_selected(original):
                check("source-layout-unchanged", network, True)
                rejected_layout_cases(artifacts, "network_host",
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
