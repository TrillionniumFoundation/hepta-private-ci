"""Verify complete qualification archives without importing model or Torch code."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
import zipfile

PINS = {
    "RAW_OUTPUT.tar.xz": "605f56e6dcc1869ebeb72e1ac6ba2e727d92b9e7e7cbd6c03f3e9a2d1c1ec82f",
    "READBACK_AUDIT.tar.xz": "0ea9cfd32cdbe1dc2ebe943ebcb0a7ce7f95508a80b5f80209d2a25ae3a44587",
    "FROZEN_SOURCE.tar.xz": "01890c568ed301ee97675f251b68843078a19d4a01dedb62acb7468617c39410",
    "ARCHIVE_MANIFEST.json": "d571dd7c6c53a58e4ec5ae5cd500079e5eb43104ba8c1090eaca56fe24c96357",
}
RESULT = "a01130867bbfb840eccdf3db3009aa629bf072731d3a43a539505ea7bfea182e"
ALL_FILES = "58cec022061e9c96ed1d47d70bac33eaf4654bce54d80de50a7543425038047f"
SOURCE = "ba7e59c25c30ade25bafd3131d1ab418474544b09467ab2d08c302a65d96107c"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def unpack(path):
    contents = {}
    with tarfile.open(path, "r:xz") as archive:
        for member in archive:
            name = PurePosixPath(member.name)
            require(member.isfile() and not name.is_absolute()
                    and ".." not in name.parts and member.name not in contents,
                    "Unsafe or repeated archive member")
            contents[member.name] = archive.extractfile(member).read()
    return contents

def verify(directory):
    for name, digest in PINS.items():
        require(sha((directory / name).read_bytes()) == digest, "Archive identity: " + name)
    manifest = json.loads((directory / "ARCHIVE_MANIFEST.json").read_bytes())
    data = {}
    verified = {}
    for category in ("raw", "audit"):
        record = manifest[category]
        members = unpack(directory / record["file"])
        observed = {name: {"bytes": len(value), "sha256": sha(value)}
                    for name, value in members.items()}
        require(observed == record["members"] and len(members) == record["member_count"],
                "Complete member inventory: " + category)
        verified[category] = {"members": len(members),
                              "bytes": sum(len(value) for value in members.values())}
        data[category] = members
    raw, audit = data["raw"], data["audit"]
    require(sha(raw["output/RESULTS.json"]) == RESULT
            and sha(raw["output/ALL_FILES.json"]) == ALL_FILES, "Original terminal evidence")
    inventory = json.loads(raw["output/ALL_FILES.json"])
    expected = {"output/" + name: row for name, row in inventory["files"].items()}
    observed = {name: {"bytes": len(value), "sha256": sha(value)}
                for name, value in raw.items()
                if name.startswith("output/") and name != "output/ALL_FILES.json"}
    require(observed == expected and len(observed) == 777, "All original scientific files")
    source = unpack(directory / "FROZEN_SOURCE.tar.xz")
    require(sha(source["SOURCE_MANIFEST.json"]) == SOURCE, "Frozen source manifest")
    source_manifest = json.loads(source["SOURCE_MANIFEST.json"])
    require({name: sha(value) for name, value in source.items() if name != "SOURCE_MANIFEST.json"}
            == source_manifest["files"] and len(source) == 43, "Complete frozen source closure")
    result = json.loads(raw["output/RESULTS.json"])
    require(result["status"] == "complete_actual_noncapital_eight_root_full_QQ_qualification",
            "Original qualification terminal status")
    for key in ("capital_updates", "primary_gate_inputs", "optimizer_updates", "new_autograd_calls"):
        require(result[key] == 0, "Forbidden scientific operation")
    require(result["alpha_reserved"] is False and result["candidate_accepted_or_deployed"] is False,
            "Qualification was promoted into acceptance")
    reader = json.loads(audit["INDEPENDENT_READBACK_V2.json"])
    storage = json.loads(audit["PT_STORAGE_AUDIT.json"])
    require(reader["passed"] is True and storage["passed_no_hidden_storage"] is True,
            "Independent retained-data checks")
    require(storage["original_all_files_sha256"] == ALL_FILES
            and not storage["expanded_or_offset_storage_details"], "Storage/result binding")
    require(reader["pt_numeric_packet_files_read_weights_only"] == 194, "Full safe-load coverage")
    tensor_count = storage_bytes = 0
    pt_paths = {"output/" + row["path"] for row in storage["files"]}
    require(pt_paths == {name for name in raw if name.endswith(".pt")}, "All original Torch packets")
    for packet in storage["files"]:
        name = "output/" + packet["path"]
        payload = raw[name]
        require(sha(payload) == packet["sha256"], "Packet/storage-audit binding")
        expected_storage = Counter()
        for tensor in packet["tensors"]:
            require(tensor["storage_nbytes"] == tensor["logical_nbytes"]
                    and tensor["storage_offset_elements"] == 0
                    and not tensor["private_reference_hash_roles"], "Undeclared tensor storage")
            expected_storage[(tensor["storage_nbytes"], tensor["storage_sha256"])] += 1
            tensor_count += 1
            storage_bytes += tensor["storage_nbytes"]
        # Verify the physical serialized storage bytes independently of Torch.
        actual_storage = Counter()
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            names = archive.namelist()
            require(len(names) == len(set(names)), "Repeated serialized Torch member")
            for item in archive.infolist():
                parts = item.filename.split("/")
                if len(parts) >= 2 and parts[-2] == "data" and parts[-1].isdigit():
                    value = archive.read(item)
                    actual_storage[(len(value), sha(value))] += 1
        require(actual_storage == expected_storage, "Physical ZIP storage differs from declared tensors")
    require(tensor_count == 4630 and storage_bytes == 20663008, "Full tensor-storage byte coverage")
    return {
        "schema": "hepta.noncapital-eight-root.portable-archive-readback.v1",
        "passed": True,
        "archives": verified,
        "original_result_sha256": RESULT,
        "original_all_files_sha256": ALL_FILES,
        "source_manifest_sha256": SOURCE,
        "source_members_including_manifest": 43,
        "scientific_files_verified_against_original_ALL_FILES": 777,
        "numeric_Torch_packets_verified": 194,
        "physical_serialized_tensor_storages_verified_without_Torch": tensor_count,
        "physical_storage_bytes": storage_bytes,
        "unreferenced_or_expanded_tensor_storages": 0,
        "scientific_members_omitted": 0,
        "new_neural_forwards": 0,
        "new_scientific_draws": 0,
        "alpha_reserved": False,
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = verify(args.directory)
    payload = json.dumps(report, sort_keys=True, indent=2) + "\n"
    if args.report:
        with args.report.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    print(payload, end="")
