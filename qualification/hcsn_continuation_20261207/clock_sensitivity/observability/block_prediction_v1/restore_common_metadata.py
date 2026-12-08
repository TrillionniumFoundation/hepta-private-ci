"""Restore exact original metadata; no NumPy, fit, gradient, or direction call."""
import hashlib
import io
import json
import lzma
from pathlib import Path, PurePosixPath
import struct
import tarfile
import time

HERE = Path(__file__).resolve().parent
PARTS = Path("/tmp/hepta-dynamics-20261208-transport/common-protection-metadata-xz-v1")
DESTINATION = HERE / "common_protection_evidence_v1"
XZ_SHA = "04fc5140e66bb50e6dcd3ab835da877e81ac2a6b4d768d27736ec879661cd3bd"
TAR_SHA = "9351b5595afbe9cc3eb433866612bf91a64bf7d44062e21258575e309a4cca10"
INDEX_SHA = "dcb72c5bfad121e2245579fcb8397eaa85414f263254c01d9e7806b592ec6930"
ROOT = "functional_K20_common_protection_complete_v1/"
RESULTS = "functional_K20_common_protection_v1/results/"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    started, cpu = time.perf_counter(), time.process_time()
    chunks, offset, version = [], 0, None
    for part in sorted(PARTS.glob("*.bin")):
        receipt = json.loads(part.with_name(part.stem + "-RAW.json").read_bytes())
        data = part.read_bytes()
        require(receipt["offset"] == offset == int(part.stem), "continuous original chunk offset")
        require(receipt["next_offset"] - offset == len(data), "original chunk size")
        require(sha(data) == receipt["chunk_sha256"], "original per-chunk SHA")
        require(receipt["size"] == 1914552, "fixed original transport length")
        if version is None:
            version = receipt["version"]
        require(receipt["version"] == version, "one immutable remote version")
        require(receipt["eof"] == (receipt["next_offset"] == 1914552), "exact original EOF")
        chunks.append(data)
        offset = receipt["next_offset"]
    encoded = b"".join(chunks)
    require(len(chunks) == 30 and len(encoded) == 1914552 and sha(encoded) == XZ_SHA, "complete exact XZ")
    raw_tar = lzma.decompress(encoded)
    require(len(raw_tar) == 38338560 and sha(raw_tar) == TAR_SHA, "entire original tar byte stream")
    with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as archive:
        members = archive.getmembers()
        names = [member.name for member in members]
        require(len(names) == len(set(names)) == 2166, "complete unique original metadata roster")
        bodies = {}
        for member in members:
            name = PurePosixPath(member.name)
            require(member.isfile() and not name.is_absolute() and ".." not in name.parts, "regular confined archive member")
            require(name.suffix != ".npz", "no local scientific NPZ copy")
            body = archive.extractfile(member).read()
            require(len(body) == member.size, "complete original member bytes")
            bodies[member.name] = body
    index_body = bodies[ROOT + "INDEX.json"]
    require(sha(index_body) == INDEX_SHA, "independently returned complete index SHA")
    index = json.loads(index_body)
    indexed = {member["name"]: member for member in index["members"]}
    require(len(indexed) == len(index["members"]) == 2692, "unique original full index")
    metadata_names = {name for name in indexed if not name.endswith(".npz")}
    require(set(bodies) == metadata_names | {ROOT + "INDEX.json", ROOT + "COMPLETE.json"}, "metadata exactly covers full non-NPZ roster")
    for name in metadata_names:
        require(len(bodies[name]) == indexed[name]["size"] and sha(bodies[name]) == indexed[name]["sha256"], "original indexed member identity")
    scalar_data = json.loads(bodies[ROOT + "SELECTED_ORIGINAL_SCALARS.json"])
    scalar_arrays = scalar_positions = 0
    expected_points = [f"{seed}__{model}__{backend}" for seed in (930823, 930827)
                       for model in (860201, 860203) for backend in ("hcsn", "ordinary_linear")]
    require([point["point"] for point in scalar_data["points"]] == expected_points, "complete fixed eight points")
    for point in scalar_data["points"]:
        for stage, arrays in point["original_small_arrays"].items():
            record = json.loads(bodies[RESULTS + point["point"] + "/" + stage + "/RECORD.json"])
            descriptors = {item["key"]: item for item in record["array_index"]}
            for key, item in arrays.items():
                raw = bytes.fromhex(item["fp64_le_hex"])
                descriptor = item["descriptor"]
                require(descriptors[key] == descriptor and descriptor["dtype"] == "float64", "same original array descriptor")
                require(len(raw) == descriptor["bytes"] and sha(raw) == descriptor["raw_sha256"], "original small array bytes")
                values = struct.unpack("<" + "d" * (len(raw) // 8), raw)
                require(len(values) == len(item["original_values"]), "original scalar count")
                require(b"".join(struct.pack("<d", value) for value in item["original_values"]) == raw, "JSON scalar FP64 bit roundtrip")
                scalar_arrays += 1
                scalar_positions += len(values)
    # No writes are made until every complete archive/member/scalar check passes.
    DESTINATION.mkdir(exist_ok=False)
    written = []
    for name, body in bodies.items():
        path = DESTINATION / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            require(stream.write(body) == len(body), "complete local create-only write")
        require(path.read_bytes() == body, "full local fresh readback")
        written.append({"name": name, "bytes": len(body), "sha256": sha(body)})
    receipt = {"schema": "hepta.common-protection-original-metadata-local-restore.v1",
        "XZ_bytes": len(encoded), "XZ_sha256": XZ_SHA, "remote_version": version,
        "original_tar_bytes": len(raw_tar), "original_tar_sha256": TAR_SHA,
        "original_index_sha256": INDEX_SHA, "members": len(written),
        "member_bytes": sum(member["bytes"] for member in written), "files": written,
        "small_arrays_bit_roundtripped": scalar_arrays, "original_scalar_positions": scalar_positions,
        "original_scientific_NPZ_downloaded": 0, "new_fits": 0, "new_gradients": 0,
        "new_directions": 0, "new_finite_steps": 0, "new_future_or_teacher_calls": 0,
        "wall_seconds_before_receipt": time.perf_counter() - started,
        "CPU_seconds_before_receipt": time.process_time() - cpu,
        "earlier_local_exploratory_decode": {"XZ_bytes": 1914552, "tar_bytes": 38338560,
            "tool_process_wall_seconds": 0.491174509, "CPU_seconds": "NOT_INSTRUMENTED", "new_numerical_calls": 0}}
    with (DESTINATION / "LOCAL_RESTORE.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in receipt.items() if key != "files"}))


if __name__ == "__main__":
    main()
