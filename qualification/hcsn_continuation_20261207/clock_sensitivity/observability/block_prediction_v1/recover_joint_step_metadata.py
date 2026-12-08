"""Recover and hash every original metadata member; numerical arrays stay on ROG."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import time

HERE = Path(__file__).parent
TRANSPORT = Path("/tmp/hepta-dynamics-20261208-transport/joint-step-metadata-v1")
SHA = "544119179b4c1157e61512d6fa5953c885a6150baaec4300d0ec984f00765bcb"
INDEX_SHA = "4a0ceb93eb583c2a1c1fe79ad55ec80b35e6735b6bc4a9dc725d381c8e9e1c2e"


def main():
    began, cpu = time.perf_counter(), time.process_time()
    receipt = json.loads((HERE / "joint_step_operation_v1/METADATA_DOWNLOAD.json").read_bytes())
    pieces, offset, version = [], 0, receipt["chunks"][0]["version"]
    for i, row in enumerate(receipt["chunks"]):
        raw = (TRANSPORT / f"part{i:03d}").read_bytes()
        if row["version"] != version or row["offset"] != offset or len(raw) != row["next_offset"] - offset or \
                hashlib.sha256(raw).hexdigest() != row["chunk_sha256"]:
            raise ValueError("contiguous exact original metadata chunks")
        pieces.append(raw)
        offset = row["next_offset"]
    payload = b"".join(pieces)
    if offset != 804233 or not receipt["chunks"][-1]["eof"] or hashlib.sha256(payload).hexdigest() != SHA:
        raise ValueError("complete original metadata archive identity")
    with (TRANSPORT / "METADATA.tar.gz").open("xb") as stream:
        stream.write(payload)
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        names = archive.getnames()
        if len(names) != 215 or len(set(names)) != len(names):
            raise ValueError("complete unique metadata member roster")
        index_name = "functional_K20_GN_joint_finite_steps_complete_v1/INDEX.json"
        index_raw = archive.extractfile(index_name).read()
        if hashlib.sha256(index_raw).hexdigest() != INDEX_SHA:
            raise ValueError("complete external index pin")
        index = json.loads(index_raw)
        pins = {m["name"]: m for m in index["members"]}
        destination = HERE / "joint_step_evidence_v1"
        destination.mkdir()
        recovered = []
        for member in archive.getmembers():
            path = Path(member.name)
            if not member.isfile() or path.is_absolute() or ".." in path.parts or path.suffix == ".npz":
                raise ValueError("only complete original regular metadata members")
            raw = archive.extractfile(member).read()
            sha = hashlib.sha256(raw).hexdigest()
            pin = pins.get(member.name)
            if pin is None and path.name not in ("INDEX.json", "COMPLETE.json"):
                raise ValueError("metadata member absent from complete archive index")
            if pin is not None and (len(raw) != pin["size"] or sha != pin["sha256"]):
                raise ValueError("complete original metadata byte mismatch")
            target = destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
            if target.read_bytes() != raw:
                raise IOError("fresh local complete metadata readback")
            recovered.append({"path": member.name, "bytes": len(raw), "sha256": sha,
                "complete_index_bound": pin is not None})
    remote_npz = [m for m in index["members"] if m["name"].endswith(".npz")]
    if len(remote_npz) != 56:
        raise ValueError("all fifty-six original parameter checkpoints retained remotely")
    record = {"schema": "hepta.joint-step-complete-metadata-local-recovery.v1",
        "metadata_archive_bytes": len(payload), "metadata_archive_sha256": SHA,
        "remote_full_archive_sha256": "f3869432f9e5f2cecc3e16e207aeb9cd271d728b7b692cb2daf538f6e9b219a1",
        "index_sha256": INDEX_SHA, "members": recovered, "remote_original_NPZ": remote_npz,
        "local_NPZ_downloaded": 0, "numeric_arrays_decoded": 0, "new_fits": 0,
        "wall_seconds": time.perf_counter() - began, "CPU_seconds": time.process_time() - cpu}
    with (destination / "LOCAL_RECOVERY.json").open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"local_metadata_members": len(recovered), "local_metadata_bytes": sum(m["bytes"] for m in recovered),
        "verified_index_members": sum(m["complete_index_bound"] for m in recovered), "remote_NPZ": len(remote_npz),
        "destination": str(destination.resolve()), "new_fits": 0, "numeric_arrays_decoded": 0,
        "wall_seconds": record["wall_seconds"], "CPU_seconds": record["CPU_seconds"]}))


if __name__ == "__main__":
    main()
