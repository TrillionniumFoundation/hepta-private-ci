"""Byte-only complete archive of the already terminated HIA r3 run."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import time
import traceback
import zipfile

ROOT = Path("/home/qian-qi/.cache/ndu-hia-real-model-snapshot-source-282018167c22-v1/revision_03")
HERE = ROOT / "archive_v1"
RUN = ROOT / "run_v1"
OUT = HERE / "public"
CHUNK = 196608
MAX_OUTPUT = 32 << 20
START = time.monotonic()
PINS = {
    "run_v1/RESULT.json": (7690, "a81f7da41c3d55d035684013504bdf9dc3da013355ecfd90e15e58d7ac2b2f9b"),
    "run_v1/OUTPUT_MANIFEST.json": (78053, "a0ac8390891aefb211698bd5f5b9bd6b185da594393d93a5d1e4685ec034536c"),
    "SOURCE_MANIFEST.json": (6459, "f9189c25b7750cc167b95d11ba00a7a525e195b13c0dd9ff5c0fc9f0a5686853"),
    "PUBLICATION_RECEIPT.json": (12249, "a428be6630a5e87125cc3b7204b743be9d985be614a3e03c08ff884fb66f7477"),
}
STAGE = "setup"


def require(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def guard():
    require(time.monotonic() - START < 290, "archive_deadline")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read_file(path, expected=None):
    guard()
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical_file")
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and 0 <= s.st_size <= (8 << 20), "regular_read_bound")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        require(stamp(os.fstat(fd)) == stamp(s), "open_identity")
        pieces, total = [], 0
        while True:
            guard()
            part = os.read(fd, min(1 << 20, s.st_size + 1 - total))
            if not part:
                break
            pieces.append(part)
            total += len(part)
            require(total <= s.st_size, "read_growth")
        require(total == s.st_size and stamp(os.fstat(fd)) == stamp(s), "read_identity")
    finally:
        os.close(fd)
    require(stamp(path.lstat()) == stamp(s), "path_after_read")
    raw = b"".join(pieces)
    pin = identity(raw)
    if expected is not None:
        require(pin == expected, "pinned_file:" + str(path))
    return raw, pin, stamp(s)


def rel_ok(name):
    p = PurePosixPath(name)
    require(isinstance(name, str) and bool(name) and not p.is_absolute() and
            str(p) == name and all(x not in ("", ".", "..") for x in p.parts) and
            "\\" not in name and "\x00" not in name, "relative_member")
    return name


def paths(root):
    require(root.resolve(strict=True) == root and stat.S_ISDIR(root.lstat().st_mode), "root_directory")
    found = []
    for base, dirs, files in os.walk(root, followlinks=False):
        guard()
        for d in dirs:
            require(stat.S_ISDIR((Path(base) / d).lstat().st_mode), "no_link_directory")
        for f in files:
            p = Path(base) / f
            require(stat.S_ISREG(p.lstat().st_mode), "regular_inventory")
            found.append(rel_ok(p.relative_to(root).as_posix()))
            require(len(found) <= 2048, "file_count_bound")
    return sorted(found)


def check_set(root, expected):
    require(paths(root) == sorted(expected), "exact_run_inventory")
    result = {}
    for rel, pin in sorted(expected.items()):
        _, actual, meta = read_file(root / rel_ok(rel), pin)
        result[rel] = {"identity": actual, "stat": meta}
    return result


def output_bytes():
    total = sum((HERE / x).lstat().st_size for x in paths(HERE))
    require(total <= MAX_OUTPUT, "archive_output_bound")
    return total


def write_new(path, raw):
    guard()
    require(output_bytes() + len(raw) <= MAX_OUTPUT, "write_output_bound")
    with path.open("xb") as f:
        require(f.write(raw) == len(raw), "complete_write")
        f.flush()
        os.fsync(f.fileno())
    require(read_file(path, identity(raw))[0] == raw, "written_readback")


def jbytes(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def main():
    global STAGE
    require(sys.version_info[:3] == (3, 14, 4), "fixed_python_version")
    py = Path("/usr/bin/python3.14")
    py_pin = {"bytes": 7477160, "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
    _, _, py_before = read_file(py, py_pin)
    require(not OUT.exists() and not (HERE / "run_v1.zip").exists(), "fresh_archive_outputs")
    OUT.mkdir(mode=0o700)
    raw = {rel: read_file(ROOT / rel, {"bytes": p[0], "sha256": p[1]})[0]
           for rel, p in PINS.items()}
    manifest = json.loads(raw["run_v1/OUTPUT_MANIFEST.json"])
    result = json.loads(raw["run_v1/RESULT.json"])
    require(result["passed"] is True and result["actual_child"]["returncode"] == 0, "original_result")
    expected = dict(manifest["files"])
    require(manifest["count"] == 434 and manifest["bytes"] == 7736340 and len(expected) == 434,
            "original_manifest_counts")
    require(set(manifest["excludes"]) == {"RESULT.json", "OUTPUT_MANIFEST.json"}, "manifest_excludes")
    for name in ("RESULT.json", "OUTPUT_MANIFEST.json"):
        expected[name] = identity(raw["run_v1/" + name])
    require(len(expected) == 436 and sum(v["bytes"] for v in expected.values()) == 7822083,
            "complete_436_bytes")
    frozen = json.loads(raw["SOURCE_MANIFEST.json"])
    source_pins = {str(ROOT / rel_ok(k)): {"bytes": v["bytes"], "sha256": v["sha256"]}
                   for k, v in frozen["files"].items()}
    for k in ("SOURCE_MANIFEST.json", "PUBLICATION_RECEIPT.json"):
        source_pins[str(ROOT / k)] = identity(raw[k])
    binding = json.loads(read_file(ROOT / "SOURCE_BINDINGS.json", source_pins[str(ROOT / "SOURCE_BINDINGS.json")])[0])
    for k, v in binding["files"].items():
        if k in source_pins:
            require(source_pins[k] == v, "duplicate_source_pin")
        source_pins[k] = v
    source_before = {p: read_file(Path(p), v)[2] for p, v in sorted(source_pins.items())}
    control_path = HERE / "preparation" / "ORIGINAL_H_INPUT.json"
    control_raw, control_pin, control_before = read_file(control_path,
        {"bytes": 1526, "sha256": "56df541d85ac0edf9ea0167aa7f63810c997c3323ac0aa75c5a0eb8e792f6c66"})
    control = json.loads(control_raw)
    self_before = read_file(Path(__file__).resolve())
    STAGE = "original_inventory"
    before = check_set(RUN, expected)
    STAGE = "zip_write"
    zip_path = HERE / "run_v1.zip"
    with zip_path.open("xb") as target:
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=9, allowZip64=False) as z:
            for name, pin in sorted(expected.items()):
                data = read_file(RUN / name, pin)[0]
                info = zipfile.ZipInfo("run_v1/" + name, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
                require(target.tell() <= (16 << 20), "zip_write_bound")
        target.flush()
        os.fsync(target.fileno())
    zip_raw, zip_pin, _ = read_file(zip_path)
    STAGE = "zip_full_member_readback"
    with zipfile.ZipFile(zip_path, "r") as z:
        infos = z.infolist()
        names = ["run_v1/" + x for x in sorted(expected)]
        require([i.filename for i in infos] == names and len(set(names)) == 436, "zip_exact_members")
        for info, name in zip(infos, sorted(expected)):
            guard()
            require(not info.is_dir() and info.file_size == expected[name]["bytes"] and
                    stat.S_ISREG(info.external_attr >> 16) and not (info.flag_bits & 1), "zip_member_metadata")
            unzipped = z.read(info)
            require(unzipped == read_file(RUN / name, expected[name])[0], "zip_exact_original_bytes")
    STAGE = "split_and_reassemble"
    parts, restored = [], bytearray()
    for i, offset in enumerate(range(0, len(zip_raw), CHUNK)):
        piece = zip_raw[offset:offset + CHUNK]
        name = "run_v1.zip.part" + str(i).zfill(4)
        write_new(OUT / name, piece)
        reread = read_file(OUT / name, identity(piece))[0]
        restored.extend(reread)
        parts.append({"path": name, "offset": offset, **identity(piece)})
    require(bytes(restored) == zip_raw, "parts_byte_reconstruction")
    del restored, zip_raw
    STAGE = "final_original_and_source_identity"
    require(check_set(RUN, expected) == before, "run_before_after_identical")
    require({p: read_file(Path(p), v)[2] for p, v in sorted(source_pins.items())} == source_before,
            "source_before_after_identical")
    require(read_file(py, py_pin)[2] == py_before, "python_unchanged")
    require(read_file(control_path, control_pin)[2] == control_before, "control_input_unchanged")
    require(read_file(Path(__file__).resolve()) == self_before, "packer_unchanged")
    STAGE = "public_projection"
    for src, dst in (("run_v1/RESULT.json", "RUN_RESULT.json"),
                     ("run_v1/OUTPUT_MANIFEST.json", "RUN_OUTPUT_MANIFEST.json"),
                     ("SOURCE_MANIFEST.json", "SOURCE_MANIFEST.json"),
                     ("PUBLICATION_RECEIPT.json", "SOURCE_PUBLICATION.json")):
        write_new(OUT / dst, raw[src])
    for stream in ("stdout", "stderr"):
        data = bytes.fromhex(control[stream].pop("bytes_hex"))
        require(identity(data) == {k: control[stream][k] for k in ("bytes", "sha256")}, "original_H_stream_identity")
        write_new(OUT / ("ORIGINAL_H." + stream + ".txt"), data)
    write_new(OUT / "ORIGINAL_H.json", jbytes(control))
    write_new(OUT / "PARTS.json", jbytes({"schema": "ndu.complete-zip-parts.v1",
        "zip_name": "run_v1.zip", **zip_pin, "chunk_bytes": CHUNK, "members": 436,
        "uncompressed_bytes": 7822083, "parts": parts, "reconstructed_bytes_equal": True}))
    write_new(OUT / "MEMBER_IDENTITIES.jsonl", b"".join(
        jbytes({"path": "run_v1/" + n, **v}) for n, v in sorted(expected.items())))
    checks = {"complete_original_inventory": True, "all_436_zip_members_byte_equal": True,
              "all_parts_reconstruct_exact_zip": True, "run_before_after_identical": True,
              "source_and_34_direct_inputs_before_after_identical": True, "python_unchanged": True}
    write_new(OUT / "PACK_RESULT.json", jbytes({"schema": "ndu.hia.model-copy-byte-archive.v1",
        "passed": True, "checks": checks, "original_result": identity(raw["run_v1/RESULT.json"]),
        "original_manifest": identity(raw["run_v1/OUTPUT_MANIFEST.json"]), "original_files": 436,
        "original_bytes": 7822083, "zip": zip_pin, "parts": len(parts), "chunk_bytes": CHUNK,
        "source_files_checked": len(source_pins), "source_pins": source_pins,
        "elapsed_ns_before_pack_result": int((time.monotonic() - START) * 1e9),
        "new_scientific_or_HIA_or_Native_or_model_calls": 0,
        "limits": {"H_seconds": 300, "cooperative_seconds": 290, "memory_bytes": 268435456,
                   "cpu_quota_percent": 100, "output_bytes": MAX_OUTPUT}}))
    readme = """# 已完成 HIA r3 模型副本事务：完整字节归档

本包仅归档已经实际完成的 run_v1；没有重跑事务、模型、HIA、Native 或测试。
原始 436 个普通文件、7,822,083 B 全部在 ZIP 中，保留原相对目录及完整文件内容。
依 PARTS.json 的顺序连接 run_v1.zip.partNNNN，再核完整 ZIP SHA256，得到原 ZIP。
ZIP 固定排序、1980 时间、普通文件模式，deflate level 9；每成员已完整解压并与原件逐字比较。
原 RESULT 与 OUTPUT_MANIFEST 原字节另列，后者含前置 434 文件，另两件为这两个最终元数据文件。
MEMBER_IDENTITIES.jsonl 是完整 436 成员内容身份，不筛除成功、失败、日志、SQLite 或二进制原件。
原 H 1a2a72da831-d253-19ec3 已独立正常 status/read 回读：exit 0、完整持久确认、双 EOF。
原 H stdout 222 B、stderr 173 B 原字节单独保留；后者包含 SyntaxWarning。
上述外层 H 两流不是 run 目录成员，未冒充 436 个 ZIP 成员。run 内 child stderr 为 0 B。
原事务为 64 正向和 64 逆向字调用，另有 2 个正常 fresh 准入 Native 调用；
完整 21 角色、119,864 B 模型副本已恢复。只验证隔离副本事务及字值接口。
没有浮点 continuation 求值、硬件/整批原子 CAS、生产模型采用或全局 NDU 资格结论。
SOURCE_MANIFEST 保留历史 source-only 冻结语义；实际成功以原 RUN_RESULT 和 ORIGINAL_H 为准。
所有原 run 文件及冻结源/34 直接输入在归档前后身份一致；原目录未写入。
完整 ZIP 留在 ROG archive_v1/run_v1.zip；Git 使用固定分片，无需新增大文件例外。
"""
    write_new(OUT / "README_ZH.md", readme.encode("utf-8"))
    items = {n: read_file(OUT / n)[1] for n in paths(OUT)}
    write_new(OUT / "PUBLIC_MANIFEST.json", jbytes({"schema": "ndu.hia.complete-archive-publication.v1",
        "files": items, "payload_files": len(items), "zip_members": 436,
        "original_run_bytes": 7822083, "full_zip_retained": str(zip_path), "zip": zip_pin,
        "public_scope": "Complete original run plus byte-only verification and separately retained original H streams"}))
    public_names = paths(OUT)
    groups, group, lines = [], [], 0
    for n in public_names:
        b = read_file(OUT / n)[0]
        count = 0 if ".zip.part" in n else len(b.splitlines())
        require(count < 500, "single_public_file_line_bound")
        if group and lines + count >= 500:
            groups.append({"files": group, "text_lines": lines})
            group, lines = [], 0
        group.append(n)
        lines += count
    if group:
        groups.append({"files": group, "text_lines": lines})
    write_new(OUT / "PUBLICATION_GROUPS.json", jbytes({"groups": groups,
        "group_file_excludes_itself": True, "full_zip_not_published": True}))
    total = output_bytes()
    guard()
    print(json.dumps({"passed": True, "original_files": 436, "original_bytes": 7822083,
                      "zip_bytes": zip_pin["bytes"], "zip_sha256": zip_pin["sha256"],
                      "parts": len(parts), "archive_output_bytes_before_H_capture": total,
                      "elapsed_ns": int((time.monotonic() - START) * 1e9)}), flush=True)
    guard()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as e:
        failure = {"passed": False, "stage": STAGE, "error_type": type(e).__name__,
                   "error": str(e), "traceback": traceback.format_exc(),
                   "all_partials_retained": True, "no_scientific_or_HIA_execution": True}
        try:
            write_new(HERE / "PACK_FAILURE.json", jbytes(failure))
        except Exception as cleanup:
            failure["failure_write_error"] = repr(cleanup)
        print(json.dumps(failure, ensure_ascii=False), flush=True)
        raise SystemExit(1)
