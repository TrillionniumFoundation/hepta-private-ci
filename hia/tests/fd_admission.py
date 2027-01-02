"""Bind FD execution to the producing source, complete build and fixed compiler."""
import hashlib
import json
from pathlib import Path
import sys

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
from fd_archive import PROFILES, adapter_text, members
from fd_build import receipt_fields, record_inputs
from build import text_section
from native_archive_admission import admit as admit_archive
from native_fd_link_receipt_admission import admit as admit_fd_receipt
from native_producer_admission import admit as admit_source_producer, compilation as source_compilation, native_mode


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise RuntimeError(message)


def admit(directory, module="fd_transfer"):
    profile, entry, policy_name, _, _ = PROFILES[module]
    directory = Path(directory).resolve(strict=True)
    report = directory / "build.json"
    lock_path = HIA / "toolchain.json"
    lock, build = json.loads(lock_path.read_text()), json.loads(report.read_text())
    source_producer = native_mode(build)
    require(build["status"] == "built" and build["compiler_fixed_point"] is True,
            "FD requires an actual complete native build")
    require(build["toolchain"] == lock and module in lock.get("platform_components", [])
            and lock.get(module + "_profile") == profile and
            set(build["platform_components"]) == set(lock["platform_components"]) and
            set(build["modules"]) == set(lock["modules"]), "FD locked inventory differs")
    paths = {report: sha(report)}
    paths.update(admit_archive(directory, build))
    if source_producer:
        paths.update(admit_source_producer(directory, build))

    def bind(path, expected):
        require(sha(path) == expected, "FD input changed: " + str(path))
        paths[path] = expected

    for path, key in ((lock_path, "toolchain_lock_sha256"),
                      (HIA / "build.py", "build_driver_sha256"),
                      (HIA / "cargo_build.rs", "cargo_helper_sha256")):
        bind(path, build[key])
    for key, name in record_inputs(lock).items():
        bind(HIA / name, build[key])
    compiler = lock["bootstrap_sha256"]
    require(build["compiler_sha256"] == compiler and
            [v["case"] for v in build["bootstrap_generations"]] == ["B1", "B2", "B3"],
            "FD compiler fixed point differs")
    for stage in build["bootstrap_generations"]:
        require(stage["status"] == "returned" and stage["abi_status"] == 0 and
                stage["source_unchanged"] is True and not stage["forbidden_compiler_modules_loaded"]
                and stage["produced_sha256"] == compiler, "FD compiler generation incomplete")
        bind(directory / "bootstrap" / (stage["case"] + ".image.bin"), compiler)
    row = build["platform_components"][module]
    require(row["entry_profile"] == profile, "FD entry profile differs")
    bind(HIA / (module + ".hepta"), row["source_sha256"])
    bind(directory / (module + ".so"), row["library_sha256"])
    compilation = row["compilation"]
    if source_producer:
        source_compilation(build, row, module, directory)
    else:
        require(compilation["status"] == "returned" and compilation["abi_status"] == 0
                and compilation["source_unchanged"] is True and
                not compilation["forbidden_compiler_modules_loaded"] and
                compilation["image_sha256"] == compilation["artifact_sha256"] == compiler,
                "FD native policy compilation differs")
    bind(directory / (module + ".o"), compilation["produced_sha256"])
    inventory = row["object_inventory"]
    require(inventory["object_sha256"] == compilation["produced_sha256"] and
            inventory["exports"] == ["f0"] and not inventory["undefined_symbols"] and
            not inventory["external_relocations"], "FD HIA policy has an external import")
    abi = row["fd_link_abi"]
    require(abi["symbol"] == entry and abi["policy_symbol"] == policy_name and
            abi["adapter_member"] == "adapter.o" and abi["policy_member"] == "policy.o",
            "FD public/internal symbols differ")
    expected = {"policy_object": module + ".namespaced.o", "adapter_object": module + ".adapter.o",
                "archive": "lib" + entry + ".a", "library": "lib" + entry + ".so"}
    for key, name in expected.items():
        require(abi[key] == name, "FD artifact name differs")
        bind(directory / name, abi[key + "_sha256"])
    policy = (directory / expected["policy_object"]).read_bytes()
    adapter = (directory / expected["adapter_object"]).read_bytes()
    require(text_section(policy) == text_section((directory / (module + ".o")).read_bytes()),
            "FD namespacing changed HIA instructions")
    require(hashlib.sha256(text_section(policy)).hexdigest() == abi["policy_text_sha256"]
            and hashlib.sha256(adapter_text(adapter, module)).hexdigest() == abi["adapter_text_sha256"],
            "FD instruction identity differs")
    require(members((directory / expected["archive"]).read_bytes()) ==
            {"adapter.o/": adapter, "policy.o/": policy}, "FD archive contents differ")
    version, fields = receipt_fields(build, paths[report], module)
    expected_receipt = (f"codex.hia.fd-static-link.{version}\n"
                        + "".join(f"{key}={value}\n" for key, value in fields)).encode("ascii")
    receipt = directory / (module + ".link")
    require(receipt.read_bytes() == expected_receipt, "FD static-link receipt differs")
    bind(receipt, hashlib.sha256(expected_receipt).hexdigest())
    paths.update(admit_fd_receipt(directory, build))
    return paths


def unchanged(paths):
    for path, digest in paths.items():
        require(sha(path) == digest, "FD input custody changed: " + str(path))
