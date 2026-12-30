"""Export four pinned ACT base tensors and two child factors, without ML imports."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tarfile
import time
import types
import zipfile


def frozen_sources(args):
    raw = args.protocol.read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != args.protocol_sha256:
        raise ValueError("PROTOCOL_SHA_OR_SIZE")
    protocol = json.loads(raw)
    root = Path(__file__).resolve().parent
    checked = {}
    for name, expected in protocol["sources"].items():
        source = (root/name).read_bytes()
        if len(source) > 65536 or hashlib.sha256(source).hexdigest() != expected:
            raise ValueError("FROZEN_SOURCE_SHA_OR_SIZE")
        checked[name] = source
    helper = types.ModuleType("act_box_common")
    exec(compile(checked["act_box_common.py"], str(root/"act_box_common.py"), "exec"), helper.__dict__)
    return protocol, helper


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol, c = frozen_sources(args)
    os.umask(0o077)
    args.output.mkdir(mode=0o700, exist_ok=False)
    started = time.monotonic()
    result = {"schema": "hepta.act-price-box.export.v1", "protocol_sha256": args.protocol_sha256,
              "model_forwards": 0, "training_steps": 0, "model_downloads": 0,
              "original_files_modified": False, "sources": protocol["sources"]}
    try:
        c.isolated_process()
        c.need(list(c.sys.version_info[:3]) == protocol["runtime"]["python_version"], "PYTHON_VERSION_PIN")
        pins = protocol["pins"]
        payload = c.read_bound(args.payload, pins["private_forward_payload"], 1048576)
        selected = {}
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
            members = archive.getmembers()
            c.need(len(members) == 152 and len({x.name for x in members}) == 152,
                   "ORIGINAL_PAYLOAD_MEMBERS")
            for name, digest in protocol["payload_members"].items():
                entry = archive.getmember(name)
                c.need(entry.isfile() and entry.size <= 131072, "ORIGINAL_PAYLOAD_MEMBER_SIZE")
                raw = archive.extractfile(entry).read()
                c.need(c.sha(raw) == digest, "ORIGINAL_PAYLOAD_MEMBER_SHA")
                selected[name] = raw
        job = c.parsed(selected["binding/ORIGINAL_JOB.json"])
        profile = job["profile"]
        c.need(profile["per_layer_relative_limit"] == 0.005
               and profile["global_relative_limit"] == 0.0025, "ORIGINAL_BUDGET_PROFILE")
        c.need(profile["action_targets"]["act_head.2"] == {"rows": [0, 1], "cols": list(range(64)), "rank": 1},
               "ORIGINAL_ACT_SUPPORT")
        for key in ("learn/laya_cell/model.py", "learn/laya_cell/resident_model.py"):
            c.need(job["runtime_sha256"][key] == c.sha(selected["runtime/"+key]), "ORIGINAL_JOB_SOURCE_PIN")
        tensors = {}
        source_blobs = {target: selected[name] for target, name in protocol["packet_sources"].items()}
        for role in ("parent", "child"):
            adapter = selected["adapters/"+role+".safetensors"]
            stream = io.BytesIO(adapter)
            table, start, _ = c.tensor_table(stream, len(adapter))
            c.need(set(table) == set(protocol["adapter_keys"][role]), "EXACT_ADAPTER_INVENTORY")
            if role == "child":
                for name, spec in protocol["child_tensors"].items():
                    c.need(table[name]["dtype"] == spec["dtype"] and table[name]["shape"] == spec["shape"],
                           "CHILD_ACT_SHAPE_DTYPE")
                    tensors[name] = c.tensor_bytes(stream, start, table[name])
        c.need(not args.base.is_symlink(), "BASE_SYMLINK")
        with args.base.open("rb") as stream:
            before = os.fstat(stream.fileno())
            c.need(stat.S_ISREG(before.st_mode) and before.st_size == protocol["base_bytes"], "BASE_SIZE_TYPE")
            table, start, header = c.tensor_table(stream, before.st_size)
            c.need(c.sha(header) == pins["base_header"] and len(table) == 170, "BASE_HEADER_IDENTITY")
            c.need(c.file_sha(stream) == pins["base_model"], "ORIGINAL_BASE_FULL_SHA")
            for name, spec in protocol["base_tensors"].items():
                c.need(table[name] == spec, "PREDECLARED_BASE_ACT_SLICE")
                tensors[name] = c.tensor_bytes(stream, start, table[name])
            c.need(c.signature(before) == c.signature(os.fstat(stream.fileno())), "BASE_CHANGED_DURING_EXPORT")
        tensor_specs = {**protocol["base_tensors"], **protocol["child_tensors"]}
        files, records = dict(source_blobs), {}
        for name, raw in tensors.items():
            spec = tensor_specs[name]
            c.decode_exact(raw, spec["dtype"])
            member = "tensors/"+name+".bin"
            files[member] = raw
            records[name] = {"member": member, "dtype": spec["dtype"], "shape": spec["shape"],
                             "bytes": len(raw), "sha256": c.sha(raw)}
        c.need(sum(len(v) for v in tensors.values()) == 397068, "EXACT_EXPORTED_TENSOR_BYTES")
        manifest = {"schema": "hepta.act-price-box.private-packet.v1", "pins": pins,
                    "protocol_sha256": args.protocol_sha256, "tensors": records,
                    "files": {name: {"bytes": len(raw), "sha256": c.sha(raw)} for name, raw in files.items()},
                    "parent_ACT_adapter_absent": True, "child_ACT_scale": "exactly one; no extra scale",
                    "child_ACT_columns": [0, 64], "base_weight_conversion": "exact F16 to real/F32 values",
                    "budget_basis": "parent-effective ACT W2 Frobenius; real limit 1/200"}
        mraw = c.canonical(manifest)+b"\n"
        files["PRIVATE_MANIFEST.json"] = mraw
        target = args.output/"PRIVATE_ACT_BOX_PACKET.zip"
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_STORED) as archive:
            for name, raw in sorted(files.items()):
                entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100600 << 16
                archive.writestr(entry, raw)
        packet = target.read_bytes()
        c.need(len(packet) <= 1048576, "PACKET_TRANSFER_CAP")
        result.update(status="PASS_PRIVATE_ACT_EXPORT_ONLY", private_packet_bytes=len(packet),
                      private_packet_sha256=c.sha(packet), private_manifest_sha256=c.sha(mraw),
                      exported_tensor_bytes=397068, source_base_bytes_scanned_for_digest=before.st_size,
                      whole_base_copied=False, tensor_records=records, cgroup=c.resources(), python=c.sys.version)
    except Exception as exc:
        result.update(status="FAILED_EXPORT_RETAINED", error_type=type(exc).__name__, error=str(exc))
    result["wall_seconds"] = time.monotonic()-started
    c.write_json(args.output/"EXPORT.public.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0 if result["status"] == "PASS_PRIVATE_ACT_EXPORT_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
