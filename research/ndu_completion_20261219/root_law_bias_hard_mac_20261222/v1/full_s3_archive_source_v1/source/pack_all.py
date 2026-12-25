"""Byte-only complete S3 archive; no research modules, NumPy, model or solver."""
import argparse
import hashlib
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import tarfile
import time
import traceback

HERE = Path(__file__).resolve().parent.parent
MIB = 1 << 20
PART = 196608
SOURCE_NAMES = ("source/pack_all.py", "PLAN.json", "INPUTS.json",
                "PROTOCOL_ZH.md", "SCALAR_CHECK_RESULT.json",
                "source/saved_scalar_check.js", "SCIENTIFIC_RESULT_ZH.md",
                "STRICT_MARGIN_PROPOSAL_ZH.md", "ACTUAL_S3_PUBLIC.json")


def require(ok, name):
    if not ok:
        raise ValueError(name)


def encoding(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def file_state(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


class Pack:
    def __init__(self, plan, pins):
        self.plan, self.pins = plan, pins
        self.source, self.output = Path(plan["input_root"]), Path(plan["output_root"])
        self.wall, self.cpu = time.monotonic_ns(), time.process_time_ns()
        self.deadline = time.monotonic() + 850
        self.read_source_bytes = self.read_archive_bytes = self.read_part_bytes = 0
        self.read_output_bytes = self.read_inventory_bytes = self.read_delivery_source_bytes = 0
        self.written_bytes = 0
        self.phase = "admission"
        self.member_checks = []
        self.original_states = {}
        self.output.mkdir(exist_ok=False)
        self.public = self.output / "public"
        self.public.mkdir()
        require(os.statvfs(self.output).f_bavail * os.statvfs(self.output).f_frsize
                >= 4 * (1 << 30), "start_free_4GiB")
        resource.setrlimit(resource.RLIMIT_FSIZE, (800 * MIB, 800 * MIB))
        resource.setrlimit(resource.RLIMIT_CPU, (850, 851))
        self.checkpoint()

    def checkpoint(self):
        require(time.monotonic() < self.deadline, "byte_job_deadline")
        disk = os.statvfs(self.output)
        require(disk.f_bavail * disk.f_frsize >= 2 * (1 << 30), "keep_free_2GiB")
        require(self.written_bytes <= 1792 * MIB, "total_output_1p75GiB")

    def write(self, path, raw):
        self.checkpoint()
        require(self.written_bytes + len(raw) <= 1792 * MIB, "output_reservation")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.written_bytes += len(raw)
        observed = path.read_bytes()
        self.read_output_bytes += len(observed)
        require(observed == raw, "new_small_file_readback")
        return identity(raw)

    def open_source(self, name):
        rel = PurePosixPath(name)
        require(not rel.is_absolute() and rel.parts and ".." not in rel.parts
                and str(rel) == name, "safe_member_name")
        path = self.source / name
        require(path.resolve() == path, "no_source_symlinks")
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        stream = os.fdopen(fd, "rb")
        info = os.fstat(stream.fileno())
        try:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                    and info.st_size == self.pins[name]["bytes"], "original_regular_identity")
            expected = self.original_states.setdefault(name, file_state(info))
            require(file_state(info) == expected, "source_stat_unchanged")
        except BaseException:
            stream.close()
            raise
        return stream, expected

    def close_source(self, stream, expected, digest, name):
        require(file_state(os.fstat(stream.fileno())) == expected, "source_fstat_after")
        require(digest.hexdigest() == self.pins[name]["sha256"], "source_full_SHA")
        stream.close()
        require(file_state((self.source / name).stat()) == expected, "source_path_after")

    def archive(self):
        owner = self
        class Sink:
            def __init__(self, stream):
                self.stream, self.count = stream, 0
            def write(self, raw):
                owner.checkpoint()
                require(self.count + len(raw) <= 800 * MIB, "archive_800MiB")
                require(owner.written_bytes + len(raw) <= 1792 * MIB, "total_output")
                count = self.stream.write(raw)
                require(count == len(raw), "complete_compressed_write")
                self.count += count
                owner.written_bytes += count
                return count
            def flush(self):
                return self.stream.flush()
        class Reader:
            def __init__(self, stream):
                self.stream, self.digest, self.count = stream, hashlib.sha256(), 0
            def read(self, size=-1):
                owner.checkpoint()
                data = self.stream.read(size)
                self.digest.update(data)
                self.count += len(data)
                owner.read_source_bytes += len(data)
                return data
        self.phase = "archive_all_originals"
        path = self.output / "FULL_SCIENCE.tar.xz"
        with path.open("xb") as raw:
            sink = Sink(raw)
            with lzma.LZMAFile(sink, "w", format=lzma.FORMAT_XZ,
                               check=lzma.CHECK_CRC64, preset=3) as compressed:
                with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.USTAR_FORMAT) as archive:
                    for name, pin in sorted(self.pins.items()):
                        source, state = self.open_source(name)
                        try:
                            reader = Reader(source)
                            member = tarfile.TarInfo(name)
                            member.size, member.mode, member.mtime = pin["bytes"], 0o644, 0
                            member.uid = member.gid = 0
                            member.uname = member.gname = ""
                            archive.addfile(member, reader)
                            require(reader.count == pin["bytes"] and source.read(1) == b"",
                                    "complete_original_extent")
                            self.close_source(source, state, reader.digest, name)
                        finally:
                            source.close()
            raw.flush()
            os.fsync(raw.fileno())
        self.archive_bytes = path.stat().st_size
        require(self.archive_bytes <= 800 * MIB, "closed_archive_size")
        return path

    def compare_members(self, path):
        self.phase = "complete_member_byte_comparison"
        names = sorted(self.pins)
        owner = self
        class CompressedReader:
            def __init__(self, stream):
                self.stream = stream
            def read(self, size=-1):
                data = self.stream.read(size)
                owner.read_archive_bytes += len(data)
                return data
        with path.open("rb") as compressed, tarfile.open(
                fileobj=CompressedReader(compressed), mode="r|xz") as archive:
            for index, member in enumerate(archive):
                self.checkpoint()
                require(index < len(names) and member.name == names[index]
                        and member.isfile() and member.size == self.pins[member.name]["bytes"],
                        "one_exact_ordered_regular_member")
                source, state = self.open_source(member.name)
                digest, seen = hashlib.sha256(), 0
                try:
                    stored = archive.extractfile(member)
                    require(stored is not None, "read_regular_member")
                    with stored:
                        while seen < member.size:
                            self.checkpoint()
                            size = min(1 << 20, member.size - seen)
                            left, right = source.read(size), stored.read(size)
                            self.read_source_bytes += len(left)
                            require(len(left) == size and left == right, "member_equals_original_bytes")
                            seen += size
                            digest.update(left)
                        require(source.read(1) == stored.read(1) == b"", "member_exact_eof")
                    self.close_source(source, state, digest, member.name)
                    self.member_checks.append(dict(name=member.name, bytes=seen,
                        sha256=digest.hexdigest(), byte_equal=True))
                finally:
                    source.close()
        require(len(self.member_checks) == len(self.pins), "all_264_members_compared")
        data = b"".join(encoding(row) for row in self.member_checks)
        self.write(self.public / "ARCHIVE_MEMBER_CHECKS.jsonl", data)

    def split(self, archive):
        self.phase = "split_and_complete_reassembly_hash"
        parts, whole = [], hashlib.sha256()
        with archive.open("rb") as stream:
            index = 0
            while raw := stream.read(PART):
                self.checkpoint()
                whole.update(raw)
                self.read_archive_bytes += len(raw)
                name = "parts/part_" + str(index).zfill(5) + ".bin"
                pin = self.write(self.public / name, raw)
                blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                parts.append(dict(index=index, path=name, git_blob=blob, **pin))
                index += 1
        digest, total = hashlib.sha256(), 0
        for part in parts:
            raw = (self.public / part["path"]).read_bytes()
            self.read_part_bytes += len(raw)
            require(identity(raw) == {k: part[k] for k in ("bytes", "sha256")}, "part_readback")
            digest.update(raw)
            total += len(raw)
        require(total == self.archive_bytes and digest.hexdigest() == whole.hexdigest(),
                "complete_reassembly_matches_archive")
        record = dict(schema="hepta.S3.full-archive-parts.v1", archive="FULL_SCIENCE.tar.xz",
            archive_bytes=total, archive_sha256=digest.hexdigest(), part_bytes=PART,
            parts=parts, complete_reassembly_verified=True,
            original_files=len(self.pins), original_bytes=sum(x["bytes"] for x in self.pins.values()))
        self.write(self.public / "PARTS_MANIFEST.json", encoding(record))
        return record

    def core(self):
        self.phase = "full_original_core_copy"
        records = {}
        for name, pin in sorted(self.pins.items()):
            if Path(name).name.startswith(("ARRAYS_", "TRACE_")):
                continue
            require(pin["bytes"] <= 2 * MIB, "bounded_core_file")
            stream, state = self.open_source(name)
            try:
                raw = stream.read()
                self.read_source_bytes += len(raw)
                self.close_source(stream, state, hashlib.sha256(raw), name)
            finally:
                stream.close()
            require(identity(raw) == pin, "complete_core_identity")
            records[name] = self.write(self.public / "core" / name, raw)
        self.write(self.public / "CORE_MANIFEST.json", encoding(dict(
            schema="hepta.S3.original-core.v1", files=records,
            scope="Complete original non-volume files; full 264 originals are in the archive.")))
        return records

    def finish(self, archive, parts, core):
        self.phase = "closing_delivery"
        self.write(self.public / "ORIGINALS_MANIFEST.json", encoding(self.pins))
        for name in ("SCALAR_CHECK_RESULT.json", "SCIENTIFIC_RESULT_ZH.md",
                     "STRICT_MARGIN_PROPOSAL_ZH.md", "ACTUAL_S3_PUBLIC.json"):
            raw = (HERE / name).read_bytes()
            self.read_delivery_source_bytes += len(raw)
            self.write(self.public / name, raw)
        work = dict(source_bytes_read=self.read_source_bytes,
            archive_bytes_read=self.read_archive_bytes,
            part_bytes_read=self.read_part_bytes, immediate_output_readback_bytes=self.read_output_bytes,
            delivery_source_bytes_read=self.read_delivery_source_bytes,
            bytes_written_before_finish=self.written_bytes,
            cpu_before_finish_ns=time.process_time_ns()-self.cpu,
            wall_before_finish_ns=time.monotonic_ns()-self.wall,
            scope="Logical byte counters, not physical disk IO; no scientific reevaluation.")
        self.write(self.public / "PACKAGE_RESULT.json", encoding(dict(
            complete=True, all_members_byte_equal=True, original_files=len(self.pins),
            original_bytes=sum(x["bytes"] for x in self.pins.values()),
            archive_bytes=parts["archive_bytes"], archive_sha256=parts["archive_sha256"],
            part_files=len(parts["parts"]), core_files=len(core), work=work,
            new_model_calls=0, new_gradient_calls=0, new_LP_solves=0,
            original_scientific_acceptance={"7103":False,"8207":False,"9301":False})))
        manifest = {}
        for path in sorted(self.public.rglob("*")):
            if path.is_file():
                raw = path.read_bytes()
                self.read_inventory_bytes += len(raw)
                manifest[str(path.relative_to(self.public))] = identity(raw)
        self.write(self.public / "MANIFEST.json", encoding(manifest))
        self.checkpoint()
        actual = sum(p.stat().st_size for p in self.output.rglob("*") if p.is_file())
        require(actual == self.written_bytes and actual <= 1792 * MIB, "final_inventory_exact_bytes")
        print(json.dumps(dict(complete=True, originals=264, core_files=len(core),
            archive_bytes=parts["archive_bytes"], archive_sha256=parts["archive_sha256"],
            part_files=len(parts["parts"]), output_bytes=actual,
            final_wall_ns=time.monotonic_ns()-self.wall,
            final_cpu_ns=time.process_time_ns()-self.cpu,
            final_logical_reads=dict(originals=self.read_source_bytes, archive=self.read_archive_bytes,
                parts=self.read_part_bytes, immediate_output_readback=self.read_output_bytes,
                output_inventory=self.read_inventory_bytes, delivery_source=self.read_delivery_source_bytes),
            timing_scope="Pack body; source admission and Python startup precede this timer"),
            sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    raw = (HERE / "SOURCE_FREEZE.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.freeze_sha256, "source_freeze_binding")
    freeze = json.loads(raw)
    require(set(freeze["files"]) == set(SOURCE_NAMES), "exact_source_list")
    for name, pin in freeze["files"].items():
        require(identity((HERE / name).read_bytes()) == pin, "frozen_source_bytes")
    plan, pins = json.loads((HERE / "PLAN.json").read_bytes()), json.loads((HERE / "INPUTS.json").read_bytes())
    require(plan["schema"] == "hepta.S3.byte-archive-plan.v1", "plan_schema")
    require(len(pins) == 264 and sum(p["bytes"] for p in pins.values()) == 720260587,
            "fixed_complete_input_count")
    actual = {str(p.relative_to(Path(plan["input_root"])))
              for p in Path(plan["input_root"]).rglob("*") if p.is_file()}
    require(actual == set(pins), "no_missing_or_additional_original_file")
    job = None
    try:
        job = Pack(plan, pins)
        archive = job.archive()
        job.compare_members(archive)
        parts = job.split(archive)
        core = job.core()
        job.finish(archive, parts, core)
    except BaseException:
        if job is not None:
            failure = dict(complete=False, phase=job.phase, automatic_retry=False,
                           traceback=traceback.format_exc(), written_bytes=job.written_bytes)
            try:
                job.write(job.output / "FAILED.json", encoding(failure))
            except BaseException:
                pass
        raise


if __name__ == "__main__":
    main()
