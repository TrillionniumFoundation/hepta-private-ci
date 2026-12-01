"""Freeze only admission metadata of the reviewed matched-GD DRAFT byte package.

No provider, scientific import, NPY semantic decode or numerical execution.
The output is a prepared once-only request, still awaiting dispatch authority.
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

DRAFT_PAYLOAD = {"bytes": 345122, "sha256": "c997804aa5b3ffad1f40ce0b4dcbf59fc465efd2e4621ef4407d72f52edb8273"}
DRAFT_SOURCE = {"bytes": 51408, "sha256": "37691b5b00f1ac36a17abe9822ed6f1cf8f8d22dd23845cdec2edcc49fb33386"}
PRIVATE_INPUT = {"bytes": 206400, "sha256": "17ac2266ebc070686498759de1cfa99d716c458be3b0040617bae06fd4232860"}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def enc(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read(path, limit, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_size > limit:
            raise ValueError("bounded original draft file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        b = os.fstat(fd)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > limit or any(getattr(a, k) != getattr(b, k) for k in keys):
            raise ValueError("draft changed")
        if expected is not None and pin(raw) != expected:
            raise ValueError("draft full identity")
        return raw
    finally:
        os.close(fd)


def create(path, raw):
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short metadata preparation write")
        stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if read(path, len(raw)) != raw:
        raise ValueError("metadata preparation whole readback")


def unpack(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if len(archive.infolist()) != 18 or len(set(archive.namelist())) != 18:
            raise ValueError("18 original source/config members")
        return {n: archive.read(n) for n in archive.namelist()}


def main():
    wall0, cpu0 = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft-directory", required=True)
    parser.add_argument("--output", required=True)
    a = parser.parse_args()
    draft, out = Path(a.draft_directory), Path(a.output)
    source_raw = read(draft / "private/SOURCE_BUNDLE.zip", 1048576, DRAFT_SOURCE)
    input_raw = read(draft / "private/ORIGINAL_INPUTS.zip", 524288, PRIVATE_INPUT)
    payload_raw = read(draft / "account/payload.py", 2097152, DRAFT_PAYLOAD)
    entry_raw = read(draft / "account/PROTOCOL.json", 65536)
    before = unpack(source_raw)
    files = dict(before)
    bundle = json.loads(before["BUNDLE.json"])
    if bundle["files"] != {n: pin(b) for n, b in before.items() if n != "BUNDLE.json"}:
        raise ValueError("complete draft source index")
    science = json.loads(before["science_source/PROTOCOL.json"])
    owner = json.loads(before["owner_source/PROTOCOL.json"])
    request = json.loads(before["OWNER_REQUEST.json"])
    entry = json.loads(entry_raw)
    for obj in (bundle, science, owner, entry):
        if obj["status"] != "DRAFT_NOT_AUTHORIZED":
            raise ValueError("only the reviewed original DRAFT may be frozen")
    science["status"] = "FROZEN_FOR_ONE_ORIGINAL_ROUNDED_EXACT_GRADIENT_GD128"
    files["science_source/PROTOCOL.json"] = enc(science)
    owner["status"] = "FROZEN_FOR_ONE_LOCAL_STUDY"
    owner["scientific_protocol"] = pin(files["science_source/PROTOCOL.json"])
    files["owner_source/PROTOCOL.json"] = enc(owner)
    request["protocol_sha256"] = pin(files["owner_source/PROTOCOL.json"])["sha256"]
    files["OWNER_REQUEST.json"] = enc(request)
    bundle["status"] = "FROZEN_FOR_ONE_PRIVATE_GD128_REQUEST"
    bundle["owner_request"] = pin(files["OWNER_REQUEST.json"])
    bundle["files"] = {n: pin(b) for n, b in files.items() if n != "BUNDLE.json"}
    files["BUNDLE.json"] = enc(bundle)
    changed = {n for n in files if files[n] != before[n]}
    if changed != {"science_source/PROTOCOL.json", "owner_source/PROTOCOL.json",
                   "OWNER_REQUEST.json", "BUNDLE.json"}:
        raise ValueError("only four source/config metadata objects may change")
    immutable = {n: pin(b) for n, b in files.items() if n not in changed}
    if (len(science["source_files"]) != 9
            or any(pin(files["science_source/" + n]) != p for n, p in science["source_files"].items())
            or pin(files["owner_source/owned_process.py"])["sha256"] != "9bc0f7b69d57c948f9a05f4b87b1303016ec5897c9cfee61a377b69b664ba214"):
        raise ValueError("nine science and original9bc bytes unchanged")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 12, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, raw)
    frozen_zip = stream.getvalue()
    if unpack(frozen_zip) != files:
        raise ValueError("whole frozen18 source CRC/byte readback")
    # Replace only two previously parsed constant assignment lines. The loader,
    # bootstrap code, private b64 bytes and every other source line stay equal.
    text = payload_raw.decode()
    tree = ast.parse(text, filename="original_private_payload.py")
    assignments = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ("_source_b64", "_source_pin", "_input_b64", "_input_pin"):
                if name in assignments or node.lineno != node.end_lineno:
                    raise ValueError("unique one-line payload constants")
                assignments[name] = (node.lineno, ast.literal_eval(node.value))
    if (set(assignments) != {"_source_b64", "_source_pin", "_input_b64", "_input_pin"}
            or assignments["_source_pin"][1] != DRAFT_SOURCE
            or assignments["_input_pin"][1] != PRIVATE_INPUT
            or base64.b64decode(assignments["_source_b64"][1], validate=True) != source_raw
            or base64.b64decode(assignments["_input_b64"][1], validate=True) != input_raw):
        raise ValueError("whole old payload archive constants")
    lines = text.splitlines(keepends=True)
    for name, value in (("_source_b64", base64.b64encode(frozen_zip).decode()),
                        ("_source_pin", pin(frozen_zip))):
        lines[assignments[name][0] - 1] = name + " = " + repr(value) + "\n"
    frozen_payload = "".join(lines).encode()
    ast.parse(frozen_payload, filename="frozen_private_payload.py")
    if len(frozen_payload) > 2097152:
        raise ValueError("whole payload2MiB")
    entry["status"] = "FROZEN_FOR_ONE_PRIVATE_MATCHED_GD128_KAGGLE_REQUEST"
    entry["payload"] = pin(frozen_payload)
    source_account = {n: read(draft / "account" / n, 131072, p) for n, p in entry["source_files"].items()}
    out.mkdir(mode=0o700, exist_ok=False)
    for sub in ("private", "account", "safe"):
        (out / sub).mkdir(mode=0o700)
    create(out / "private/SOURCE_BUNDLE.zip", frozen_zip)
    create(out / "private/ORIGINAL_INPUTS.zip", input_raw)
    create(out / "account/payload.py", frozen_payload)
    create(out / "account/PROTOCOL.json", enc(entry))
    for n, raw in source_account.items():
        create(out / "account" / n, raw)
    evidence = {"schema": "hepta-matched-gd128-metadata-freeze-readback-v1",
        "status": "FROZEN_SOURCE_PREPARED_NOT_DISPATCHED", "scientific_calls": 0, "provider_calls": 0,
        "draft_safe_commit": "47d4f7871773d5798c8ef8febeb05e8001490a6e",
        "old_payload": DRAFT_PAYLOAD, "new_payload": pin(frozen_payload),
        "old_source_bundle": DRAFT_SOURCE, "new_source_bundle": pin(frozen_zip),
        "unchanged_private_input_archive": PRIVATE_INPUT,
        "changed_source_metadata_members": sorted(changed), "unchanged_members": immutable,
        "all18members_full_crc_and_bytes": True, "all9science_and_original9bc_identical": True,
        "only2bootstrap_constant_lines_replaced": True, "payload_AST_only": True,
        "scientific_protocol": pin(files["science_source/PROTOCOL.json"]),
        "owner_protocol": pin(files["owner_source/PROTOCOL.json"]),
        "owner_request": pin(files["OWNER_REQUEST.json"]), "account_protocol": pin(enc(entry)),
        "original5objects_not_semantically_decoded": True,
        "preparation_cpu_before_final": time.process_time() - cpu0,
        "preparation_wall_before_final": time.monotonic() - wall0,
        "final_metadata_writes_and_exit_not_measured_above": True,
        "separate_final_dispatch_GO_required": True}
    entry_projection = dict(entry, configured_account="existing configured account selected privately",
                            projection_only=True, private_protocol=pin(enc(entry)),
                            projection_is_not_private_protocol_bytes=True)
    for name, raw in {"SCIENTIFIC_PROTOCOL.json": files["science_source/PROTOCOL.json"],
            "OWNER_PROTOCOL.json": files["owner_source/PROTOCOL.json"],
            "OWNER_REQUEST.json": files["OWNER_REQUEST.json"],
            "INPUTS.json": files["INPUTS.json"], "BUNDLE.safe.json": files["BUNDLE.json"],
            "ENTRY_PROTOCOL.safe.json": enc(entry_projection), "FREEZE_READBACK.safe.json": enc(evidence)}.items():
        create(out / "safe" / name, raw)
    print(json.dumps({"status": evidence["status"], "payload": pin(frozen_payload),
        "source_bundle": pin(frozen_zip), "owner_request": evidence["owner_request"],
        "science_protocol": evidence["scientific_protocol"], "account_protocol": evidence["account_protocol"],
        "scientific_calls": 0, "provider_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
