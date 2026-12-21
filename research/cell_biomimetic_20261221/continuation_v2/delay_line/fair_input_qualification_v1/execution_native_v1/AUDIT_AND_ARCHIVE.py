"""Read-only independent frame audit and complete evidence packaging; no native calls."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import struct
import tarfile
import time

ROOT = Path("/home/qian-qi/hepta-cell-8250-delay-fair-input-v1")
SOURCE = ROOT / "source"
Q = ROOT / "qualification"
E = ROOT / "execution_native_v1"
PREFIX = "research/cell_biomimetic_20261221/continuation_v2/delay_line/fair_input_qualification_v1/execution_native_v1/"
FREEZE = "f8fd32e8f2d300f259e7f03ad1deaf9b0215556130162d60e79e80e42975feed"
PINS = "1791b254698502993fb1b08b51682bb2d3366ecda583f05e846518afce6a2043"
LIB = "aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0"
MAGIC = 0x4845505441444C31


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def meta(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def read(path, expected=None):
    require(path.is_file() and not path.is_symlink(), "regular file: " + str(path))
    raw = path.read_bytes()
    require(expected is None or sha(raw) == expected, "file identity: " + str(path))
    return raw


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def safe_name(name):
    path = PurePosixPath(name)
    require(not path.is_absolute() and str(path) == name and ".." not in path.parts and "\\" not in name,
            "canonical relative member: " + name)
    return name


def frame(slots, revision, head, count):
    return struct.pack("<8Q5i", MAGIC, 5, 7, 1, revision, revision, head, count, *slots)


def main():
    started = time.perf_counter_ns()
    pins = json.loads(read(SOURCE / "INPUT_PINS.json", PINS))
    frozen = json.loads(read(SOURCE / "SOURCE_FREEZE.json", FREEZE))
    for name, pin in frozen["files"].items():
        require(meta(read(SOURCE / safe_name(name))) == pin, "frozen qualification source")
    report = json.loads(read(Q / "QUALIFICATION.json", "7b2b19ad67baddd1ed344ccb2358c7510c8e4e5b17b35c457a282322c3b6a520"))
    execution = json.loads(read(E / "EXECUTION.json", "58febe6f1b5cc42190c63d38e2a7486d045d6e17507873ac03f90db917a6df71"))
    runtime = json.loads(read(E / "RUNTIME_JOB.json", "f644b55ae6c750d9b9b5ca57e859d44105ddb30ee8ab685ad6cc4d2f58859acb"))
    require(report["status"] == execution["status"] == "PASS" and execution["returncode"] == 0
            and execution["wrapper_returncode"] == 0 and execution["attempt"] == 1 and not execution["rerun"], "one successful native attempt")
    require(runtime["status"]["exit_code"] == 0 and runtime["status"]["output_complete"]
            and runtime["status"]["state"] == "succeeded" and not runtime["launch"]["reused"], "durable runtime completion")
    trace = read(Q / "NATIVE_TRACE.jsonl.gz", report["trace_sha256"])
    rows = [json.loads(line) for line in gzip.decompress(trace).splitlines()]
    require(len(rows) == 4096, "exactly 2048 before/after pairs")
    readouts = json.loads(read(Q / "READOUTS.json"))
    call, native_ns, valid, missing = 0, 0, 0, 0
    observed = {}
    for prefix in pins["identity"]["prefixes"]:
        seed, codes = prefix["seed"], prefix["codes"]
        require(len(codes) == 128 and len(readouts[str(seed)]) == 128, "saved unique sequence length")
        slots, state = [0] * 5, frame([0] * 5, 0, 0, 0)
        for index, code in enumerate(codes):
            for op in (1, 2):
                call += 1
                before, after = rows[2 * (call - 1):2 * call]
                label = f"seed-{seed}/event-{index}/" + ("push" if op == 1 else "read-lag4")
                sequence = 2 * index + op
                command = struct.pack("<8QiI", MAGIC, op, 7, 1, sequence - 1, sequence, 1,
                                      0 if op == 1 else 4, code * 8192 if op == 1 else 0, 0)
                require(before["phase"] == "before" and after["phase"] == "after"
                        and before["call"] == after["call"] == call and before["label"] == after["label"] == label,
                        "ordered actual trace pair")
                require(bytes.fromhex(before["source"]) == state and bytes.fromhex(before["workspace"]) == command
                        and bytes.fromhex(before["output"]) == b"\x6d" * 104, "actual input/command/full sentinel")
                if op == 1:
                    slots[index % 5] = code * 8192
                next_state = frame(slots, sequence, (index + 1) % 5, min(index + 1, 5))
                read_valid = int(op == 2 and index >= 4)
                value = codes[index - 4] * 8192 if read_valid else 0
                expected = struct.pack("<QQ", read_valid, int(op == 2)) + next_state + struct.pack("<i", value)
                require(before["expected_status"] == after["status"] == 104
                        and bytes.fromhex(before["expected_output"]) == bytes.fromhex(after["output"]) == expected,
                        "independent complete output bytes")
                require(after["inputs_unchanged"] is True and after["guards"] is True
                        and isinstance(after["native_ns"], int) and after["native_ns"] >= 0, "recorded guards/immutability/time")
                native_ns += after["native_ns"]
                state = next_state
                if op == 2:
                    item = dict(events=index + 1, read_valid=read_valid, epoch=1, value_q24=value,
                                native_read_call=call, input_code=code)
                    require(readouts[str(seed)][index] == item, "saved readout derived from actual output")
                    observed[seed, index + 1] = item
                    valid += read_valid
                    missing += 1 - read_valid
        require(read(Q / f"FINAL_SEED_{seed}.bin") == state, "actual final checkpoint")
    require((call, valid, missing, native_ns) == (2048, 992, 32, report["native_ns"]), "recorded totals")
    captures = json.loads(read(Q / "CAPTURE_CHECKS.json"))
    require(len(captures) == 160, "exact saved label count")
    for target, capture in zip(pins["identity"]["capture_targets"], captures, strict=True):
        item = observed[target["seed"], target["events"]]
        expected_capture = dict(**target, native_read_call=item["native_read_call"], actual_q24=item["value_q24"],
                                source_sha256=pins["identity"]["scientific_files"][target["source"]]["sha256"],
                                matches=True, new_native_calls=0)
        value = struct.unpack("<d", bytes.fromhex(target["label_f64_le_hex"]))[0]
        require(capture == expected_capture and value.as_integer_ratio() == (target["numerator"], target["denominator"])
                and target["numerator"] * (1 << 24) == item["value_q24"] * target["denominator"], "same native output and exact original label")
    audit = dict(schema="hepta.ring-delay.fair-input-independent-frame-audit.v1", status="PASS",
                 native_calls_in_this_audit=0, recorded_native_calls=call, trace_records=len(rows),
                 unique_sequences=8, valid_reads=valid, insufficient_reads=missing, exact_capture_checks=160,
                 full_output_bytes_checked=call * 104, actual_native_ns_sum=native_ns,
                 oracle_or_generator_imported=False, cdll_loaded=False, native_rerun=False,
                 method="direct struct layout, event-index ring slots, original pinned input codes; full raw pair comparison")
    save(E / "INDEPENDENT_FRAME_AUDIT.json", encoded(audit))

    contents, origins = {}, {}
    def add(name, path, pin=None):
        name = safe_name(name)
        require(name not in contents, "unique evidence member")
        data = read(path)
        if pin is not None:
            require(meta(data) == {key: pin[key] for key in ("bytes", "sha256")}, "original evidence identity")
        contents[name], origins[name] = data, str(path)
    for directory, prefix in ((SOURCE, "source"), (Q, "qualification"), (E, "execution")):
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                add(prefix + "/" + path.relative_to(directory).as_posix(), path)
    for name in ("PREPARATION_RESULT.json", "prepare.stdout", "prepare.stderr", "PREPARE_ONLY.py"):
        add("preparation/" + name, ROOT / name)
    add("operations/AUDIT_AND_ARCHIVE.py", Path(__file__))
    locations = {key: Path(value) for key, value in pins["locations"].items()}
    roots = dict(science=locations["fair_run"] / "source", recovery=locations["recovery_products"], native=locations["native_run"])
    for name, pin in pins["identity"]["source_refs"].items():
        kind, relative = name.split("/", 1)
        add("origin/" + name, roots[kind] / safe_name(relative), pin)
    for name, pin in pins["identity"]["scientific_files"].items():
        add("origin/raw/" + name, locations["fair_run"] / "evidence_v1" / safe_name(name), pin)
    for prefix in pins["identity"]["prefixes"]:
        require(contents["qualification/input_snapshot/" + prefix["source"]] == contents["origin/raw/" + prefix["source"]], "full original NPZ snapshot bytes")
    require(sha(contents["origin/native/build/libcell_ring_delay_q24.so"]) == LIB, "same originally compiled library")
    manifest = dict(schema="hepta.ring-delay.fair-input-evidence-manifest.v1", native_job="1a2998279ca-d253-48b7",
                    native_calls_recorded=2048, new_native_calls_in_packaging=0, source_freeze_sha256=FREEZE,
                    input_pins_sha256=PINS, all_200_original_scientific_files_embedded=True,
                    files={name: dict(**meta(raw), source=origins[name]) for name, raw in sorted(contents.items())})
    manifest_raw = encoded(manifest)
    save(ROOT / "ARTIFACT_MANIFEST.json", manifest_raw)
    contents["ARTIFACT_MANIFEST.json"] = manifest_raw
    archive = ROOT / "EVIDENCE.tar.xz"
    with archive.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:xz", preset=6) as bundle:
        for name, data in sorted(contents.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            bundle.addfile(info, io.BytesIO(data))
    with tarfile.open(archive, "r:xz") as bundle:
        members = bundle.getmembers()
        require(len(members) == len(contents) and {m.name for m in members} == set(contents), "archive exact member set")
        for member in members:
            require(member.isfile() and safe_name(member.name) == member.name, "plain archive member")
            actual = bundle.extractfile(member).read()
            require(actual == contents[member.name], "all archived bytes read back")
    archive_raw = read(archive)
    parts = []
    for index, offset in enumerate(range(0, len(archive_raw), 491520)):
        raw = archive_raw[offset:offset + 491520]
        name = f"EVIDENCE.tar.xz.part{index:03d}"
        save(ROOT / "archive_parts" / name, raw)
        parts.append(dict(name=name, offset=offset, **meta(raw)))
    joined = b"".join(read(ROOT / "archive_parts" / part["name"], part["sha256"]) for part in parts)
    require(joined == archive_raw, "all read-back parts reconstruct archive")
    validation = dict(schema="hepta.ring-delay.fair-input-archive-validation.v1", status="PASS", native_calls=0,
                      archive=meta(archive_raw), members=len(contents), original_scientific_files=200,
                      original_scientific_bytes=sum(pin["bytes"] for pin in pins["identity"]["scientific_files"].values()),
                      trace_records=4096, artifact_manifest_sha256=sha(manifest_raw), all_member_bytes_verified=True,
                      all_parts_rejoined=True, source_freeze_sha256=FREEZE, input_pins_sha256=PINS, library_sha256=LIB)
    save(ROOT / "ARCHIVE_VALIDATION.json", encoded(validation))
    catalog = dict(schema="hepta.ring-delay.fair-input-archive-catalog.v1", archive_path=str(archive),
                   archive=meta(archive_raw), parts=parts, reconstruction="concatenate parts in numeric order; verify archive SHA before reading",
                   includes="all 200 original scientific files; eight qualification NPZ snapshots; full raw frames; six frozen new sources; original native sources/object/library/build receipts; original study source and recovery identities; native process/logs")
    save(ROOT / "ARCHIVE_CATALOG.json", encoded(catalog))
    summary = """# 原 fair 输入的 ring delay 原生资格\n\n单次运行 PASS：8 条唯一 seed 首序列，1,024 PUSH + 1,024 READ，RESET 为 0。992 次有效读出逐项精确，32 次历史不足正确；160 个原 family/capture 标签复用相同 native readout，未增加调用。8 是统计单位，4 个 family 共享输入、5 个 capture 共享前缀。\n\n进程为 1a2998279ca-d253-48b7，原冻结源码未改，native returncode 和 wrapper returncode 均为 0。完整帧的另一次只读审计也通过：4,096 条 before/after 记录、全部 212,992 个 output 字节，未载入原库、未导入原 oracle/generator、native_calls=0。\n\n实际 f0 累计 2,795,273 ns；含读入、oracle、guard、trace 的循环为 103,453,189 ns；整个资格进程计时为 469,706,281 ns，进程峰值 RSS 49,770,496 B。CPU 时间可包含进程内多线程；这些成本没有配对基线，不构成 HIA 速度优势。\n\nEVIDENCE.tar.xz 的有序分片完整保存全部 200 个实际科学文件、8 份输入快照、完整原始帧、最终 checkpoint、冻结脚本、原 .so/object/build receipt、原科学源及恢复记录、父子进程与 stdout/stderr。ARTIFACT_MANIFEST.json 逐文件列出来源/字节数/SHA。ARCHIVE_VALIDATION.json 记录全部成员读回与分片重组核验，新增 native 调用为 0。\n\nPUSH 后 lag0 是当前事件，lag4 对应原左极限目标 u[n−5]。原 MEM family 的 RESET 没有传给 delay ring。本结果只闭合原 8 条保存序列首行的有限 delay4 数值需求；未重新拟合 readout，未比较同容量全任务优势，未完成 durable owner/生产 adoption，未证明 RSI。\n"""
    save(ROOT / "README_ZH.md", summary.encode())
    publish = ROOT / "publication_payload"
    require(not publish.exists(), "new publication directory")
    selected = {"README_ZH.md": ROOT / "README_ZH.md", "ARTIFACT_MANIFEST.json": ROOT / "ARTIFACT_MANIFEST.json",
                "ARCHIVE_VALIDATION.json": ROOT / "ARCHIVE_VALIDATION.json", "ARCHIVE_CATALOG.json": ROOT / "ARCHIVE_CATALOG.json",
                "QUALIFICATION.json": Q / "QUALIFICATION.json", "RUN_INPUT.json": Q / "RUN_INPUT.json",
                "AUDIT_AND_ARCHIVE.py": Path(__file__)}
    for name in ("RUN_FROZEN.py", "RUNTIME_JOB.json", "EXECUTION.json", "STARTED.json", "CHILD_STARTED.json",
                 "INDEPENDENT_FRAME_AUDIT.json", "qualification.stdout", "qualification.stderr"):
        selected[name] = E / name
    selected.update({part["name"]: ROOT / "archive_parts" / part["name"] for part in parts})
    publication = {}
    for name, path in sorted(selected.items()):
        data = read(path)
        require(len(data) < 500 * 1024, "publication member below 500 KiB")
        relative = PREFIX + name
        save(publish / relative, data)
        require(read(publish / relative) == data, "publication bytes read back")
        publication[relative] = meta(data)
    output = dict(schema="hepta.ring-delay.fair-input-publication-manifest.v1", status="READY_FOR_ROOT",
                  source_directory=str(publish), files=publication, archive=meta(archive_raw), native_calls=0,
                  native_job="1a2998279ca-d253-48b7", publication_pid=os.getpid(), wall_ns=time.perf_counter_ns() - started,
                  science_executed_here=False, files_count=len(publication), total_bytes=sum(p["bytes"] for p in publication.values()))
    final_raw = encoded(output)
    save(ROOT / "FAIR_INPUT_PUBLICATION_MANIFEST.json", final_raw)
    print(json.dumps(dict(status="READY_FOR_ROOT", native_calls=0, members=len(contents), archive=meta(archive_raw),
                         parts=len(parts), publication_files=len(publication), manifest=meta(final_raw),
                         independent_frame_audit=audit, archive_validation=validation), sort_keys=True))


if __name__ == "__main__":
    main()
