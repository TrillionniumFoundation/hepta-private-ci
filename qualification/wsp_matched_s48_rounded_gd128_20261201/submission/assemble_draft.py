"""Create-only byte assembly of a NONEXECUTABLE private matched-GD DRAFT.

No scientific module is imported. The private objects are treated as opaque
byte strings, including their JSON members. Never publish payload.py or either
private input archive. Public metadata contains only identities and source.
"""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import time
import zipfile

WORK = Path("/tmp/hepta_matched_s48_gd128_4cbd_v1")
REQUEST_ID = "wsp-matched-s48-gd128-4cbd-kaggle-v1"
STATUS = "DRAFT_NOT_AUTHORIZED"
OWNER_PIN = {"bytes": 11037, "sha256": "9bc0f7b69d57c948f9a05f4b87b1303016ec5897c9cfee61a377b69b664ba214"}
ACCOUNT_SOURCE_SHA = "0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70"
ADAPTERS = {
    "kaggle_jobs.py": {"bytes": 66760, "sha256": "5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef"},
    "kaggle_transport.py": {"bytes": 23691, "sha256": "99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c"},
    "kaggle_create_only.py": {"bytes": 20433, "sha256": "f13ec37599606245c8563b1e538f4575ea6299e1d5e081fd7092d59d339434e0"},
}
INPUT_NAMES = {"matrix": "matrix.npz", "vectors": "vectors.npz", "rhs": "rhs.npz",
               "system": "system.json", "original_result": "original_result.json"}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def enc(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read(path, limit, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_size > limit:
            raise ValueError("bounded assembly source/input")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        b = os.fstat(fd)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > limit or any(getattr(a, k) != getattr(b, k) for k in keys):
            raise ValueError("source/input changed during assembly")
        if expected is not None and pin(raw) != expected:
            raise ValueError("complete source/input pin")
        return raw
    finally:
        os.close(fd)


def create(path, raw):
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short assembly write")
        stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if read(path, len(raw)) != raw:
        raise ValueError("assembled bytes readback")
    return pin(raw)


def zip_bytes(files, compression):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=compression, compresslevel=9) as archive:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 1, 0, 0, 0))
            info.compress_type = compression
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, raw)
    data = stream.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if len(archive.infolist()) != len(files) or set(archive.namelist()) != set(files):
            raise ValueError("complete archive inventory")
        for name, raw in files.items():
            if archive.read(name) != raw:
                raise ValueError("complete archive CRC/byte readback")
    return data


def main():
    wall0, cpu0 = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-input-directory", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--configured-account", required=True,
                        help="Existing configured account alias, retained only in private entry metadata")
    a = parser.parse_args()
    if (not a.configured_account or len(a.configured_account) > 64
            or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in a.configured_account)):
        raise ValueError("explicit private account alias")
    source = Path(__file__).resolve().parent
    out = Path(a.output)
    original = Path(a.original_input_directory)
    p = json.loads(read(source / "ACTUAL_PROTOCOL.template.json", 65536))
    if p["status"] != "DRAFT_NOT_AUTHORIZED" or len(p["source_files"]) != 9:
        raise ValueError("reviewed original DRAFT template")
    science = {name: read(source / "science" / name, 65536, expected)
               for name, expected in p["source_files"].items()}
    checker = json.loads(science["ORIGINAL_CHECKER_PROTOCOL.json"])
    if set(checker["input_files"]) != set(INPUT_NAMES):
        raise ValueError("exact five old inputs")
    private = {INPUT_NAMES[n]: read(original / INPUT_NAMES[n], 2097152, expected)
               for n, expected in checker["input_files"].items()}
    if sum(map(len, private.values())) != 205880:
        raise ValueError("unchanged original byte extent")
    owned = read(source / "original_owned_process.py", 65536, OWNER_PIN)
    bridge = read(source / "science_bridge.py", 65536)
    external = read(source / "external_wait.py", 65536)
    loader = read(source / "notebook_loader.py", 65536)
    account = read(source / "account" / "account_run.py", 65536)
    adapters = {n: read(source / "account" / n, 131072, expected) for n, expected in ADAPTERS.items()}
    parsed_count = 0
    for name, raw in list(science.items()) + [("owned_process.py", owned),
            ("science_bridge.py", bridge), ("external_wait.py", external),
            ("notebook_loader.py", loader), ("account_run.py", account)] + list(adapters.items()):
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
            parsed_count += 1
    # No imported function from any of the parsed sources is called.
    private_zip = zip_bytes(private, zipfile.ZIP_STORED)
    if len(private_zip) > 524288:
        raise ValueError("bounded opaque private ZIP")
    inputs = enc({n: str(WORK / "inputs" / name) for n, name in INPUT_NAMES.items()})
    p.update(input_manifest=pin(inputs),
        execution_profile={"schema": "hepta-matched-gd128-kaggle-python-profile-v1",
            "implementation": "cpython", "version_major_minor": [3, 13],
            "platform": "linux", "machine": "x86_64", "byteorder": "little",
            "patch_version_and_elf": "observed and retained before any private array decode",
            "numeric_dependency": "standard-library Fraction and integer IEEE-RNE construction",
            "numpy_or_model_library": False, "original_numpy_profile_claimed": False,
            "one_cpu": "minimum inherited affinity chosen by original9bc owner",
            "body_limits_unchanged": True, "whole_envelope_includes_bootstrap_and_export": True},
        external_owner_request={"binding": "independent source bundle OWNER_REQUEST.json",
            "avoids_circular_hash": True, "scientific_identity": p["scientific_identity"]},
        controls_status="TWO_PUBLIC_CONTROLS_PASS_AT_625748f",
        whole_owner_limits={"cpu_seconds": 120, "wall_seconds": 150},
        input_recovery={"safe_commit": "de611b6bc263bb5ca3e43b29f20679d644e8ec6f",
            "original_package_bytes": 2937329,
            "original_package_sha256": "915cf74dd9a5cad7a1c05af29b7f2e362e2c39a107f6e46aa6ddab0a0b87ffbb",
            "whole_original_bytes_checked": True, "no_new_array_decode": True},
        full_parent_gzip={"bytes": 172562,
            "sha256": "b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24",
            "read_or_reconstructed_by_this_study": False, "role": "old provenance identity only"})
    science_protocol = enc(p)
    op = {"schema": "hepta-matched-gd128-original9bc-owner-protocol-v1", "status": STATUS,
          "scientific_identity": p["scientific_identity"],
          "limits": {"child_wall_seconds": 140, "cleanup_wall_seconds": 3,
                     "whole_cpu_seconds": 120, "whole_wall_seconds": 150},
          "source_files": {"owned_process.py": OWNER_PIN, "run.py": pin(bridge)},
          "scientific_protocol": pin(science_protocol),
          "frozen_owner_status_expected": "FROZEN_FOR_ONE_LOCAL_STUDY",
          "scope": "same reviewed cooperative no-spawn scientific code; no general sandbox"}
    owner_protocol = enc(op)
    request = enc({"schema": "hepta-single-python-owned-request-v1",
        "source_root": str(WORK / "owner_source"), "protocol_sha256": pin(owner_protocol)["sha256"],
        "inputs": str(WORK / "INPUTS.json"), "output": str(WORK / "owner")})
    members = {"science_source/" + n: raw for n, raw in science.items()}
    members.update({"science_source/PROTOCOL.json": science_protocol,
        "owner_source/owned_process.py": owned, "owner_source/run.py": bridge,
        "owner_source/PROTOCOL.json": owner_protocol, "external_wait.py": external,
        "notebook_loader.py": loader, "INPUTS.json": inputs, "OWNER_REQUEST.json": request})
    bundle = {"schema": "hepta-matched-gd128-private-inline-source-v1", "status": STATUS,
        "request_id": REQUEST_ID, "scientific_identity": p["scientific_identity"],
        "files": {n: pin(b) for n, b in sorted(members.items())},
        "whole_inputs": checker["input_files"], "private_input_archive": pin(private_zip),
        "owner_request": pin(request),
        "resources": {"whole_cpu_seconds": 120, "whole_wall_seconds": 150,
            "inherited_cpu_soft_hard": [480, 485], "inherited_as_bytes": 2147483648,
            "inherited_fsize_bytes": 67108864, "export_bytes_max": 41943040,
            "minimum_disk_bytes": 67108864}}
    members["BUNDLE.json"] = enc(bundle)
    if len(members) != 18:
        raise ValueError("source/config closure18")
    source_zip = zip_bytes(members, zipfile.ZIP_DEFLATED)
    if len(source_zip) > 1048576:
        raise ValueError("source ZIP limit")
    payload = (
        "# Private source and original-byte input; never publish this file.\n"
        "import time\n_started = (time.monotonic(), time.process_time())\n"
        "import base64, hashlib, io, zipfile\n"
        "_source_b64 = " + repr(base64.b64encode(source_zip).decode()) + "\n"
        "_input_b64 = " + repr(base64.b64encode(private_zip).decode()) + "\n"
        "_source_pin = " + repr(pin(source_zip)) + "\n"
        "_input_pin = " + repr(pin(private_zip)) + "\n"
        "_loader_pin = " + repr(pin(loader)) + "\n"
        "_raw = base64.b64decode(_source_b64, validate=True)\n"
        "if len(_raw) != _source_pin['bytes'] or hashlib.sha256(_raw).hexdigest() != _source_pin['sha256']:\n"
        "    raise ValueError('BOOTSTRAP_SOURCE_WHOLE_PIN')\n"
        "with zipfile.ZipFile(io.BytesIO(_raw)) as _z:\n"
        "    _info = _z.getinfo('notebook_loader.py')\n"
        "    if _info.file_size != _loader_pin['bytes'] or _info.file_size > 65536:\n"
        "        raise ValueError('BOOTSTRAP_LOADER_LENGTH')\n"
        "    _loader = _z.read(_info)\n"
        "if len(_loader) != _loader_pin['bytes'] or hashlib.sha256(_loader).hexdigest() != _loader_pin['sha256']:\n"
        "    raise ValueError('BOOTSTRAP_LOADER_WHOLE_PIN')\n"
        "_scope = {'__name__':'hepta_matched_gd_inline', '__file__':'<pinned-notebook-loader>'}\n"
        "exec(compile(_loader, '<pinned-notebook-loader>', 'exec'), _scope)\n"
        "raise SystemExit(_scope['main'](_source_b64, _source_pin, _input_b64, _input_pin, _started))\n"
    ).encode()
    if len(payload) > 2097152:
        raise ValueError("formal whole-code2MiB cap")
    ast.parse(payload, filename="payload.py")
    entry = {"schema": "hepta-matched-gd128-kaggle-entry-v1", "status": STATUS,
        "request_id": REQUEST_ID, "configured_account": a.configured_account,
        "original_account_sha256": ACCOUNT_SOURCE_SHA,
        "source_files": {"account_run.py": pin(account), **ADAPTERS}, "payload": pin(payload),
        "remote": {"accelerator": "cpu", "internet": False, "kernel_type": "script",
            "timeout_seconds": 300, "dataset_sources": [], "kernel_sources": [],
            "model_sources": [], "competition_sources": [], "is_private": True},
        "http_timeout_seconds": 45, "artifact_byte_limit": 41943040,
        "artifact_manifest": "matched_s48_gd128_v1/EXECUTION_MANIFEST.json",
        "provider_timeout_hard_limit_observed": False,
        "old_unknown_identities_untouched": True}
    out.mkdir(mode=0o700, exist_ok=False)
    for sub in ("private", "safe", "account"):
        (out / sub).mkdir(mode=0o700)
    create(out / "private" / "SOURCE_BUNDLE.zip", source_zip)
    create(out / "private" / "ORIGINAL_INPUTS.zip", private_zip)
    create(out / "account" / "payload.py", payload)
    create(out / "account" / "PROTOCOL.json", enc(entry))
    for name, raw in {"account_run.py": account, **adapters}.items():
        create(out / "account" / name, raw)
    safe = {"schema": "hepta-matched-gd128-draft-assembly-v1", "status": STATUS,
        "scientific_execution": "NOT_RUN", "private_array_decode": False,
        "provider_calls": 0, "source_only_ast_parse_files": parsed_count + 1,
        "input_file_bytes": 205880, "original_input_archive": pin(private_zip),
        "source_bundle": pin(source_zip), "private_whole_payload": pin(payload),
        "payload_below_2MiB": len(payload) <= 2097152,
        "source_members": {n: pin(b) for n, b in sorted(members.items())},
        "private_input_members": {n: pin(b) for n, b in sorted(private.items())},
        "public_controls_commit": "625748f318c674272e5667c906815bbc55da121e",
        "input_recovery_safe_commit": "de611b6bc263bb5ca3e43b29f20679d644e8ec6f",
        "unchanged_science_sources": p["source_files"], "original_owner": OWNER_PIN,
        "preparation_cpu_seconds_before_final": time.process_time() - cpu0,
        "preparation_wall_seconds_before_final": time.monotonic() - wall0,
        "final_metadata_write_and_exit_not_in_above_cost": True}
    entry_projection = dict(entry, configured_account="existing configured account selected privately",
                            projection_only=True, private_protocol=pin(enc(entry)),
                            projection_is_not_private_protocol_bytes=True)
    for name, value in {"ASSEMBLY.safe.json": safe, "SOURCE_BUNDLE_MANIFEST.safe.json": bundle,
            "SCIENTIFIC_PROTOCOL.DRAFT.json": p, "OWNER_PROTOCOL.DRAFT.json": op,
            "ENTRY_PROTOCOL.DRAFT.json": entry_projection}.items():
        create(out / "safe" / name, enc(value))
    create(out / "safe" / "OWNER_REQUEST.DRAFT.json", request)
    create(out / "safe" / "INPUTS.DRAFT.json", inputs)
    print(json.dumps({"status": STATUS, "source_bundle": pin(source_zip),
        "private_input_archive": pin(private_zip), "payload": pin(payload),
        "scientific_protocol": pin(science_protocol), "owner_request": pin(request),
        "provider_calls": 0, "private_arithmetic_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
