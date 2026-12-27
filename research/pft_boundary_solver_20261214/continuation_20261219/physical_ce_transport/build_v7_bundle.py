"""Build and read back deterministic source-only deployment. No execution."""

import ast
import hashlib
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
SCIENCE = HERE.parent / "physical_ce_owners"
OUT = Path("/tmp/pft_53fa14228509_physical_v7_deployment_v1")
SCIENCE_SHA = "9461236022f28011553490237d133b4f1e342e062c7bc1176f2687f175e95a63"
STATIC_NAMES = (
    "CHAIN_PROTOCOL.json", "PROTOCOL.template.json", "continuous_chain.py",
    "finalize_registration.py", "supervise.py", "verified_entry.py", "v7_history.py",
    "history_v6/PROTOCOL.json", "history_v6/SCIENCE_PROTOCOL.json",
    "history_v6/RETIREMENT_MANIFEST.json")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()


def create_or_check(path, raw):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("existing_artifact_changed: " + str(path))
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def main():
    science_raw = (SCIENCE / "SOURCE_FREEZE.json").read_bytes()
    if sha(science_raw) != SCIENCE_SHA:
        raise ValueError("unregistered_science")
    sm, old = json.loads(science_raw), json.loads((SCIENCE / "version_history/v3/SOURCE_FREEZE.json").read_bytes())
    members = {}
    for name, digest in sm["files"].items():
        raw = (SCIENCE / name).read_bytes()
        if sha(raw) != digest or (name.endswith(".py") and digest != old["files"][name]):
            raise ValueError("science_changed")
        members["physical_owner_bundle_v4/" + name] = raw
    members["physical_owner_bundle_v4/SOURCE_FREEZE.json"] = science_raw
    static = {"schema": "pft.physical-ce.continuous-static-freeze.v1", "files": {}}
    for name in STATIC_NAMES:
        raw = (HERE / name).read_bytes()
        if len(raw) > 262144:
            raise ValueError("static_source_extent")
        if name.endswith(".py"):
            ast.parse(raw)
        static["files"][name] = sha(raw)
        members["physical_transport_bundle_v7/" + name] = raw
    static_raw = canonical(static)
    create_or_check(HERE / "TRANSPORT_STATIC_FREEZE.json", static_raw)
    members["physical_transport_bundle_v7/TRANSPORT_STATIC_FREEZE.json"] = static_raw
    cfg, protocol = (json.loads((HERE / n).read_bytes()) for n in ("CHAIN_PROTOCOL.json", "PROTOCOL.template.json"))
    if len((HERE / "PROTOCOL.template.json").read_bytes()) + 4096 > 32768:
        raise ValueError("final_protocol_headroom")
    tree = ast.parse((HERE / "supervise.py").read_bytes())
    bootstrap = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "BOOTSTRAP" for t in n.targets))
    launch = {"schema": "pft.physical-ce.continuous-launch-template.v1", "provider_execution_performed": False,
        "shell": False, "argv": [protocol["local_python"], "-I", "-B", "-X", "pycache_prefix=/dev/null",
            "-c", bootstrap, cfg["source_root"] + "/continuous_chain.py", static["files"]["continuous_chain.py"],
            "--static-freeze-sha256", sha(static_raw), "--execute-registered-chain"],
        "optional_deployment_pair": ["--initial-deployment-receipt", "__ROOT_ACTUAL_DEPLOYMENT_RECEIPT__",
                                     "--initial-deployment-sha256", "__ROOT_ACTUAL_DEPLOYMENT_SHA256__"],
        "no_existing_output_or_provision_key_may_be_reused": True}
    create_or_check(HERE / "LAUNCH_ARGV_TEMPLATE.json", canonical(launch))
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "physical_continuous_v7_sources.zip"
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(members.items()):
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.create_system, item.external_attr, item.compress_type = 3, 0o100600 << 16, zipfile.ZIP_DEFLATED
            archive.writestr(item, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as archive:
        if archive.namelist() != sorted(members) or any(archive.read(n) != b for n, b in members.items()):
            raise ValueError("zip_readback_mismatch")
    raw = target.read_bytes()
    result = {"schema": "pft.physical-ce.continuous-source-deployment.v1", "provider_execution_performed": False,
        "zip_path": str(target), "zip_bytes": len(raw), "zip_sha256": sha(raw),
        "science_freeze_sha256": SCIENCE_SHA, "static_freeze_sha256": sha(static_raw),
        "members": {n: {"bytes": len(v), "sha256": sha(v)} for n, v in sorted(members.items())},
        "members_read_back_exact": True, "source_bytes": sum(map(len, members.values())),
        "launch_template_sha256": sha(canonical(launch)), "python": sys.version,
        "dynamic_files_not_in_zip": ["physical_transport_bundle_v7/PROTOCOL.json",
                                     "physical_transport_bundle_v7/TRANSPORT_SOURCE_FREEZE.json"]}
    create_or_check(HERE / "DEPLOYMENT_PLAN.json", canonical(result))
    create_or_check(OUT / "DEPLOYMENT_PLAN.json", canonical(result))
    print(json.dumps({k: result[k] for k in ("zip_path", "zip_bytes", "zip_sha256", "static_freeze_sha256")}, sort_keys=True))


if __name__ == "__main__":
    main()
