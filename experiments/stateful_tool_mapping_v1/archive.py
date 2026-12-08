"""Exact public/audit transport; private SQLite and signer custody stay at owner."""
import gzip
import hashlib
import io
from pathlib import Path
import tarfile
import time
from experiments.stateful_tool_loop_v2.common import sha
from experiments.stateful_tool_loop_v2.public_process import write

DIRECTORIES = ("inputs", "public", "worker", "controller", "planner", "handoff", "native", "controller-code", "planner-code")
TOP = ("LAUNCH-SPEC.json", "PREPARED.json", "RUN-INTENT.json", "RESULT.json", "FROZEN-SOURCES.zip")


def freeze_public_archive(root):
    wall, cpu = time.perf_counter(), time.process_time()
    paths = [root / key for key in TOP if (root / key).exists()]
    for directory in DIRECTORIES:
        base = root / directory
        if base.is_symlink():
            raise ValueError("archive source directory cannot be linked")
        for path in sorted(base.rglob("*")):
            if path.is_symlink():
                raise ValueError("archive original cannot be linked")
            if path.is_file():
                paths.append(path)
    roster = []
    for path in sorted(paths):
        raw = path.read_bytes()
        roster.append(dict(path=path.relative_to(root).as_posix(), bytes=len(raw), sha256=sha(raw)))
    index = dict(schema="hepta.fixed-mapping-public-original-index.v1", files=roster,
        scope="complete listed public bytes, native command returns and task journals; not a claim that private owner state was exported",
        private_retained_at_owner=["world.sqlite", "owner"], private_signer_keys_exported=False,
        native_act_authority=False, independent_science_n=0, adoption="NO_ADOPTION")
    index_sha = write(root / "PUBLIC-ORIGINAL-INDEX.json", index)
    roster = roster+[dict(path="PUBLIC-ORIGINAL-INDEX.json", bytes=(root / "PUBLIC-ORIGINAL-INDEX.json").stat().st_size, sha256=index_sha)]
    output = root / "PUBLIC-ORIGINALS.tar.gz"
    with output.open("xb") as file:
        with gzip.GzipFile(filename="", mode="wb", fileobj=file, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for row in roster:
                    raw = (root / row["path"]).read_bytes()
                    if len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
                        raise ValueError("original changed between index and archive; partial transport retained")
                    info = tarfile.TarInfo(row["path"])
                    info.size, info.mode, info.mtime = len(raw), 0o600, 0
                    archive.addfile(info, io.BytesIO(raw))
        file.flush()
        import os
        os.fsync(file.fileno())
    with tarfile.open(output, "r:gz") as archive:
        members = archive.getmembers()
        if [member.name for member in members] != [row["path"] for row in roster]:
            raise ValueError("complete transport roster differs on readback")
        for member, row in zip(members, roster, strict=True):
            raw = archive.extractfile(member).read()
            if not member.isfile() or len(raw) != row["bytes"] or sha(raw) != row["sha256"]:
                raise ValueError("transport member differs on complete original-byte readback")
    with output.open("rb") as file:
        archive_sha = hashlib.file_digest(file, "sha256").hexdigest()
    report = dict(schema="hepta.fixed-mapping-public-archive-return.v1", status="EXACT_LISTED_BYTES_VERIFIED",
        index_sha256=index_sha, archive_sha256=archive_sha, archive_bytes=output.stat().st_size,
        members=len(roster), original_bytes=sum(row["bytes"] for row in roster),
        process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="index, complete tar creation and every member readback; final archive return write excluded",
        native_act_authority=False, independent_science_n=0, adoption="NO_ADOPTION")
    write(root / "ARCHIVE-RETURN.json", report)
    return report
