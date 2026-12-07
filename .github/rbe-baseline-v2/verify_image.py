#!/usr/bin/python3
"""Verify a proposed new baseline without asserting equivalence to the retired base."""

import hashlib
import json

from common import CONFIG_FIELDS, require, unpack_oci, verify_diff_ids
from build_image import retained_files

PREFIX = "usr/local/share/hepta-rbe-baseline-v2/"
HELPER = "usr/local/lib/hepta-rbe-openssh/"
RECEIPTS = "usr/local/share/hepta-rbe-openssh/"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_c_toolchain_smoke(smoke, arch, installed_packages):
    require(
        all(name + ":" + arch in installed_packages for name in ("gcc", "libc6-dev")),
        "required runtime C compiler packages missing",
    )
    require(
        smoke["schema"] == "hepta.rbe-c11-fixture-smoke.v1"
        and smoke["architecture"] == arch
        and smoke["executable_smoke_passed"] is True
        and smoke["shared_library_smoke_passed"] is True
        and smoke["original_test_fixtures_replaced"] is False
        and smoke["original_tests_qualified"] is False,
        "real C11 executable/shared-library smoke differs",
    )
    for name in ("executable", "shared_library"):
        elf = smoke[name]
        require(
            elf["elf_machine"] == {"amd64": 62, "arm64": 183}[arch]
            and elf["elf_type"] in ((3,) if name == "shared_library" else (2, 3))
            and type(elf["bytes"]) is int
            and elf["bytes"] >= 64
            and len(elf["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in elf["sha256"]),
            "compiled C11 fixture identity differs",
        )
    compiler = smoke["compiler"]
    require(
        compiler["logical"] == "/usr/bin/cc"
        and compiler["resolved"].startswith("/usr/bin/")
        and compiler["resolved"][len("/usr/bin/") :] not in ("", ".", "..")
        and "/" not in compiler["resolved"][len("/usr/bin/") :]
        and compiler["uid"] == compiler["gid"] == 0
        and compiler["mode"] == 0o755,
        "native C compiler file identity differs",
    )
    return compiler


def verify(root, source, arch, identity, baseline, labels):
    lock_raw = (source / ".github/rbe-baseline-v2/inputs.json").read_bytes()
    lock = json.loads(lock_raw)
    descriptor, manifest, manifest_raw, config = unpack_oci(
        root / "image.oci.tar", root / "oci"
    )
    require(
        config["architecture"] == arch and config["os"] == "linux",
        "image platform mismatch",
    )
    require(
        baseline["Architecture"] == arch and baseline["Os"] == "linux",
        "Ubuntu base platform mismatch",
    )
    actual = config["config"]
    require(
        actual["User"] == "ubuntu" and actual["WorkingDir"] == "/workspace",
        "new baseline run identity mismatch",
    )
    for field in CONFIG_FIELDS:
        if field not in ("User", "WorkingDir"):
            require(
                actual.get(field) == baseline["Config"].get(field),
                "Ubuntu execution contract changed: " + field,
            )
    expected_labels = dict(baseline["Config"].get("Labels") or {})
    expected_labels.update(labels)
    require(actual.get("Labels") == expected_labels, "source labels mismatch")
    original_layers = baseline["RootFS"]["Layers"]
    require(
        original_layers
        and config["rootfs"]["type"] == "layers"
        and config["rootfs"]["diff_ids"][: len(original_layers)] == original_layers
        and len(config["rootfs"]["diff_ids"]) > len(original_layers),
        "pinned Ubuntu rootfs prefix changed",
    )
    verify_diff_ids(root / "oci", manifest, config)
    wanted = {
        HELPER + "image_prepare.py",
        HELPER + "tool_supply.py",
        "usr/bin/ssh-keygen",
        RECEIPTS + "install.json",
        RECEIPTS + "tool-test.json",
        PREFIX + "inputs.json",
        PREFIX + "prepare_baseline.py",
        PREFIX + "baseline.json",
        PREFIX + "smoke.json",
        "usr/local/bin/dotslash",
    }
    files = retained_files(root / "oci", manifest, wanted)
    protected = {"uid": 0, "gid": 0, "mode": 0o444}
    for directory, name, local in (
        (HELPER, "image_prepare.py", ".github/rbe-openssh/image_prepare.py"),
        (HELPER, "tool_supply.py", ".github/rbe-openssh/tool_supply.py"),
        (PREFIX, "inputs.json", ".github/rbe-baseline-v2/inputs.json"),
        (PREFIX, "prepare_baseline.py", ".github/rbe-baseline-v2/prepare_baseline.py"),
    ):
        raw, mode = files[directory + name]
        require(
            raw == (source / local).read_bytes() and mode == protected,
            "protected image source changed: " + local,
        )
    for name in ("baseline.json", "smoke.json"):
        require(
            files[PREFIX + name][1] == protected,
            "new baseline receipt protection mismatch",
        )
    installed_raw, mode = files[RECEIPTS + "install.json"]
    require(
        mode == {"uid": 0, "gid": 0, "mode": 0o644},
        "installer receipt protection mismatch",
    )
    smoke_raw, mode = files[RECEIPTS + "tool-test.json"]
    require(mode == protected, "SSHSIG receipt protection mismatch")
    installed, smoke = json.loads(installed_raw), json.loads(smoke_raw)
    new_base = json.loads(files[PREFIX + "baseline.json"][0])
    new_smoke = json.loads(files[PREFIX + "smoke.json"][0])
    require(
        new_base["schema"] == "hepta.rbe-new-baseline.inventory.v1"
        and new_base["status"] == "new-baseline-inventory-not-original-tests-qualified"
        and new_base["original_baseline_equivalence"] is False
        and new_base["architecture"] == arch
        and new_base["uid"] == new_base["gid"] == 1000
        and new_base["inputs_sha256"] == sha(lock_raw)
        and new_base["ubuntu_manifest"]
        == lock["architectures"][arch]["ubuntu_manifest"],
        "new baseline identity mismatch",
    )
    require(
        installed["schema"] == "hepta.rbe-openssh-image.install.v2"
        and installed["status"] == "tool-only-not-original-tests-qualified"
        and installed["deployment_mode"] == "single-distribution-tool"
        and installed["dpkg_install_executed"] is False
        and installed["architecture"] == arch
        and installed["uid"] == installed["gid"] == 1000,
        "tool-only installer identity mismatch",
    )
    require(
        installed["before_packages"]
        == installed["after_packages"]
        == new_base["installed_packages"]
        and installed["added_packages"] == {},
        "new baseline installed package inventory changed",
    )
    require(
        installed["before_critical_files"] == installed["after_critical_files"],
        "new baseline critical files changed",
    )
    require(
        installed["before_tool_dependencies"] == installed["after_tool_dependencies"]
        and installed["before_tool_dependencies"],
        "tool dependency closure changed",
    )
    require(
        installed["before_directories"] == installed["after_directories"],
        "new baseline directory identities changed",
    )
    require(
        new_base["apt_release_sha256"]
        == {k: v["sha256"] for k, v in lock["apt_snapshot"]["releases"].items()},
        "APT snapshot identity changed",
    )
    require(
        {x["sha256"] for x in installed["apt_signed_release_metadata"]}
        == set(new_base["apt_release_sha256"].values()),
        "tool supply used a different APT snapshot",
    )
    tool, tool_mode = files["usr/bin/ssh-keygen"]
    executable = installed["openssh_executable"]
    require(
        tool_mode == {"uid": 0, "gid": 0, "mode": 0o755}
        and executable["uid"] == executable["gid"] == 0
        and executable["mode"] == 0o755
        and executable["logical"] == executable["resolved"] == "/usr/bin/ssh-keygen"
        and executable["sha256"] == sha(tool)
        and executable["bytes"] == len(tool)
        and installed["selected_member"] == "usr/bin/ssh-keygen"
        and installed["selected_package"] in installed["retained_debs"],
        "effective SSH tool mismatch",
    )
    require(
        smoke["schema"] == "hepta.rbe-openssh-image.tool-smoke.v1"
        and smoke["architecture"] == arch
        and smoke["uid"] == smoke["gid"] == 1000
        and smoke["executable"] == executable,
        "SSHSIG smoke identity mismatch",
    )
    expected_cases = [
        (algorithm, namespace, accepted)
        for algorithm in ("sha256", "sha512")
        for namespace, accepted in (
            ("hepta-rbe-tool-smoke", True),
            ("wrong-namespace", False),
            ("hepta-rbe-tool-smoke", False),
        )
    ]
    require(
        [(x["hash_algorithm"], x["namespace"], x["accepted"]) for x in smoke["cases"]]
        == expected_cases
        and all((x["actual_exit_code"] == 0) == x["accepted"] for x in smoke["cases"]),
        "real SSHSIG cases differ",
    )
    expected_dotslash = lock["architectures"][arch]["dotslash"]
    binary, mode = files["usr/local/bin/dotslash"]
    require(
        mode == {"uid": 0, "gid": 0, "mode": 0o755}
        and sha(binary) == expected_dotslash["executable_sha256"]
        and len(binary) == expected_dotslash["executable_bytes"]
        and new_base["dotslash"] == expected_dotslash,
        "effective dotslash mismatch",
    )
    require(
        new_smoke["schema"] == "hepta.rbe-new-baseline.smoke.v1"
        and new_smoke["architecture"] == arch
        and new_smoke["uid"] == new_smoke["gid"] == 1000
        and new_smoke["git_roundtrip_passed"] is True
        and new_smoke["curl_https_snapshot_passed"] is True
        and new_smoke["original_tests_qualified"] is False,
        "new baseline tool smoke mismatch",
    )
    compiler = check_c_toolchain_smoke(
        new_smoke["c11_toolchain"], arch, new_base["installed_packages"]
    )
    critical = {
        x["resolved"]: x
        for x in installed["before_critical_files"]
        + installed["before_tool_dependencies"]
    }
    critical[compiler["resolved"]] = compiler
    final_files = retained_files(
        root / "oci", manifest, {p.removeprefix("/") for p in critical}
    )
    for path, expected in critical.items():
        raw, mode = final_files[path.removeprefix("/")]
        require(
            sha(raw) == expected["sha256"]
            and len(raw) == expected["bytes"]
            and mode == {key: expected[key] for key in ("uid", "gid", "mode")},
            "final critical file differs: " + path,
        )
    for name, raw in (
        ("install.json", installed_raw),
        ("tool-test.json", smoke_raw),
        ("new-baseline.json", files[PREFIX + "baseline.json"][0]),
        ("new-baseline-smoke.json", files[PREFIX + "smoke.json"][0]),
        ("platform-manifest.json", manifest_raw),
    ):
        (root / name).write_bytes(raw)
    (root / "image-config.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n"
    )
    return {
        "schema": "hepta.rbe-new-baseline.build.v1",
        "status": "new-baseline-image-only-qualified",
        "identity": identity,
        "architecture": arch,
        "ubuntu_manifest": lock["architectures"][arch]["ubuntu_manifest"],
        "platform_manifest": descriptor,
        "image_config_digest": manifest["config"]["digest"],
        "original_baseline_equivalence": False,
        "original_operator_tests_run": False,
        "registry_write_attempted": False,
        "consumer_digest_changed": False,
        "installed_packages": new_base["installed_packages"],
        "final_critical_files_verified": len(critical),
        "sshsig_smoke_cases": len(smoke["cases"]),
        "native_c11_executable_and_shared_library_verified": True,
        "inputs_sha256": sha(lock_raw),
    }
