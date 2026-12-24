"""One fixed bytes-only archive. No scientific or subprocess entry points."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys
import time
import traceback
import zipfile

SOURCE = Path("/home/qian-qi/.cache/ndu-hia-encoder0-affine-source-282018167c22-v2/run_v1")
OUTPUT = Path("/home/qian-qi/.cache/ndu-hia-encoder0-affine-archive-282018167c22-v2")
ARCHIVE = "HIA_Encoder0_Affine_v2_Actual.zip"
ROOT_JOB = "1a2a87c6867-d253-1d547"
PINS = {
    "RESULT.json": {"bytes": 109970, "sha256": "590d266add74819f248584a86a27680353cf751728213d2a7cfbed7d97444df0"},
    "OUTPUT_MANIFEST.json": {"bytes": 38251, "sha256": "c8ad930eb7e488cf1d647d4fd1a8b3e80aa1446ef84cc2fdbb0261b73c46df22"},
}
TOTAL = 11586455
ZIP_CAP = 16 << 20
READ_CAP = 128 << 20
WRITE_CAP = 20 << 20
README = """# HIA encoder0 affine v2：完整保存证据
本 ZIP 收录全部 245 件原始文件、11,586,455 字节：含原 RESULT 和 OUTPUT_MANIFEST、28 项正负案例、完整流、输入/输出缓冲、编译和 bootstrap 产物及回执。成员名相对原 run_v1。ZIP 时间固定为 1980-01-01，仅用于确定打包；原 stat 身份保留在 FILE_INDEX.json。

原 RESULT 记录 28/28 返回案例通过各自指定检查。Root 已观察原 H 1a2a87c6867-d253-1d547 为 exit 0、完整持久终态和双 EOF。本打包器不查询或制造 H 回执；实际控制证据由 Root 单独发布。

lowering_refinement 仍是 unsupported_not_executed。完整 encoder/model forward、Torch GEMM 逐字等价、production adoption 均为 false。原 165810 项资格不继承。有限案例不能证明一般 lowering refinement 或已部署多模态/NDU 后端。

本次只做字节打包与核验；不执行编译、HIA/native 案例、模型、数值资格、exp/log、AD 或 LP，不修改任何旧文件或失败。成功须同时有本次实际 H exit 0；PACK_RESULT.json 写成后，最后的 deadline、close 或输出门仍可能失败，不能仅依据该中途快照判通过。
"""


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def version(s):
    return {k: getattr(s, "st_" + k) for k in
            ("dev", "ino", "size", "mode", "nlink", "uid", "gid", "mtime_ns", "ctime_ns")}


def relative(name):
    p = PurePosixPath(name)
    need(type(name) is str and name and not p.is_absolute() and str(p) == name
         and "\\" not in name and "\0" not in name and all(x not in (".", "..") for x in p.parts),
         "canonical_relative_name")
    need(len(name.encode("utf-8")) <= 1024, "bounded_name")
    return name


class Budget:
    def __init__(self):
        self.start = time.monotonic_ns()
        self.cpu = time.process_time_ns()
        self.phase = "admission"
        self.read_calls = self.read_requested = self.read_returned = 0
        self.write_calls = self.write_requested = self.write_returned = 0
        self.member_calls = self.member_requested = self.member_returned = 0
        self.fsync_calls = self.close_calls = 0
        self.cleanup_errors = []
        self.progress = {"packed": [], "verified": [], "final_original_reads": []}

    def check(self, cleanup=False):
        need(time.monotonic_ns() - self.start <= (55 if cleanup else 45) * 10**9, "archive_deadline")
        need(shutil.disk_usage(OUTPUT.parent).free >= 64 << 20, "keep_free_bytes")

    def note(self, error, label):
        value = {"operation": label, "type": type(error).__name__, "message": str(error)}
        self.cleanup_errors.append(value)
        return value

    @contextlib.contextmanager
    def closing(self, value, action, label):
        primary = None
        try:
            yield value
        except BaseException as error:
            primary = error
            raise
        finally:
            self.close_calls += 1
            try:
                action()
            except BaseException as error:
                self.note(error, label)
                if primary is None:
                    raise
                primary.add_note("cleanup " + label + ": " + type(error).__name__ + ": " + str(error))

    def sync(self, fd):
        self.fsync_calls += 1
        os.fsync(fd)

    def read(self, path, expected=None, expected_version=None):
        self.check()
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode), "regular_read")
        cap = expected["bytes"] if expected is not None else ZIP_CAP
        need(0 <= before.st_size <= cap, "read_extent")
        if expected is not None:
            need(before.st_size == cap, "exact_read_extent")
        identity = version(before)
        if expected_version is not None:
            need(identity == expected_version, "original_stat_unchanged")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with self.closing(fd, lambda: os.close(fd), "read:" + str(path)):
            need(version(os.fstat(fd)) == identity, "read_open_identity")
            chunks, remaining = [], before.st_size
            while True:
                self.check()
                request = min(65536, remaining) if remaining else 1
                need(self.read_returned + request <= READ_CAP, "read_reservation")
                self.read_requested += request
                self.read_calls += 1
                block = os.read(fd, request)
                self.read_returned += len(block)
                if not remaining:
                    need(not block, "read_exact_eof")
                    break
                need(bool(block), "read_short")
                remaining -= len(block)
                chunks.append(block)
            need(version(os.fstat(fd)) == identity == version(path.lstat()), "read_close_identity")
        data = b"".join(chunks)
        if expected is not None:
            need(pin(data) == expected, "read_full_bytes_sha")
        return data, identity

    def write_fd(self, fd, data, cleanup=False):
        self.check(cleanup)
        limit = WRITE_CAP if cleanup else WRITE_CAP - (1 << 20)
        need(self.write_returned + len(data) <= limit, "write_reservation")
        view, done = memoryview(data), 0
        while done < len(view):
            self.check(cleanup)
            self.write_requested += len(view) - done
            self.write_calls += 1
            count = os.write(fd, view[done:])
            self.write_returned += count
            need(count > 0, "write_progress")
            done += count
        return done

    def save(self, name, data, cleanup=False):
        need(len(data) <= 1 << 20, "metadata_extent")
        fd = os.open(OUTPUT / relative(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with self.closing(fd, lambda: os.close(fd), "save:" + name):
            self.write_fd(fd, data, cleanup)
            self.sync(fd)
        return pin(data)

    def snapshot(self):
        return {"phase": self.phase, "wall_ns": time.monotonic_ns() - self.start,
                "cpu_ns": time.process_time_ns() - self.cpu,
                "read": {"calls": self.read_calls, "requested": self.read_requested, "returned": self.read_returned},
                "write": {"calls": self.write_calls, "requested": self.write_requested, "returned": self.write_returned},
                "archive_member": {"calls": self.member_calls, "requested": self.member_requested, "returned": self.member_returned},
                "fsync_calls": self.fsync_calls, "close_calls": self.close_calls,
                "cleanup_errors": self.cleanup_errors, "progress": self.progress}


class ZipSink:
    def __init__(self, budget, fd):
        self.budget, self.fd = budget, fd

    def tell(self):
        return os.lseek(self.fd, 0, os.SEEK_CUR)

    def seek(self, offset, whence=os.SEEK_SET):
        self.budget.check()
        current = self.tell()
        base = 0 if whence == os.SEEK_SET else current if whence == os.SEEK_CUR else os.fstat(self.fd).st_size
        need(whence in (os.SEEK_SET, os.SEEK_CUR, os.SEEK_END) and 0 <= base + offset <= ZIP_CAP, "zip_seek")
        return os.lseek(self.fd, offset, whence)

    def write(self, data):
        need(self.tell() + len(data) <= ZIP_CAP, "zip_extent_reservation")
        return self.budget.write_fd(self.fd, data)

    def flush(self):
        self.budget.sync(self.fd)


def inventory(root, expected, budget):
    budget.check()
    for p in (root, *root.parents):
        need(stat.S_ISDIR(p.lstat().st_mode), "directory_no_symlink")
    files, directories = {}, {}
    for current, names, leaves in os.walk(root, followlinks=False):
        budget.check()
        path = Path(current)
        directories[path.relative_to(root).as_posix()] = version(path.lstat())
        need(len(directories) <= 256, "directory_count")
        for name in names:
            need(stat.S_ISDIR((path / name).lstat().st_mode), "child_directory_no_symlink")
        for name in leaves:
            leaf = path / name
            rel = relative(leaf.relative_to(root).as_posix())
            value = leaf.lstat()
            need(stat.S_ISREG(value.st_mode) and rel in expected, "exact_regular_file_set")
            files[rel] = version(value)
            need(value.st_size == expected[rel]["bytes"] and len(files) <= 245, "inventory_extent")
    need(set(files) == set(expected), "complete_original_file_set")
    return {"files": files, "directories": directories}


def pack(budget):
    original = {}
    for name, expected in PINS.items():
        original[name], _ = budget.read(SOURCE / name, expected)
    manifest, result = (json.loads(original[x]) for x in ("OUTPUT_MANIFEST.json", "RESULT.json"))
    need(manifest["schema"] == "ndu.encoder0.affine.output.v1" and manifest["excludes_self_and_result"] is True, "manifest_contract")
    expected = dict(manifest["files"])
    need(len(expected) == 243 and not set(expected).intersection(PINS), "original_243")
    for name, value in expected.items():
        relative(name)
        need(set(value) == {"bytes", "sha256"} and type(value["bytes"]) is int and 0 <= value["bytes"] <= 1048576
             and type(value["sha256"]) is str and len(value["sha256"]) == 64, "member_pin")
    need(sum(x["bytes"] for x in expected.values()) == manifest["bytes"] == 11438234, "original_total")
    expected.update(PINS)
    need(len(expected) == 245 and sum(x["bytes"] for x in expected.values()) == TOTAL, "complete_total")
    need(result["passed"] is True and result["complete"] is True and result["first_error"] is None
         and result["native_case_returns"] == result["native_case_attempts"] == result["planned_cases"] == 28
         and len(result["cases"]) == 28 and all(x["passed"] is True for x in result["cases"]), "saved_case_result")
    need(result["lowering_refinement"] == "unsupported_not_executed" and result["full_encoder_or_model_forward"] is False
         and result["torch_gemm_bit_equivalence"] is False and result["production_adopted"] is False, "preserved_scope")
    before = inventory(SOURCE, expected, budget)
    budget.phase = "pack_all_originals"
    archive_fd = os.open(OUTPUT / ARCHIVE, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with budget.closing(archive_fd, lambda: os.close(archive_fd), "archive_descriptor"):
        writer = zipfile.ZipFile(ZipSink(budget, archive_fd), "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False)
        with budget.closing(writer, writer.close, "zip_writer"):
            for name in sorted(expected):
                data, _ = budget.read(SOURCE / name, expected[name], before["files"][name])
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                writer.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
                budget.progress["packed"].append(name)
        budget.sync(archive_fd)
    archive_raw, _ = budget.read(OUTPUT / ARCHIVE)
    archive_pin = pin(archive_raw)
    budget.phase = "full_member_byte_comparison"
    reader = zipfile.ZipFile(io.BytesIO(archive_raw), "r")
    with budget.closing(reader, reader.close, "zip_reader"):
        infos = reader.infolist()
        need([x.filename for x in infos] == sorted(expected), "zip_exact_unique_members")
        for info in infos:
            name = info.filename
            need(info.file_size == expected[name]["bytes"] and info.compress_type == zipfile.ZIP_DEFLATED
                 and not info.is_dir() and not info.flag_bits & 1, "zip_member_contract")
            member = reader.open(info, "r")
            with budget.closing(member, member.close, "member:" + name):
                pieces, remaining = [], info.file_size
                while True:
                    budget.check()
                    request = min(65536, remaining) if remaining else 1
                    need(budget.member_returned + request <= 16 << 20, "decoded_member_reservation")
                    budget.member_calls += 1
                    budget.member_requested += request
                    block = member.read(request)
                    budget.member_returned += len(block)
                    if not remaining:
                        need(not block, "member_exact_eof")
                        break
                    need(bool(block), "member_short")
                    pieces.append(block)
                    remaining -= len(block)
            decoded = b"".join(pieces)
            source, _ = budget.read(SOURCE / name, expected[name], before["files"][name])
            need(decoded == source and pin(decoded) == expected[name], "full_member_byte_compare")
            budget.progress["verified"].append(name)
    del archive_raw
    budget.phase = "final_original_full_pass"
    for name in sorted(expected):
        budget.read(SOURCE / name, expected[name], before["files"][name])
        budget.progress["final_original_reads"].append(name)
    need(inventory(SOURCE, expected, budget) == before, "original_tree_before_after_equal")
    output_pins = {ARCHIVE: archive_pin}
    for name, data in (("ORIGINAL_RESULT.json", original["RESULT.json"]),
                       ("ORIGINAL_OUTPUT_MANIFEST.json", original["OUTPUT_MANIFEST.json"]),
                       ("README_ZH.md", README.encode("utf-8")),
                       ("FILE_INDEX.json", encode({"source_root": str(SOURCE), "files": expected, "initial_and_final_identity": before}))):
        output_pins[name] = budget.save(name, data)
    receipt = {"schema": "hepta.hia.encoder0.affine.actual-archive.v1", "source_root": str(SOURCE),
               "source_files": 245, "source_bytes": TOTAL, "original_metadata": PINS,
               "archive": {"name": ARCHIVE, **archive_pin}, "each_member_full_byte_comparison": True,
               "original_tree_before_after_equal": True, "originals_reexecuted": False,
               "original_job_reported_by_root": ROOT_JOB, "control_receipt_not_requeried": True,
               "lowering_refinement": result["lowering_refinement"], "new_native_calls": 0,
               "new_scientific_calls": 0, "new_compiler_calls": 0, "zip_time_is_fixed_not_original_mtime": True,
               "requires_actual_archive_job_exit_zero": True}
    output_pins["ARCHIVE_RECEIPT.json"] = budget.save("ARCHIVE_RECEIPT.json", encode(receipt))
    budget.phase = "final_artifacts"
    report = {"schema": "hepta.hia.encoder0.affine.archive-pack-result.v1", "passed_before_final_checks": True,
              "requires_actual_exit_zero": True, "io_snapshot_before_own_write_and_final_reads": budget.snapshot(),
              "output_pins_before_own_write": output_pins, "original_source_and_member_checks": 245,
              "lowering_refinement": "unsupported_not_executed"}
    output_pins["PACK_RESULT.json"] = budget.save("PACK_RESULT.json", encode(report))
    need({x.name for x in OUTPUT.iterdir()} == set(output_pins), "exact_output_set")
    need(sum(x["bytes"] for x in output_pins.values()) <= WRITE_CAP, "output_total")
    for name, value in output_pins.items():
        budget.read(OUTPUT / name, value)
    fd = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    with budget.closing(fd, lambda: os.close(fd), "output_directory"):
        budget.sync(fd)
    budget.check()
    print(json.dumps({"passed": True, "archive": archive_pin, "source_files": 245, "source_bytes": TOTAL,
                      "output_files": len(output_pins), "output_bytes": sum(x["bytes"] for x in output_pins.values()),
                      "final_io": {k: v for k, v in budget.snapshot().items() if k != "progress"},
                      "completed_passes": {k: len(v) for k, v in budget.progress.items()},
                      "lowering_refinement": "unsupported_not_executed"},
                     separators=(",", ":")), flush=True)
    budget.check()


def main():
    budget, owned = Budget(), False
    try:
        need(__debug__, "assertions_enabled")
        need(shutil.disk_usage(OUTPUT.parent).free >= 128 << 20, "start_free_bytes")
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        owned = True
        pack(budget)
        return 0
    except BaseException as error:
        failure = {"schema": "hepta.hia.encoder0.affine.archive-failure.v1", "passed": False,
                   "primary_type": type(error).__name__, "primary_message": str(error),
                   "traceback": "".join(traceback.format_exception(error)), "budget": budget.snapshot(),
                   "partial_outputs_retained": owned, "retry_or_cleanup_performed": False}
        if owned:
            try:
                budget.save("FAILURE.json", encode(failure), cleanup=True)
            except BaseException as cleanup:
                budget.note(cleanup, "save_failure")
                failure["failure_record_write_error"] = {"type": type(cleanup).__name__, "message": str(cleanup)}
        print(json.dumps(failure, ensure_ascii=False, separators=(",", ":")), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
