"""Restore only complete original metadata; never import a numerical backend."""
import hashlib
import io
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import tarfile
import time

HERE = Path(__file__).resolve().parent
PARTS = Path("/tmp/hepta-dynamics-20261208-transport/common-step-metadata-xz-v1")
DESTINATION = HERE / "common_step_evidence_v1"
XZ_SHA = "50736a28f98d4409fc834baffb9199d5dc7fed347de15db22b8d417442468dcd"
INDEX_SHA = "652372c3393f010bbd91301fbc2906cb343da58a3756d69631a415ca6d28ddd0"
ROOT = "functional_K20_common_joint_finite_steps_complete_v1/"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    started, cpu = time.perf_counter(), time.process_time()
    chunks, offset, version, local_cost = [], 0, None, []
    for part in sorted(PARTS.glob("*.bin")):
        receipt = json.loads(part.with_name(part.stem + "-RAW.json").read_bytes())
        raw = part.read_bytes()
        require(receipt["offset"] == offset == int(part.stem), "contiguous original offset")
        require(receipt["size"] == 545816 and receipt["next_offset"] == offset + len(raw), "complete original chunk size")
        require(sha(raw) == receipt["chunk_sha256"], "independent original chunk digest")
        version = receipt["version"] if version is None else version
        require(receipt["version"] == version, "one pinned original file version")
        require(receipt["eof"] == (receipt["next_offset"] == 545816), "exact original EOF")
        chunks.append(raw)
        offset = receipt["next_offset"]
        local_cost.append(json.loads(part.with_name(part.stem + "-LOCAL.json").read_bytes()))
    compressed = b"".join(chunks)
    require(len(chunks) == 9 and len(compressed) == 545816 and sha(compressed) == XZ_SHA, "full original XZ bytes")
    raw_tar = lzma.decompress(compressed)
    bodies, modes = {}, {}
    with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as archive:
        members = archive.getmembers()
        require(len(members) == 229, "complete original metadata member count")
        for member in members:
            name = PurePosixPath(member.name)
            require(member.isfile() and not name.is_absolute() and ".." not in name.parts, "unique confined regular original")
            require(name.suffix != ".npz" and member.name not in bodies, "metadata only and no duplicate member")
            body = archive.extractfile(member).read()
            require(len(body) == member.size and not member.mode & 0o7000, "complete ordinary original metadata")
            bodies[member.name], modes[member.name] = body, member.mode & 0o777
    index_raw = bodies[ROOT + "INDEX.json"]
    require(sha(index_raw) == INDEX_SHA, "independently returned original full index")
    index = json.loads(index_raw)
    pins = {member["name"]: member for member in index["members"]}
    require(len(pins) == len(index["members"]) == 283, "complete unique full-artifact index")
    names = {name for name in pins if not name.endswith(".npz")}
    require(set(bodies) == names | {ROOT + "INDEX.json", ROOT + "COMPLETE.json"}, "all and only original non-NPZ members")
    for name in names:
        require(len(bodies[name]) == pins[name]["size"] and sha(bodies[name]) == pins[name]["sha256"], "full original member bytes")
    archive_return = json.loads((HERE / "common_step_execution_v1/ARCHIVE-RETURN.json").read_bytes())
    complete = json.loads(bodies[ROOT + "COMPLETE.json"])
    require(complete["full_artifact"] == archive_return["full_artifact"], "exact original full archive receipt")
    require(complete["journal_verification"] == archive_return["journal_verification"], "same complete remote header and byte verification")
    require(complete["index_sha256"] == INDEX_SHA, "same independent original index")
    # This is the first local write after every original archive check passes.
    DESTINATION.mkdir(exist_ok=False)
    written = []
    for name, body in bodies.items():
        path = DESTINATION / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            require(stream.write(body) == len(body), "full create-only local member")
        os.chmod(path, modes[name])
        require(path.read_bytes() == body, "full local original readback")
        written.append({"name": name, "bytes": len(body), "sha256": sha(body), "mode": modes[name]})
    result = {"schema": "hepta.common-finite-original-metadata-local-restore.v1", "XZ_bytes": len(compressed),
        "XZ_sha256": XZ_SHA, "remote_version": version, "decompressed_original_tar_bytes": len(raw_tar),
        "decompressed_tar_sha256_calculated_locally": sha(raw_tar), "original_index_sha256": INDEX_SHA,
        "members": len(written), "member_bytes": sum(item["bytes"] for item in written), "files": written,
        "remote_full_NPZ_byte_header_verification": archive_return["journal_verification"],
        "local_NPZ_downloaded_or_decoded": 0, "new_fits": 0, "new_gradients": 0, "new_finite_steps": 0,
        "new_future_or_teacher_calls": 0, "local_transport_chunk_cost": local_cost,
        "remote_tool_and_network_CPU": "NOT_INSTRUMENTED; not zero and not part of model CPU",
        "wall_seconds_before_receipt": time.perf_counter() - started, "CPU_seconds_before_receipt": time.process_time() - cpu}
    with (DESTINATION / "LOCAL_RESTORE.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key not in ("files", "local_transport_chunk_cost")}))


if __name__ == "__main__":
    main()
