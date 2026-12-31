#!/usr/bin/env python3
"""Both calendar exports: complete Rust replies, guarded calls and full binary replay."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
from pathlib import Path
import resource
import stat
import struct
import sys
import threading

if sys.flags.optimize:
    raise RuntimeError("HIA qualification requires Python assertions; run without -O or PYTHONOPTIMIZE")

from test_automation_interval_math_abi import Guard

INVALID = (1 << 32) - 1
SHORT = INVALID - 1
U64_MAX = (1 << 64) - 1
REQUEST_BYTES = 80
MAX_REPLY_BYTES = 96
CASES = 858205
LOW = -8_334_601_228_800
HIGH = 8_210_266_876_799
CATEGORIES = {"original-rust": 1, "short-output": 2, "exact-output": 3,
              "unaligned-output-tail": 4, "maximum-output": 5,
              "malformed-before-capacity": 6, "invalid-source-extent": 7,
              "invalid-workspace-extent": 8, "invalid-output-extent": 9,
              "concurrent": 10, "truncated-source": 11, "trailing-source": 12,
              "nonempty-workspace": 13}
RECORD = struct.Struct("<17Q")
INDEX = struct.Struct("<QQ")
DATA_MAGIC = b"HTCALB01"
INDEX_MAGIC = b"HTCALI01"


def identity(path):
    path = Path(path)
    before = path.lstat()
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1, str(path)
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(1048576):
            size += len(block)
            digest.update(block)
    after = path.lstat()
    stable = lambda row: (row.st_dev, row.st_ino, row.st_mode, row.st_nlink, row.st_uid, row.st_gid, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    assert stable(before) == stable(after) and size == after.st_size, str(path)
    return dict(path=str(path), bytes=size, sha256=digest.hexdigest())


class Journal:
    """Complete records plus every offset/length; split below unchanged RLIMIT_FSIZE."""
    def __init__(self, root, name, kind):
        self.root, self.name, self.kind = root, name, kind
        soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        self.limits = [soft, hard]
        self.bound = min(64 * 1024 * 1024, soft) if soft != resource.RLIM_INFINITY else 64 * 1024 * 1024
        assert self.bound >= 2 * 1048576 + 4096, "original FSIZE cannot retain one complete largest probe"
        self.parts, self.files = [], []
        self.count = 0
        self.active = None
        self.closed = False
        self.lock = threading.Lock()

    def start_part(self):
        number = len(self.parts)
        paths = [self.root / f"{self.name}.{number:04d}.{suffix}" for suffix in ("bin", "index.bin")]
        files = [path.open("xb") for path in paths]
        files[0].write(DATA_MAGIC)
        files[1].write(INDEX_MAGIC)
        self.active = dict(number=number, first_record=self.count, count=0,
                           paths=paths, streams=files, sizes=[8, 8],
                           hashes=[hashlib.sha256(DATA_MAGIC), hashlib.sha256(INDEX_MAGIC)])
        self.parts.append(self.active)

    def close_part(self):
        if self.active is not None:
            for stream in self.active["streams"]:
                stream.flush()
                stream.close()
            self.active = None

    def append(self, data):
        assert not self.closed and type(data) is bytes
        assert len(data) + 8 <= self.bound
        with self.lock:
            if (self.active is None or self.active["sizes"][0] + len(data) > self.bound
                    or self.active["sizes"][1] + INDEX.size > self.bound):
                self.close_part()
                self.start_part()
            part = self.active
            ordinal = self.count
            offset = part["sizes"][0]
            index = INDEX.pack(offset, len(data))
            for i, blob in enumerate((data, index)):
                part["streams"][i].write(blob)
                part["hashes"][i].update(blob)
                part["sizes"][i] += len(blob)
            part["count"] += 1
            self.count += 1
            return ordinal

    def seal(self):
        self.close_part()
        self.closed = True
        rows = []
        for part in self.parts:
            identities = [identity(path) for path in part["paths"]]
            for i, row in enumerate(identities):
                assert row["bytes"] == part["sizes"][i] <= self.bound
                assert row["sha256"] == part["hashes"][i].hexdigest()
            rows.append(dict(part=part["number"], first_record=part["first_record"],
                             records=part["count"], data=identities[0], index=identities[1]))
        manifest = self.root / (self.name + ".json")
        value = dict(schema="codex.hia.timestamp-calendar-binary-journal.v1",
                     kind=self.kind, records=self.count, parts=rows,
                     all_record_bytes_retained=True, complete_offset_index=True,
                     original_fsize_limits=self.limits, part_limit_bytes=self.bound,
                     data_magic=DATA_MAGIC.decode(), index_magic=INDEX_MAGIC.decode(),
                     index_encoding="little-endian u64 byte offset, u64 complete record length")
        manifest.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
        self.files = [row[key] for row in rows for key in ("data", "index")]
        self.manifest = identity(manifest)
        self.saved = value
        return value

    def records(self):
        assert self.closed
        total = 0
        for part in self.parts:
            with part["paths"][0].open("rb") as data, part["paths"][1].open("rb") as index:
                assert data.read(8) == DATA_MAGIC and index.read(8) == INDEX_MAGIC
                offset = 8
                for _ in range(part["count"]):
                    row = index.read(INDEX.size)
                    assert len(row) == INDEX.size
                    start, length = INDEX.unpack(row)
                    assert start == offset
                    raw = data.read(length)
                    assert len(raw) == length
                    yield total, raw
                    total += 1
                    offset += length
                assert data.read(1) == index.read(1) == b""
                assert offset == part["sizes"][0]
        assert total == self.count

    def recheck(self):
        assert self.closed and identity(self.manifest["path"]) == self.manifest
        assert json.loads(Path(self.manifest["path"]).read_bytes()) == self.saved
        for row in self.files:
            assert identity(row["path"]) == row
        return True


SAMPLE_KEYS = {
 (-262143,1,1,0,0,0),(262142,12,31,23,59,59),(1970,1,1,0,0,0),
 (0,2,29,0,0,0),(-400,2,29,0,0,0),(-100,2,29,0,0,0),
 (2000,2,29,23,59,59),(1900,2,29,0,0,0),(2100,2,29,0,0,0),
 (-262144,1,1,0,0,0),(262143,1,1,0,0,0),
 (-(1<<31),1,1,0,0,0),((1<<31)-1,1,1,0,0,0),
 (2000,0,1,0,0,0),(2000,1,0,0,0,0),(2000,13,1,0,0,0),
 (2000,12,32,0,0,0),(2000,2,29,23,59,60),(2000,2,29,24,0,0),
 (2000,2,29,0,60,0),(2000,2,29,255,256,(1<<32)-1)}

def frame_bytes(values):
    assert len(values) == 6
    return struct.pack("<10Q", 1, 1, values[0] & U64_MAX, *values[1:], 0, 0)


class Reference:
    def __init__(self, inputs, original):
        self.inputs, self.original = inputs, original
        self.representatives = {}
        accepted = refused = 0
        for index, raw, code, reply in self.records():
            words = struct.unpack("<12Q", reply)
            accepted += words[8]
            refused += 1 - words[8]
            request = struct.unpack("<10Q", raw)
            year = request[2] if request[2] < 1 << 63 else request[2] - (1 << 64)
            key = (year, *request[3:8])
            if key in SAMPLE_KEYS:
                self.representatives.setdefault(key, (raw, code, reply))
        assert (accepted, refused) == (422452, 435753)
        assert set(self.representatives) == SAMPLE_KEYS and len(SAMPLE_KEYS) == 21
        assert {struct.unpack("<12Q", row[2])[8] for row in self.representatives.values()} == {0, 1}
        ordered = [self.representatives[key] for key in sorted(SAMPLE_KEYS)]
        self.concurrent = {index: ordered[index % len(ordered)] for index in range(256)}
        self.counts = dict(accepted=accepted, refused=refused)

    def records(self):
        count = 0
        with self.inputs.open("r", encoding="ascii") as inputs, self.original.open("rb") as answers:
            for index, line in enumerate(inputs):
                parts = tuple(map(int, line.rstrip("\n").split("\t")))
                assert len(parts) == 6 and -(1 << 31) <= parts[0] < (1 << 31)
                assert all(0 <= value < (1 << 32) for value in parts[1:])
                source = frame_bytes(parts)
                reply = answers.read(96)
                assert len(reply) == 96
                words = struct.unpack("<12Q", reply)
                assert words[:8] == (1, 1, parts[0] & U64_MAX, *parts[1:])
                assert words[8] in (0, 1) and words[10:] == (0, 0)
                if words[8] == 0:
                    assert words[9] == 0
                else:
                    seconds = words[9] if words[9] < 1 << 63 else words[9] - (1 << 64)
                    assert LOW <= seconds <= HIGH
                yield index, source, 96, reply
                count += 1
            assert answers.read(1) == b""
        assert count == CASES


def malformed_frames():
    base = list(struct.unpack("<10Q", frame_bytes((2000, 2, 29, 23, 59, 59))))
    mutations = {0: [0, 2, U64_MAX], 1: [0, 2, U64_MAX],
                 2: [1 << 31, (1 << 32) - 1, 1 << 63, (-(1 << 31) - 1) & U64_MAX],
                 8: [1, U64_MAX], 9: [1, U64_MAX]}
    for index in range(3, 8):
        mutations[index] = [1 << 32, U64_MAX]
    for index, values in mutations.items():
        for value in values:
            changed = list(base)
            changed[index] = value
            yield struct.pack("<10Q", *changed)


def plan(reference):
    """Preserve all original diagnostic cases, plus actual short/trailing frames/workspace."""
    for index, raw, code, reply in reference.records():
        yield (1, index, raw, code, reply, 128, b"", None, 0)
    representatives = [reference.representatives[key] for key in sorted(SAMPLE_KEYS)]
    for number, (raw, code, reply) in enumerate(representatives):
        for capacity in range(96):
            yield (2, number, raw, SHORT, b"", capacity, b"", None, 0)
        yield (3, number, raw, code, reply, 96, b"", None, 0)
        yield (4, number, raw, code, reply, 113, b"", None, 1)
    for number, key in enumerate(((2000, 2, 29, 23, 59, 59), (2000, 2, 29, 23, 59, 60))):
        raw, code, reply = reference.representatives[key]
        yield (5, number, raw, code, reply, 1048576, b"", None, 0)
    for number, raw in enumerate(malformed_frames()):
        for capacity in (0, 128):
            yield (6, number, raw, INVALID, b"", capacity, b"", None, 0)
    raw, code, reply = representatives[0]
    for extent in (*range(80), 81, 82, 1048576, 1 << 63, U64_MAX):
        for capacity in (0, 128):
            yield (7, extent, raw, INVALID, b"", capacity, b"", (extent, capacity, 0), 0)
    for extent in (1, 8, 1048576, 1 << 63, U64_MAX):
        for capacity in (0, 128):
            yield (8, extent, raw, INVALID, b"", capacity, b"", (80, capacity, extent), 0)
    for extent in (1048577, 1 << 63, U64_MAX):
        yield (9, extent, raw, INVALID, b"", 128, b"", (80, extent, 0), 0)
    for end in range(80):
        for capacity in (0, 128):
            yield (11, end, raw[:end], INVALID, b"", capacity, b"", None, 0)
    for number, suffix in enumerate((b"\0", b"tail", b"\0" * 8)):
        for capacity in (0, 128):
            yield (12, number, raw + suffix, INVALID, b"", capacity, b"", None, 0)
    for size in (1, 8, 33):
        for capacity in (0, 128):
            yield (13, size, raw, INVALID, b"", capacity, b"W" * size, None, 0)


def concurrent_plan(reference, index):
    raw, code, reply = reference.concurrent[index]
    return (10, index, raw, code, reply, 128, b"", None, index % 4)


def shifted_guard(data, alignment):
    assert alignment in (0, 1, 2, 3)
    padding = b"\xa5" * ((alignment - 1) % 8)
    guard = Guard(padding + data)
    pointer = ctypes.c_void_p(guard.pointer.value + len(padding))
    assert pointer.value % 8 == alignment
    return guard, pointer, padding

class ObservedExport:
    def __init__(self, path, symbol, journal):
        self.library = ctypes.CDLL(str(path))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.symbol, self.journal = symbol, journal
        self.lock = threading.Lock()
        self.attempted, self.verified = Counter(), Counter()

    def call(self, item, frame_id):
        category, case, raw, expected, reply, capacity, workspace, declared, alignment = item
        source, source_pointer, padding = shifted_guard(raw, alignment)
        output, output_pointer, output_padding = shifted_guard(b"\x6d" * capacity, alignment)
        scratch, work_pointer, work_padding = shifted_guard(workspace, alignment)
        assert padding == output_padding == work_padding
        lengths = (len(raw), capacity, len(workspace)) if declared is None else declared
        assert len(lengths) == 3 and all(type(value) is int and 0 <= value <= U64_MAX for value in lengths)
        with self.lock:
            self.attempted[category] += 1
        code = self.function(source_pointer, lengths[0], output_pointer, lengths[1],
                             work_pointer, lengths[2])
        offset = 33 + len(padding)
        body = bytes(output.raw)[offset:offset + capacity]
        source_after = bytes(source.raw)[offset:offset + len(raw)]
        work_after = bytes(scratch.raw)[offset:offset + len(workspace)]
        header = RECORD.pack(
            1, category, case, frame_id, len(raw), capacity, len(workspace),
            *lengths, code, expected, len(body), len(reply), len(source_after), len(work_after), alignment)
        self.journal.append(header + workspace + body + reply + source_after + work_after)
        assert code == expected, (self.symbol, category, case, code, expected)
        source.verify(padding + raw)
        scratch.verify(padding + workspace)
        if expected in (INVALID, SHORT):
            assert reply == b""
            output.verify(output.data)
        else:
            assert expected == len(reply) == 96 <= capacity
            output.verify(padding + reply + b"\x6d" * (capacity - len(reply)))
        with self.lock:
            self.verified[category] += 1


def admit_record(record, item, frame_id):
    category, case, raw, expected, reply, capacity, workspace, declared, alignment = item
    lengths = (len(raw), capacity, len(workspace)) if declared is None else declared
    assert len(record) >= RECORD.size
    words = RECORD.unpack(record[:RECORD.size])
    wanted = (1, category, case, frame_id, len(raw), capacity, len(workspace),
              *lengths, expected, expected, capacity, len(reply), len(raw), len(workspace), alignment)
    assert words == wanted, (category, case, words, wanted)
    actual_body = (reply + b"\x6d" * (capacity - len(reply))) if expected not in (INVALID, SHORT) else b"\x6d" * capacity
    assert record[RECORD.size:] == workspace + actual_body + reply + raw + workspace, (category, case)


def run(directory, inputs, original, output_path):
    output_path = Path(output_path).resolve()
    assert output_path.parent.is_dir() and not output_path.exists()
    root = output_path.with_name(output_path.stem + "-binary-evidence")
    root.mkdir(mode=0o700)
    probes, journals, held = [], [], {}
    frames = None
    failure = None
    report = dict(schema="codex.hia.timestamp-calendar-raw.v1", passed=False,
                  semantic_reference="Every complete unchanged original Rust Timestamp::from_ymd_hms response, including canonical None; Python encodes frames and compares actual Rust answers without calculating dates.",
                  original_rust_calendar_cases=0, symbols=[], native_calls=0,
                  skipped=0, retries=0, owner_qualification_claimed=False,
                  transcript_record_words=[
                      "version", "category", "case", "frame_index", "actual_source_bytes",
                      "actual_output_bytes", "actual_workspace_bytes",
                      "declared_source_bytes", "declared_output_bytes", "declared_workspace_bytes",
                      "actual_return", "expected_return", "actual_output_body_bytes",
                      "expected_reply_bytes", "actual_source_after_bytes",
                      "actual_workspace_after_bytes", "pointer_alignment"],
                  transcript_record_tail="workspace-before || full actual output || expected Rust reply || source-after || workspace-after",
                  transcript_categories=CATEGORIES,
                  record_encoding="17 little-endian u64 words followed by exact-length byte fields")
    try:
        for path in (inputs, original, Path(__file__).resolve(),
                     Path(sys.modules[Guard.__module__].__file__).resolve(),
                     directory / "timestamp_calendar.so",
                     directory / "libcodex_hia_timestamp_calendar.so"):
            row = identity(path)
            assert row["path"] not in held
            held[row["path"]] = row
        report["inputs"] = dict(held)
        reference = Reference(inputs, original)
        report["original_rust_calendar_cases"] = CASES
        report["original_result_counts"] = reference.counts
        report["calendar_representatives"] = len(reference.representatives)
        report["business_none_is_a_successful_96_byte_reply"] = True
        report["representative_keys"] = [list(key) for key in sorted(reference.representatives)]
        report["malformed_source_cases"] = sum(1 for _ in malformed_frames())
        frames = Journal(root, "complete-source-frames", "complete source bytes, indexed by call frame id")
        journals.append(frames)
        for name, symbol in (("timestamp_calendar.so", "f0"),
                             ("libcodex_hia_timestamp_calendar.so", "codex_hia_timestamp_calendar")):
            journal = Journal(root, "calls-" + symbol, "all actual calls for " + symbol)
            journals.append(journal)
            probes.append(ObservedExport(directory / name, symbol, journal))
        expected_counts = Counter()
        prefix_count = 0
        for item in plan(reference):
            frame_id = frames.append(item[2])
            assert frame_id == prefix_count
            for probe in probes:
                probe.call(item, frame_id)
            expected_counts[item[0]] += 1
            prefix_count += 1
        for index in range(256):
            item = concurrent_plan(reference, index)
            assert frames.append(item[2]) == prefix_count + index

        def concurrent(index):
            item = concurrent_plan(reference, index)
            for probe in probes:
                probe.call(item, prefix_count + index)

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(concurrent, range(256)))
        expected_counts[CATEGORIES["concurrent"]] = 256
        report["concurrent_workers"] = 8
        report["concurrent_calls_per_symbol"] = 256
        report["out_of_range_extents_used_only_small_live_guarded_allocations"] = True
        expected_formula = {
            1: CASES, 2: 21 * 96, 3: 21, 4: 21, 5: 2, 6: 24 * 2,
            7: 85 * 2, 8: 5 * 2, 9: 3, 10: 256, 11: 80 * 2,
            12: 3 * 2, 13: 3 * 2,
        }
        assert sum(expected_formula.values()) == 860924
        report["original_diagnostic_calls_per_symbol_retained"] = 860752
        report["additional_physical_buffer_cases_per_symbol"] = 172
        report["concurrent_pointer_alignments"] = [0, 1, 2, 3]
        assert dict(expected_counts) == expected_formula
        report["expected_verified_per_symbol"] = {str(k): v for k, v in expected_counts.items()}
        for journal in journals:
            journal.seal()

        saved_frames = iter(frames.records())
        frame_count = 0
        for item in plan(reference):
            ordinal, raw = next(saved_frames)
            assert ordinal == frame_count and raw == item[2]
            frame_count += 1
        assert frame_count == prefix_count
        for index in range(256):
            ordinal, raw = next(saved_frames)
            assert ordinal == prefix_count + index and raw == concurrent_plan(reference, index)[2]
            frame_count += 1
        assert next(saved_frames, None) is None and frame_count == frames.count

        replays = {}
        for probe in probes:
            records = iter(probe.journal.records())
            ordinal = 0
            for item in plan(reference):
                index, raw = next(records)
                assert index == ordinal
                admit_record(raw, item, ordinal)
                ordinal += 1
            assert ordinal == prefix_count
            seen = set()
            for index, raw in records:
                assert index == ordinal and len(raw) >= RECORD.size
                words = RECORD.unpack(raw[:RECORD.size])
                case = words[2]
                assert words[1] == CATEGORIES["concurrent"] and case in range(256) and case not in seen
                admit_record(raw, concurrent_plan(reference, case), prefix_count + case)
                seen.add(case)
                ordinal += 1
            assert seen == set(range(256))
            assert ordinal == probe.journal.count == sum(expected_counts.values())
            assert probe.attempted == probe.verified == expected_counts
            replays[probe.symbol] = dict(records=ordinal, all_records_equal=True,
                                        complete_original_rust_answers_reloaded=True,
                                        concurrent_ids_complete=True)
        report["full_record_replays"] = replays
        report["complete_frame_replay"] = dict(records=frame_count, all_bytes_equal=True)
        report["passed"] = True
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")

    finally:
        final_errors = []
        for journal in journals:
            try:
                if not journal.closed:
                    journal.seal()
                journal.recheck()
            except BaseException as error:
                final_errors.append(f"journal {journal.name}: {type(error).__name__}: {error}")
        for probe in probes:
            try:
                row = dict(symbol=probe.symbol,
                           attempted={str(k): v for k, v in probe.attempted.items()},
                           verified={str(k): v for k, v in probe.verified.items()},
                           transcript=probe.journal.manifest,
                           transcript_files=probe.journal.files,
                           records=probe.journal.count)
                report["symbols"].append(row)
                assert row["attempted"] == row["verified"], row
            except BaseException as error:
                final_errors.append(f"symbol {probe.symbol}: {type(error).__name__}: {error}")
        try:
            report["all_transcripts"] = [p.journal.manifest for p in probes]
            report["native_calls"] = sum(sum(p.verified.values()) for p in probes)
            report["native_attempts_observed"] = sum(sum(p.attempted.values()) for p in probes)
            if frames is not None and frames.closed:
                report["source_evidence"] = dict(
                    manifest=frames.manifest, files=frames.files, frame_records=frames.count,
                    complete_frames_retained=True, complete_offset_index=True,
                    complete_frame_inventory_unchanged=frames.recheck(),
                    full_frame_replay=report.get("complete_frame_replay"))
            files = [row for j in journals for row in [j.manifest, *j.files]]
            assert len({row["path"] for row in files}) == len(files)
            assert {str(path) for path in root.iterdir()} == {row["path"] for row in files}
            for row in files:
                assert identity(row["path"]) == row
            report["all_binary_evidence_files"] = files
            report["binary_evidence_bytes"] = sum(row["bytes"] for row in files)
        except BaseException as error:
            final_errors.append(f"final inputs: {type(error).__name__}: {error}")
        input_errors = []
        for path, expected in held.items():
            try:
                assert identity(path) == expected, path
            except BaseException as error:
                input_errors.append(f"{path}: {type(error).__name__}: {error}")
        report["input_recheck_failures"] = input_errors
        report["inputs_unchanged"] = not input_errors
        final_errors.extend(input_errors)
        if final_errors:
            report["passed"] = False
            report["finally_errors"] = final_errors
            failure = failure or AssertionError(final_errors)
        with output_path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if failure is not None:
        raise failure
    assert report["passed"]
    return report


if __name__ == "__main__":
    assert len(sys.argv) == 5
    report = run(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve(strict=True),
                 Path(sys.argv[3]).resolve(strict=True), Path(sys.argv[4]))
    print(json.dumps(dict(passed=report["passed"], native_calls=report["native_calls"],
                          original_rust_calendar_cases=report["original_rust_calendar_cases"],
                          source_evidence_manifest=report["source_evidence"]["manifest"])))
