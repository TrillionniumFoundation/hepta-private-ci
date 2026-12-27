"""Bounded I/O, fixed cases and observed runtime identities for K256 native readout."""
import hashlib
import json
import os
import stat
import sys
import time
import warnings

ROOT = "/home/qian/.cache/ndu-hia-k256-native-readout-282018-v1"
SOURCE = ROOT + "/source_v1"
INPUT = ROOT + "/inputs_v1"
RUN = ROOT + "/run_v1"
PYTHON = "/home/qian/hepta-hia-release-321daf28-6d5c/venv/bin/python"
PARENT_PINS = json.loads(r'''{"ORIGINAL_CORE.json":{"bytes":12706,"metadata":["2053","4120596","33152","1000","1000","1","12706","1798376524758849841","1798376524758849841"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/transport_v1/ORIGINAL_CORE.json","sha256":"030bae1685ddd0bc51ae90938cea47f417d1fba797d632bf50ec90f7495dd5c3"},"ORIGINAL_FINAL.elf":{"bytes":13712,"metadata":["2053","4120597","33152","1000","1000","1","13712","1798376524758849841","1798376524758849841"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/transport_v1/ORIGINAL_FINAL.elf","sha256":"907ac8c2e1d7fbd1faf169814cf6e87ffcab82344374e8b8ef14a7285727a2dc"},"ORIGINAL_OBJECT.o":{"bytes":2040,"metadata":["2053","4120598","33152","1000","1000","1","2040","1798376524759849834","1798376524759849834"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/transport_v1/ORIGINAL_OBJECT.o","sha256":"051dd27c3f86ace5781fd8f27e9ef114f557ff37fea80a628cf8603fab323c13"},"hepta/__init__.py":{"bytes":93,"metadata":["2053","4907227","33152","1000","1000","1","93","1798392917608935598","1798392917608935598"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/source_split_carry_v1/hepta/__init__.py","sha256":"43cd8172431b605cf0dde08fded7f88fce808aab7018b2b0158334c114ff7fec"},"hepta/elf_shared_abi.py":{"bytes":11420,"metadata":["2053","4907228","33152","1000","1000","1","11420","1798392917609935587","1798392917609935587"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/source_split_carry_v1/hepta/elf_shared_abi.py","sha256":"f9afbaa95a3aa5a9163546da42b601d3ac98648d8da68e6122008e381177ed02"},"hepta/hia_safe_core_elf.py":{"bytes":23510,"metadata":["2053","4907265","33152","1000","1000","1","23510","1798392917636935300","1798392917636935300"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/source_split_carry_v1/hepta/hia_safe_core_elf.py","sha256":"f3388eb091a0d8bc15caac3eed450d4aa57dc787c04dae6d0119662124b5f257"},"python":{"bytes":8020928,"metadata":["2053","3276879","33261","1000","1000","1","8020928","1796027119089557751","1796027119116557769"],"path":"/home/qian/hepta-hia-release-321daf28-6d5c/venv/bin/python","sha256":"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"},"pyvenv.cfg":{"bytes":195,"metadata":["2053","3332395","33152","1000","1000","1","195","1794304688423270139","1794304688423270139"],"path":"/home/qian/hepta-hia-release-321daf28-6d5c/venv/pyvenv.cfg","sha256":"15b2f58eef91ff5e364548385ab8d7c7e0e756e7a3ca02eab477ca9f8e7c1105"},"proof/ARTIFACT_RESULT.json":{"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/artifact_split_carry_run_v1/ARTIFACT_RESULT.json","bytes":184400,"sha256":"12732f6e11010277a9ea8fbad244735a743e739d91d11e1b8b934a698171adfc"},"proof/BOOTSTRAP_RESULT.json":{"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/artifact_split_carry_run_v1/BOOTSTRAP_RESULT.json","bytes":67905,"sha256":"0ce93bf8629c33770f367494f3da258488e51807a6eb4985e24cdeb4a62a744f"},"proof/OUTPUT_MANIFEST.json":{"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/artifact_split_carry_run_v1/OUTPUT_MANIFEST.json","bytes":64085,"sha256":"9f05cef0e6d186043580db301487ae58fbe67839d9b9757f6040b090c3668c97"}}''')
IMAGE_BINDING = json.loads(r'''{"dynamic_binding":"NOW","entry_offset":1191,"entry_symbol":"k256_j","external_semantics":"libc abort is nonreturning","final_image_sha256":"907ac8c2e1d7fbd1faf169814cf6e87ffcab82344374e8b8ef14a7285727a2dc","linked_text_file_offset":4128,"linked_text_sha256":"f7a38f7ea66d933748ba0984a325fb550253af12039b20c80cb621eea6793ff4","linked_text_vaddr":4128,"object_sha256":"051dd27c3f86ace5781fd8f27e9ef114f557ff37fea80a628cf8603fab323c13","relocations":[{"addend":-4,"displacement":-1205,"linked_target":4112,"offset":1185,"symbol":"abort","type":4},{"addend":-4,"displacement":-1249,"linked_target":4128,"offset":1245,"symbol":"__hia_native_fn_0","type":4}]}''')
FIXTURE_PIN = {"bytes": 552838, "sha256": "0a957ce9220a4b69a9a98fb6f4e37505fe4c25d1389a043753ea0d63737646ba"}
Q, CAP, CUT, DEN = 1 << 24, 1 << 28, 134209536, 1 << 17
U64, JMAX = (1 << 64) - 1, 962190118400
READ_BYTES = 0
READ_CAP = 128 << 20
WRITE_BYTES = 0
WRITE_CAP = 92 << 20
RUNTIME_CAP = 48 << 20


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def guard(deadline):
    need(time.monotonic() < deadline, "absolute_work_deadline")


def metadata(s):
    return [str(x) for x in (s.st_dev, s.st_ino, s.st_mode, s.st_uid,
                            s.st_gid, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)]


def digest(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result


def decode(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=no_duplicates)


def open_regular(path, flags=os.O_RDONLY, mode=0o600, single_link=True):
    need(path.startswith("/") and os.path.normpath(path) == path, "absolute_normal_path")
    parts = path.split("/")[1:]
    need(all(x not in ("", ".", "..") for x in parts), "safe_path_parts")
    directory = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = next_fd
        fd = os.open(parts[-1], flags | os.O_NOFOLLOW, mode, dir_fd=directory)
    finally:
        os.close(directory)
    try:
        s = os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and (not single_link or s.st_nlink == 1), "regular_file_link_contract")
    except BaseException:
        os.close(fd)
        raise
    return fd


def read_fd(fd, path, limit, deadline, expected=None):
    global READ_BYTES
    guard(deadline)
    before = metadata(os.fstat(fd))
    need(int(before[6]) <= limit, "file_byte_cap:" + path)
    os.lseek(fd, 0, os.SEEK_SET)
    chunks, size = [], 0
    while True:
        guard(deadline)
        chunk = os.read(fd, min(65536, limit + 1 - size))
        if not chunk:
            break
        size += len(chunk)
        READ_BYTES += len(chunk)
        need(size <= limit and READ_BYTES <= READ_CAP, "managed_read_cap")
        chunks.append(chunk)
    data = b"".join(chunks)
    after = metadata(os.fstat(fd))
    need(before == after == metadata(os.stat(path, follow_symlinks=False)), "file_identity_changed:" + path)
    need(size == int(before[6]), "short_or_growing_regular_file")
    item = dict(path=path, metadata=before, **digest(data))
    if expected is not None:
        need(all(item[k] == expected[k] for k in ("bytes", "sha256")), "whole_pin:" + path)
        if "metadata" in expected:
            need(item["metadata"] == expected["metadata"], "retained_metadata:" + path)
    return data, item


def read(path, limit, deadline, expected=None, single_link=True):
    fd = open_regular(path, single_link=single_link)
    try:
        return read_fd(fd, path, limit, deadline, expected)
    finally:
        os.close(fd)


def write(path, data):
    global WRITE_BYTES
    need(type(data) is bytes and len(data) <= 1 << 20, "output_file_cap")
    need(WRITE_BYTES + len(data) <= WRITE_CAP, "managed_write_cap")
    fd = open_regular(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    try:
        at = 0
        while at < len(data):
            at += os.write(fd, data[at:at + 65536])
        os.fsync(fd)
    finally:
        os.close(fd)
    WRITE_BYTES += len(data)
    return dict(path=path, **digest(data))


def write_json(path, value):
    return write(path, encode(value))


def source_snapshot(freeze_sha, deadline):
    data, frozen = read(SOURCE + "/SOURCE_FREEZE.json", 16384, deadline)
    need(frozen["sha256"] == freeze_sha, "source_freeze_pin")
    spec = decode(data)
    need(spec["schema"] == "hepta.hia.k256-native-source-freeze.v1", "source_freeze_schema")
    need(len(spec["files"]) == 6, "six_Python_sources")
    result = {"SOURCE_FREEZE.json": frozen}
    for item in spec["files"]:
        name = item["path"]
        need(name in ("native_support.py", "native_run.py", "materialize_native.py",
                      "hepta/__init__.py", "hepta/elf_shared_abi.py", "hepta/hia_safe_core_elf.py"), "source_member")
        need(name not in result, "source_duplicate")
        _, result[name] = read(SOURCE + "/" + name, 65536, deadline, item)
    return result


def parent_snapshot(deadline):
    result = {}
    for name, pin in PARENT_PINS.items():
        _, result[name] = read(pin["path"], max(pin["bytes"], 1), deadline, pin)
    return result


def reference(left, right):
    need(type(left) is int and type(right) is int and 0 <= left <= CAP and 0 <= right <= CAP,
         "reference_domain")
    product = 7 * (left - CUT) * (right - CUT)
    quotient, remainder = divmod(abs(product), DEN)
    magnitude = quotient + int(2 * remainder > DEN or (2 * remainder == DEN and quotient % 2 == 1))
    answer = -magnitude if product >= 0 else magnitude
    need(abs(answer) <= JMAX, "reference_range")
    return answer


def make_cases(fixture_data):
    need(digest(fixture_data) == FIXTURE_PIN, "original_fixture_whole_pin")
    fixture = decode(fixture_data)
    need(fixture["schema"] == "hepta.sequence-reader.critic4-k256-native-fixture.v1", "original_fixture_schema")
    need(len(fixture["rows"]) == 88, "fixed_88_saved_rows")
    valid, invalid, keys = [], [], set()
    for index, row in enumerate(fixture["rows"]):
        key = row["audit_key_id"]
        need(type(key) is int and key not in keys, "unique_audit_key")
        keys.add(key)
        projections = row["expected"]["projections_q24"]
        need(len(projections) == 4 and all(len(p) == 2 for p in projections), "four_by_two_projection_shape")
        left, right = projections[1]
        need(all(type(x) is int and -8 * Q <= x <= 8 * Q for x in (left, right)), "projection_domain")
        expected = row["expected"]["interaction_q24"]
        need(type(expected) is int and expected == reference(left + 8 * Q, right + 8 * Q),
             "saved_Python_J_matches_independent_integer_reference")
        valid.append(dict(id="saved_%02d" % index, category="saved_python_projection",
                          left=left + 8 * Q, right=right + 8 * Q,
                          expected=expected, audit_key_id=key))
    edges = (0, CUT - 1, CUT, CUT + 1, CAP)
    for i, left in enumerate(edges):
        for j, right in enumerate(edges):
            valid.append(dict(id="edge_%d_%d" % (i, j), category="domain_grid",
                              left=left, right=right, expected=reference(left, right)))
    for j, b in enumerate((65535, 65536, 65537, 196608)):
        for sa in (-1, 1):
            for sb in (-1, 1):
                for swapped in (False, True):
                    a0, b0 = sa, sb * b
                    a, c = (b0, a0) if swapped else (a0, b0)
                    valid.append(dict(id="tie_%d_%d_%d_%d" % (j, sa, sb, swapped),
                                      category="signed_ties_and_neighbors",
                                      left=CUT + a, right=CUT + c,
                                      expected=reference(CUT + a, CUT + c)))
    for i, (left, right) in enumerate(((CAP + 1, CUT), (CUT, CAP + 1), (U64, CUT),
                                      (CUT, U64), (CAP + 1, CAP + 1), (U64, U64))):
        invalid.append(dict(id="bounds_%02d" % i, category="native_bounds_abort", left=left, right=right))
    need(len(valid) == 145 and len(invalid) == 6, "fixed_151_call_plan")
    need(len({x["id"] for x in valid + invalid}) == 151, "distinct_case_ids")
    def call_row(item):
        return {k: (str(v) if k in ("left", "right") else v)
                for k, v in item.items() if k != "expected"}
    calls = {"schema": "hepta.hia.k256-native-calls.v1",
             "valid": [call_row(x) for x in valid], "invalid": [call_row(x) for x in invalid]}
    return calls, valid


def runtime_snapshot(deadline):
    guard(deadline)
    names = sorted(sys.modules)
    origins, paths = {}, {os.path.realpath(sys.executable), os.path.realpath(PARENT_PINS["pyvenv.cfg"]["path"])}
    for name in names:
        module = sys.modules[name]
        file = getattr(module, "__file__", None)
        cached = getattr(module, "__cached__", None)
        origins[name] = {"file": file, "cached": cached,
                         "origin": getattr(getattr(module, "__spec__", None), "origin", None)}
        for path in (file, cached):
            if isinstance(path, str) and path.startswith("/") and os.path.isfile(path):
                paths.add(os.path.realpath(path))
    with open("/proc/self/maps", "rb") as stream:
        maps_data = stream.read((1 << 18) + 1)
    need(len(maps_data) <= 1 << 18, "maps_byte_cap")
    mappings = []
    for line in maps_data.decode("utf-8").splitlines():
        parts = line.split(None, 5)
        if len(parts) != 6 or not parts[5].startswith("/"):
            continue
        path = parts[5]
        need(not path.endswith(" (deleted)"), "deleted_runtime_mapping")
        path = os.path.realpath(path)
        paths.add(path)
        start, end = parts[0].split("-")
        mappings.append(dict(start=start, end=end, permissions=parts[1], offset=parts[2],
                             device=parts[3], inode=parts[4], path=path))
    need(len(paths) <= 160, "runtime_file_count_cap")
    need(not any("libz3" in p or "/z3/" in p for p in paths), "no_solver_runtime")
    files, total = {}, 0
    for path in sorted(paths):
        data, item = read(path, min(32 << 20, RUNTIME_CAP - total), deadline, single_link=False)
        total += len(data)
        need(total <= RUNTIME_CAP, "runtime_snapshot_48MiB_cap")
        files[path] = item
    need(names == sorted(sys.modules), "runtime_observation_discovered_import")
    return {"files": files, "origins": origins, "mappings": mappings,
            "observed_file_bytes": total, "maps_pin": digest(maps_data)}


def same_runtime(before, after):
    need(before["files"] == after["files"] and before["origins"] == after["origins"],
         "runtime_files_or_modules_changed")
    def layout(x):
        return sorted((m["path"], m["permissions"], m["offset"], m["inode"]) for m in x["mappings"])
    need(layout(before) == layout(after), "runtime_file_mappings_changed")


def signed_word(word):
    need(type(word) is int and 0 <= word <= U64, "u64_return_word")
    return word if word < 1 << 63 else word - (1 << 64)
