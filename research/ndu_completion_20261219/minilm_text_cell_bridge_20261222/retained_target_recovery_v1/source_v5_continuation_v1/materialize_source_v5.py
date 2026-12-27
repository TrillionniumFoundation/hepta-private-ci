"""Create-only source_v5 for admitted warm Cargo reuse. No Owner/compiler/model execution.
Old source namespaces, bindings, failed runs and retained target remain in place.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
OLD_SOURCE, SOURCE = ROOT/"source_v4", ROOT/"source_v5"
OLD_BINDING = ROOT/"NUMERIC_BINDING.source_v4.actual.json"
NEW_BINDING = ROOT/"NUMERIC_BINDING.source_v5.actual.json"
OUTPUT = ROOT/"source_v5_materialization_v1"
RECEIPT = "MATERIALIZATION_RECEIPT.json"
OLD_FILES = {
  "CACHE_LINK_PAIRS.json": {
    "bytes": 6302,
    "sha256": "d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"
  },
  "CACHE_PLAN.json": {
    "bytes": 377242,
    "sha256": "748e757be5fa030fd420640786645a004b994b90ff810600789cc1f2559500d1"
  },
  "HOST_EPOCHS.json": {
    "bytes": 3765,
    "sha256": "fc1d51b78ca4f321b2a8e6fb06e30823a9f1301d58093ad2b397413dc22ebbd4"
  },
  "MODEL_SOURCE.json": {
    "bytes": 2151,
    "sha256": "2babe368a9319399ed0e0ffc884b69c193d95630cecea7dcb980f6542c6a1279"
  },
  "OWNER_RUNTIME.desktop.json": {
    "bytes": 2408,
    "sha256": "ea14cf4019b3897b0a9e8ec814699c97ecbe17e971d4b89686b4cbfe7cba2c3a"
  },
  "OWNER_RUNTIME.json": {
    "bytes": 2872,
    "sha256": "e431ef23efff8d98952aa55bbd588cdc3a6f5e7f4a7dcc0f351173d591d303f9"
  },
  "TOOL_PLAN.desktop.json": {
    "bytes": 13780,
    "sha256": "756f07b938c536a28c538f65c8e0ceeeea93bf9d914438b071ca055aece010b9"
  },
  "TOOL_PLAN.json": {
    "bytes": 13780,
    "sha256": "208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473"
  },
  "TREE.json": {
    "bytes": 1559865,
    "sha256": "4d23c44dbc10b20ef39a791c5da1b115bff197e484bd91bbc15acbf501f7b0e9"
  },
  "bootstrap.py": {
    "bytes": 3560,
    "sha256": "246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b"
  },
  "build_profile.py": {
    "bytes": 1895,
    "sha256": "c9b1319dedc24b56fc4a8bf95fc27aebbd01ed75ae2db577d8288d79d7720563"
  },
  "byte_inputs.py": {
    "bytes": 9429,
    "sha256": "46e3b7dcb9761369bc28a5579f330e160899c90512b57b8877d2b6ff36dbd164"
  },
  "empty_git_config": {
    "bytes": 0,
    "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
  },
  "minilm_disk.py": {
    "bytes": 18767,
    "sha256": "08e08469a24d36d6c17bb9890666acc5292059f71a17a5ea505ee9d7be3d27e9"
  },
  "minilm_epoch.py": {
    "bytes": 5451,
    "sha256": "f3c4e3953d5d52ee9d6f7a17b366992190770785d96393d97e266e2947c1a817"
  },
  "minilm_guards.py": {
    "bytes": 13718,
    "sha256": "516873ddf0113a76818fdddd424b40f7892bc09d82d20c181949b26f24389915"
  },
  "minilm_numeric.py": {
    "bytes": 10571,
    "sha256": "b59916bc73a75754ba38b54c790b1bba5fe5d14f778d75f2a2f9d86cd66ba98b"
  },
  "minilm_start.py": {
    "bytes": 3236,
    "sha256": "f86e29facc94b345f5cc83545e17a0ac458287649de7a78524f175846e58a0e5"
  },
  "owned_command.py": {
    "bytes": 18154,
    "sha256": "e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16"
  },
  "recovered_runtime.py": {
    "bytes": 11678,
    "sha256": "93abf140d802ba69e19d37690175f7b171811b0acb3b37582ec8f97004bf4ef6"
  },
  "rescore_runtime.py": {
    "bytes": 17066,
    "sha256": "e93767e2bc6fcb14c643d76698f83561efe7fcdf04efae497fd61b1919e7baab"
  },
  "run_minilm.py": {
    "bytes": 34221,
    "sha256": "92f9941a997cc7101ce75cfac5cee6a07ee6cdc137ba7c0f3c8713be06fe2b2a"
  },
  "split_host.py": {
    "bytes": 13127,
    "sha256": "9227fb776ac68f0db1097ee014f72ce9246d6eda1b8f016005baced07a13774b"
  },
  "warm_inventory.py": {
    "bytes": 53399,
    "sha256": "20e0069b0d9ed472a5f5994f54aa2a4ba7a58ec2af7c2b3e0f0dcf7b94fc5bc3"
  },
  "worker_checks.py": {
    "bytes": 15924,
    "sha256": "d3f4b0e2efc8d9e42272e89673a18fe7e7d3e3cca66b702354afdc0f5fc79967"
  }
}
NEW_FILES = {
  "CACHE_LINK_PAIRS.json": {
    "bytes": 6302,
    "sha256": "d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"
  },
  "CACHE_PLAN.json": {
    "bytes": 377242,
    "sha256": "748e757be5fa030fd420640786645a004b994b90ff810600789cc1f2559500d1"
  },
  "HOST_EPOCHS.json": {
    "bytes": 3765,
    "sha256": "fc1d51b78ca4f321b2a8e6fb06e30823a9f1301d58093ad2b397413dc22ebbd4"
  },
  "MODEL_SOURCE.json": {
    "bytes": 2151,
    "sha256": "2babe368a9319399ed0e0ffc884b69c193d95630cecea7dcb980f6542c6a1279"
  },
  "OWNER_RUNTIME.desktop.json": {
    "bytes": 2408,
    "sha256": "ea14cf4019b3897b0a9e8ec814699c97ecbe17e971d4b89686b4cbfe7cba2c3a"
  },
  "OWNER_RUNTIME.json": {
    "bytes": 2872,
    "sha256": "e431ef23efff8d98952aa55bbd588cdc3a6f5e7f4a7dcc0f351173d591d303f9"
  },
  "TOOL_PLAN.desktop.json": {
    "bytes": 13780,
    "sha256": "756f07b938c536a28c538f65c8e0ceeeea93bf9d914438b071ca055aece010b9"
  },
  "TOOL_PLAN.json": {
    "bytes": 13780,
    "sha256": "208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473"
  },
  "TREE.json": {
    "bytes": 1559865,
    "sha256": "4d23c44dbc10b20ef39a791c5da1b115bff197e484bd91bbc15acbf501f7b0e9"
  },
  "bootstrap.py": {
    "bytes": 3560,
    "sha256": "246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b"
  },
  "build_profile.py": {
    "bytes": 1895,
    "sha256": "c9b1319dedc24b56fc4a8bf95fc27aebbd01ed75ae2db577d8288d79d7720563"
  },
  "byte_inputs.py": {
    "bytes": 9429,
    "sha256": "7641cd0af6a9101d1caf5cf7bf450c68b512228de909108c32778283bd911611"
  },
  "empty_git_config": {
    "bytes": 0,
    "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
  },
  "minilm_disk.py": {
    "bytes": 18923,
    "sha256": "5ad70fb07b2b97398039c5bfce20ac72750d7ad4b96fcb44ed4709937f89e5d4"
  },
  "minilm_epoch.py": {
    "bytes": 5451,
    "sha256": "f3c4e3953d5d52ee9d6f7a17b366992190770785d96393d97e266e2947c1a817"
  },
  "minilm_guards.py": {
    "bytes": 13718,
    "sha256": "9ddf81f9553e111a7a1f50631d8adac31a4f6e75e31873911c3172cbcadc7d7f"
  },
  "minilm_numeric.py": {
    "bytes": 10571,
    "sha256": "9f28ae63435c17830f6abe80b122f202504c03c99df37af0375ca44b026206c7"
  },
  "minilm_start.py": {
    "bytes": 3236,
    "sha256": "b8c5536ee8ffc3d45c4e243bd6cea9212acb8e366a264f024b91313f560597df"
  },
  "owned_command.py": {
    "bytes": 18154,
    "sha256": "e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16"
  },
  "recovered_runtime.py": {
    "bytes": 11678,
    "sha256": "93abf140d802ba69e19d37690175f7b171811b0acb3b37582ec8f97004bf4ef6"
  },
  "rescore_runtime.py": {
    "bytes": 17066,
    "sha256": "e93767e2bc6fcb14c643d76698f83561efe7fcdf04efae497fd61b1919e7baab"
  },
  "run_minilm.py": {
    "bytes": 34335,
    "sha256": "b734fef4fabe5bc6612cf6fed2cfdf040bcfb6091c62198e7ebad92a026b44d8"
  },
  "split_host.py": {
    "bytes": 13937,
    "sha256": "169dad1cd74cf75dcb1fb7dac1aa38c435ad9f32734cae366341692a03b5fc3b"
  },
  "warm_inventory.py": {
    "bytes": 53487,
    "sha256": "b66dfbfe5258d24e69b4ed5173696af13c965cf7fed343ce92c3be929a3c9de8"
  },
  "worker_checks.py": {
    "bytes": 15924,
    "sha256": "d3f4b0e2efc8d9e42272e89673a18fe7e7d3e3cca66b702354afdc0f5fc79967"
  }
}
OLD_FREEZE_PIN = {"bytes":3500,"sha256":"4d7875967f433658dc8b941169d61954a04c779318d2bb6c4b6bb685fbc28947"}
NEW_FREEZE_PIN = {"bytes":3500,"sha256":"73e3a8865526d94812c2367e15722e639f7dca134c037a4912e17bf5df8fb535"}
OLD_BINDING_PIN = {"bytes":47938,"sha256":"ba71ee4ceddbd65f4a4df0cf18146f531f83d634b6f37dfc33fdbfed9dfda5d7"}
NEW_BINDING_PIN = {"bytes":47938,"sha256":"ecfcdc11cafe5075ae3ace7397e7c8fcdafa84a1cef66b27dd99d3fbedb0e1b3"}
PARENT_SOURCE_BUNDLE = {"blob":"38b7fdfdf46cf8f335bb343f3d1266ba85390189","bytes":3273344,"sha256":"636e8059fcfc41a235ad5f2c5a6cfc6632e660d7f130ccfdd9ac990dc5452b54"}
CHANGES = [
  {
    "name": "byte_inputs.py",
    "old_ascii": "SOURCE = ROOT / \"source_v4\"",
    "new_ascii": "SOURCE = ROOT / \"source_v5\"",
    "count": 1
  },
  {
    "name": "minilm_guards.py",
    "old_ascii": "BUILD = ROOT / \"build_run_v3\"",
    "new_ascii": "BUILD = ROOT / \"build_run_v4\"",
    "count": 1
  },
  {
    "name": "minilm_numeric.py",
    "old_ascii": "        binding, binding_row = read_json(ROOT/\"NUMERIC_BINDING.source_v4.actual.json\", work,\n",
    "new_ascii": "        binding, binding_row = read_json(ROOT/\"NUMERIC_BINDING.source_v5.actual.json\", work,\n",
    "count": 1
  },
  {
    "name": "minilm_numeric.py",
    "old_ascii": "                actual, _, _ = bio.read_file(ROOT/\"NUMERIC_BINDING.source_v4.actual.json\", final, 4 << 20)\n",
    "new_ascii": "                actual, _, _ = bio.read_file(ROOT/\"NUMERIC_BINDING.source_v5.actual.json\", final, 4 << 20)\n",
    "count": 1
  },
  {
    "name": "minilm_start.py",
    "old_ascii": "SOURCE = ROOT/\"source_v4\"",
    "new_ascii": "SOURCE = ROOT/\"source_v5\"",
    "count": 1
  },
  {
    "name": "minilm_start.py",
    "old_ascii": "AUTH_build_v3.json",
    "new_ascii": "AUTH_build_v4.json",
    "count": 1
  },
  {
    "name": "run_minilm.py",
    "old_ascii": "        auth, auth_row = read_json(ROOT/(\"AUTH_build_v3.json\" if mode == \"build\" else \"AUTH_integration_v1.json\"), work)\n",
    "new_ascii": "        auth, auth_row = read_json(ROOT/(\"AUTH_build_v4.json\" if mode == \"build\" else \"AUTH_integration_v1.json\"), work)\n",
    "count": 1
  },
  {
    "name": "run_minilm.py",
    "old_ascii": "                pin, _, _ = bio.read_file(ROOT/(\"AUTH_build_v3.json\" if mode == \"build\" else \"AUTH_integration_v1.json\"), final, 65536)\n",
    "new_ascii": "                pin, _, _ = bio.read_file(ROOT/(\"AUTH_build_v4.json\" if mode == \"build\" else \"AUTH_integration_v1.json\"), final, 65536)\n",
    "count": 1
  },
  {
    "name": "run_minilm.py",
    "old_ascii": "NUMERIC_BINDING.source_v4.actual.json",
    "new_ascii": "NUMERIC_BINDING.source_v5.actual.json",
    "count": 1
  },
  {
    "name": "run_minilm.py",
    "old_ascii": "\"cargo_worker_host_lib\", deadline, 1500, 16 << 20, meter)",
    "new_ascii": "\"cargo_worker_host_lib\", deadline, split_host.BUILD_CARGO_SECONDS, 16 << 20, meter)",
    "count": 1
  },
  {
    "name": "run_minilm.py",
    "old_ascii": "work_seconds, final_seconds = (1680, 1760) if mode == \"build\" else (540, 580)",
    "new_ascii": "work_seconds, final_seconds = ((split_host.BUILD_WORK_SECONDS, split_host.BUILD_FINAL_SECONDS)\n                                   if mode == \"build\" else (540, 580))",
    "count": 1
  },
  {
    "name": "minilm_disk.py",
    "old_ascii": "    minimum_free = MINIMUM_FREE\n",
    "new_ascii": "    minimum_free = MINIMUM_FREE\n    sample_cap = 200\n    free_probe_cap = 2400\n",
    "count": 1
  },
  {
    "name": "minilm_disk.py",
    "old_ascii": "self.free_attempted < 2400",
    "new_ascii": "self.free_attempted < self.free_probe_cap",
    "count": 1
  },
  {
    "name": "minilm_disk.py",
    "old_ascii": "self.samples_attempted < 200",
    "new_ascii": "self.samples_attempted < self.sample_cap",
    "count": 1
  },
  {
    "name": "minilm_disk.py",
    "old_ascii": "            \"free_attempted\": self.free_attempted, \"sampled_not_atomic\": True,",
    "new_ascii": "            \"free_attempted\": self.free_attempted, \"sampled_not_atomic\": True,\n            \"sample_cap\": self.sample_cap, \"free_probe_cap\": self.free_probe_cap,",
    "count": 1
  },
  {
    "name": "split_host.py",
    "old_ascii": "OWNER_PIN = {\"bytes\": 18154,",
    "new_ascii": "# One bounded fourth build stage / third actual Cargo attempt; original Owner stays unchanged.\nBUILD_CARGO_SECONDS = 3600\nBUILD_WORK_SECONDS = 4700\nBUILD_FINAL_SECONDS = 4780\nBUILD_H_SECONDS = 4820\nBUILD_COMMAND_CAP = 11\n# Owner polling starts a sample only >=10s after the same meter's completed sample.\n# Include the runner's initial and final strict sample, including failure attempts.\nBUILD_SAMPLE_CAP = (BUILD_WORK_SECONDS + 9) // 10 + 2\n# Non-forced probes are >=1s apart; add one initial and <=2 per Owner forced calls,\n# plus one endpoint allowance. No cleanup pulse bypasses the existing time checks.\nBUILD_FREE_PROBE_CAP = BUILD_WORK_SECONDS + 2 * BUILD_COMMAND_CAP + 2\nOWNER_PIN = {\"bytes\": 18154,",
    "count": 1
  },
  {
    "name": "split_host.py",
    "old_ascii": "        need(mode in NAMES, \"split_disk_stage\")\n        self.remote_upper",
    "new_ascii": "        need(mode in NAMES, \"split_disk_stage\")\n        if mode == \"build\":\n            self.sample_cap = BUILD_SAMPLE_CAP\n            self.free_probe_cap = BUILD_FREE_PROBE_CAP\n        self.remote_upper",
    "count": 1
  }
]
STDIN_CAP, READ_CAP, WRITE_CAP, RECEIPT_CAP = 128 << 10, 16 << 20, 4 << 20, 128 << 10
FREE_FLOOR = 12 << 30
START = time.monotonic()
WORK, FINAL = START + 90, START + 110
IO = dict(read_requested_bytes=0, read_returned_bytes=0, read_calls=0,
          write_bytes=0, write_calls=0, opens=0, closes=0, fsyncs=0,
          directory_scans=0, directory_next_calls=0, directory_closes=0)
CLEANUP, CREATED = [], {}
REPORT = {"schema":"hepta.minilm.warm-target-source-v5-materialization.v1",
    "pre_receipt_checks_passed":False,"first_error":None,"late_error":None,"errors":[],
    "compile_only":[],"old_inputs_before":{},"old_inputs_after":{},
    "old_inventory_before":None,"old_inventory_after":None,
    "new_scan1":{},"new_scan2":{},"source":str(SOURCE),
    "old_source_preserved":None,"lock_opened_or_modified":False,
    "old_binding_written":False,"run_created":False,
    "Owner_calls":0,"compiler_calls":0,"model_calls":0,"science_calls":0,
    "network":0,"subprocess":0,"cleanup":CLEANUP}


def need(ok, why):
    if not ok:
        raise ValueError(why)

def clock(deadline):
    need(time.monotonic() < deadline, "materialization_absolute_deadline")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out

def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))

def canonical(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"

def note(exc, late=False):
    item = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if REPORT["first_error"] is None:
        REPORT["first_error"] = item
    if late and REPORT["late_error"] is None:
        REPORT["late_error"] = item
    if len(REPORT["errors"]) < 32:
        REPORT["errors"].append(item)

def hex64(x):
    return type(x) is str and len(x) == 64 and set(x) <= set("0123456789abcdef")

def opened(path, flags, mode=0o600, dir_fd=None):
    need(IO["opens"] < 256, "explicit_open_cap")
    IO["opens"] += 1
    return os.open(path, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode, dir_fd=dir_fd)

def closed(fd, primary):
    if fd is None:
        return primary
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"type": type(exc).__name__, "message": str(exc)[:1000]})
        if primary is None:
            primary = exc
    return primary

def fsynced(fd):
    need(IO["fsyncs"] < 128, "fsync_cap")
    IO["fsyncs"] += 1
    os.fsync(fd)

def read_fd(fd, size, deadline):
    chunks, count = [], 0
    while True:
        clock(deadline)
        ask = min(65536, size - count + 1)
        need(ask > 0 and IO["read_calls"] < 1024 and
             IO["read_requested_bytes"] + ask <= READ_CAP, "read_request_cap")
        IO["read_calls"] += 1
        IO["read_requested_bytes"] += ask
        raw = os.read(fd, ask)
        IO["read_returned_bytes"] += len(raw)
        count += len(raw)
        need(count <= size, "no_read_growth")
        if not raw:
            break
        chunks.append(raw)
    need(count == size, "full_read_to_EOF")
    return b"".join(chunks)

def read_regular(path, expected, deadline, require_mode=False):
    clock(deadline)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and not any(p.is_symlink() for p in (path, *path.parents)), "canonical_no_symlink")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_uid == os.getuid() and before.st_size == expected["bytes"]
         and before.st_size <= 4 << 20, "owned_single_link_bounded_regular")
    if require_mode:
        need(stat.S_IMODE(before.st_mode) == 0o600, "file_mode600")
    fd, primary, raw = None, None, None
    cleanup_at = len(CLEANUP)
    try:
        fd = opened(path, os.O_RDONLY)
        need(stamp(os.fstat(fd)) == stamp(before), "opened_read_identity")
        raw = read_fd(fd, before.st_size, deadline)
        need(pin(raw) == expected and stamp(os.fstat(fd)) == stamp(before)
             and stamp(path.lstat()) == stamp(before), "full_pin_and_metadata_stable")
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    need(len(CLEANUP) == cleanup_at, "late_read_close")
    return raw, {"pin": pin(raw), "metadata": stamp(before)}

def write_new(directory_fd, directory, name, raw, deadline):
    clock(deadline)
    path = directory / name
    key = str(path.relative_to(ROOT))
    need(key not in CREATED and type(raw) is bytes
         and IO["write_bytes"] + len(raw) <= WRITE_CAP, "whole_create_only_write_cap")
    row = {"intended": pin(raw), "created": False, "complete": False}
    CREATED[key] = row
    fd, primary, pos = None, None, 0
    cleanup_at = len(CLEANUP)
    try:
        fd = opened(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, dir_fd=directory_fd)
        row["created"] = True
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o600
             and st.st_nlink == 1 and st.st_uid == os.getuid(), "created_mode_owner_link")
        while pos < len(raw):
            clock(deadline)
            need(IO["write_calls"] < 1024, "write_call_cap")
            IO["write_calls"] += 1
            n = os.write(fd, raw[pos:pos+65536])
            need(0 < n <= min(65536, len(raw)-pos), "write_progress")
            pos += n
            IO["write_bytes"] += n
        fsynced(fd)
        after = os.fstat(fd)
        need(after.st_size == len(raw) and stamp(path.lstat()) == stamp(after),
             "written_path_identity")
        row["write_metadata"] = stamp(after)
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    need(len(CLEANUP) == cleanup_at, "late_write_close")
    row["complete"] = True
    return row



def inventory(path, limit):
    clock(FINAL)
    need(path.resolve(strict=True) == path and not path.is_symlink(), "canonical_inventory")
    before = path.lstat()
    need(stat.S_ISDIR(before.st_mode), "inventory_directory")
    rows, iterator, primary = {}, None, None
    try:
        need(IO["directory_scans"]<16,"directory_scan_cap")
        IO["directory_scans"] += 1
        iterator = os.scandir(path)
        while True:
            clock(FINAL)
            need(IO["directory_next_calls"]<1024,"directory_next_cap")
            IO["directory_next_calls"] += 1
            try:
                item = next(iterator)
            except StopIteration:
                break
            need(len(rows)<limit and item.name not in rows,"bounded_inventory")
            rows[item.name] = stamp(item.stat(follow_symlinks=False))
    except BaseException as exc:
        primary = exc
    finally:
        if iterator is not None:
            try:
                iterator.close()
                IO["directory_closes"] += 1
            except BaseException as exc:
                CLEANUP.append({"type":type(exc).__name__,"message":str(exc)[:1000]})
                if primary is None:
                    primary = exc
    if primary is not None:
        raise primary
    rows = dict(sorted(rows.items()))
    need(stamp(path.lstat()) == stamp(before), "directory_stable_during_inventory")
    return {"directory": stamp(before), "entries": rows}

def old_source_inventory():
    row = inventory(OLD_SOURCE, 64)
    need(set(row["entries"]) == set(OLD_FILES) | {"SOURCE_FREEZE.json"},
         "preserved_source_v4_exact26_inventory")
    # source_v1 and its runtime lock are outside this read set and remain untouched.
    return row

def source_set():
    row = inventory(SOURCE, 64)
    need(stat.S_IMODE(row["directory"][2])==0o700 and row["directory"][3]==os.getuid(),
         "new_source_owned700_directory")
    need(set(row["entries"]) == set(NEW_FILES) | {"SOURCE_FREEZE.json"},
         "new_exact26_source_inventory")
    return row

def scan_new(expected, deadline):
    source_set()
    out = {}
    for relative, wanted in expected.items():
        _, out[relative] = read_regular(ROOT/relative, wanted, deadline, True)
    need(len(out) == 27, "all27_new_payloads")
    return out

def read_config():
    need(len(sys.argv) == 3 and sys.argv[1] == "--config-sha" and hex64(sys.argv[2]),
         "one_complete_CONFIG_digest")
    chunks, total = [], 0
    while True:
        clock(WORK)
        ask = min(65536, STDIN_CAP-total+1)
        need(ask > 0 and IO["read_calls"] < 1024 and
             IO["read_requested_bytes"]+ask <= READ_CAP, "stdin_read_cap")
        IO["read_calls"] += 1
        IO["read_requested_bytes"] += ask
        raw = os.read(0, ask)
        IO["read_returned_bytes"] += len(raw)
        total += len(raw)
        need(total <= STDIN_CAP, "small_complete_CONFIG")
        if not raw:
            break
        chunks.append(raw)
    raw = b"".join(chunks)
    need(pin(raw)["sha256"] == sys.argv[2], "actual_CONFIG_full_SHA")
    cfg = decode(raw)
    need(type(cfg) is dict and set(cfg) == {
        "schema","approved","host","source_publication","parent_source_bundle",
        "old_freeze","new_freeze","old_binding","new_binding","new_warm_source"},
        "exact_materialization_CONFIG")
    need(cfg["schema"] == "hepta.minilm.warm-target-source-v5-config.v1"
         and cfg["approved"] is True and cfg["host"] in ("desktop","rog"),
         "Root_selected_source_materialization")
    commit = cfg["source_publication"]
    need(type(commit) is str and len(commit) == 40 and
         set(commit) <= set("0123456789abcdef") and commit != "0"*40,
         "actual_normal_source_publication")
    need(cfg["parent_source_bundle"] == PARENT_SOURCE_BUNDLE and
         cfg["old_freeze"] == OLD_FREEZE_PIN and cfg["new_freeze"] == NEW_FREEZE_PIN and
         cfg["old_binding"] == OLD_BINDING_PIN and cfg["new_binding"] == NEW_BINDING_PIN,
         "exact_parent_and_successor_pins")
    item = cfg["new_warm_source"]
    need(type(item) is dict and set(item) == {"pin","raw_utf8"} and
         item["pin"] == NEW_FILES["warm_inventory.py"] and type(item["raw_utf8"]) is str and
         pin(item["raw_utf8"].encode("utf-8")) == NEW_FILES["warm_inventory.py"],
         "exact_frozen_warm_module_source_not_execution")
    executable, minor = ("/usr/bin/python3.12",(3,12)) if cfg["host"]=="desktop" else (
        "/usr/bin/python3.14",(3,14))
    need(sys.executable == executable and sys.version_info[:2] == minor,
         "selected_original_host_controller")
    REPORT.update(config_pin=pin(raw), host=cfg["host"], source_publication=commit)
    return cfg



def prepare_payloads(cfg):
    old_expected = {"source_v4/"+name: wanted for name,wanted in OLD_FILES.items()}
    old_expected["source_v4/SOURCE_FREEZE.json"] = OLD_FREEZE_PIN
    old_expected[OLD_BINDING.name] = OLD_BINDING_PIN
    raw_inputs = {}
    for relative, wanted in old_expected.items():
        raw, observed = read_regular(ROOT/relative, wanted, WORK)
        raw_inputs[relative] = raw
        REPORT["old_inputs_before"][relative] = observed
    need(len(raw_inputs) == 27 and sum(len(v) for v in raw_inputs.values()) == 2263799,
         "complete27_pinned_parent_inputs")
    host_map = decode(raw_inputs["source_v4/HOST_EPOCHS.json"])
    host = host_map["hosts"]["build" if cfg["host"]=="desktop" else "integration"]
    need(host["ready"] is True and host["host_alias"] == cfg["host"]
         and host["hostname"] == os.uname().nodename
         and host["machine"] == os.uname().machine == "x86_64"
         and host["control_version"] == sys.version, "same_selected_host_controller_identity")
    old_freeze = raw_inputs["source_v4/SOURCE_FREEZE.json"]
    f = decode(old_freeze)
    need(type(f) is dict and set(f) == {"schema","source_root","files","numeric_source_files"}
         and f["schema"] == "hepta.minilm.qualification-freeze.v1"
         and f["source_root"] == str(OLD_SOURCE) and f["files"] == OLD_FILES
         and len(f["numeric_source_files"]) == 4, "exact_parent_freeze_with_four_v6_pins")
    payload = {}
    for name, wanted in NEW_FILES.items():
        if name == "warm_inventory.py":
            body = cfg["new_warm_source"]["raw_utf8"].encode("utf-8")
        else:
            body = raw_inputs["source_v4/"+name]
            for row in (item for item in CHANGES if item["name"]==name):
                before, after = row["old_ascii"].encode("ascii"), row["new_ascii"].encode("ascii")
                need(row["count"]==1 and body.count(before)==1, "one_exact_source_splice:"+name)
                body = body.replace(before, after, 1)
        need(pin(body) == wanted, "whole_successor_source_pin:"+name)
        if name.endswith(".json"):
            decode(body)
        payload["source_v5/"+name] = body
    wanted_freeze = dict(f, source_root=str(SOURCE), files=NEW_FILES)
    new_freeze = (json.dumps(wanted_freeze, ensure_ascii=True, separators=(",", ":"),
                             allow_nan=False) + "\n").encode("utf-8")
    need(pin(new_freeze) == NEW_FREEZE_PIN and decode(new_freeze) == wanted_freeze,
         "exact_successor_freeze_preserves_all_four_numeric_sources")
    payload["source_v5/SOURCE_FREEZE.json"] = new_freeze
    old_binding = raw_inputs[OLD_BINDING.name]
    need(old_binding.count(str(OLD_SOURCE).encode("ascii")) == 1, "one_binding_local_source")
    new_binding = old_binding.replace(str(OLD_SOURCE).encode("ascii"), str(SOURCE).encode("ascii"))
    binding = decode(old_binding)
    wanted_binding = dict(binding)
    wanted_binding["runtime"] = dict(binding["runtime"])
    wanted_binding["runtime"]["allowed_roots"] = list(binding["runtime"]["allowed_roots"])
    need(wanted_binding["runtime"]["allowed_roots"][-2:] == [
         str(OLD_SOURCE), str(ROOT/"checkout_v1")], "original_two_local_namespace_roots")
    wanted_binding["runtime"]["allowed_roots"][-2] = str(SOURCE)
    need(pin(new_binding) == NEW_BINDING_PIN and decode(new_binding) == wanted_binding,
         "binding_only_one_local_source_relocation")
    payload[NEW_BINDING.name] = new_binding
    need(len(payload) == 27 and sum(len(v) for v in payload.values()) == 2264967,
         "exact27_successor_payload_bytes")
    for relative, body in payload.items():
        if relative.endswith(".py"):
            clock(WORK)
            code = compile(body, str(ROOT/relative), "exec", dont_inherit=True, optimize=0)
            del code
            REPORT["compile_only"].append({"name":relative,"pin":pin(body)})
    need(len(REPORT["compile_only"]) == 15, "all15_Python_compile_only_before_any_write")
    return payload, {name:pin(raw) for name,raw in payload.items()}



def check_root_delta(before, after, complete):
    old = before["entries"]
    now = after["entries"]
    additions = {"source_v5", NEW_BINDING.name, OUTPUT.name}
    need(set(old) <= set(now) and set(now)-set(old) <= additions, "no_old_root_entry_removed_or_extra_added")
    for name, metadata in old.items():
        need(now[name] == metadata, "old_root_entry_metadata_preserved:"+name)
    if complete:
        need(set(now)-set(old) == additions, "exact_three_new_root_entries")

def main():
    root_fd = source_fd = output_fd = None
    cfg = expected = None
    old_root = None
    primary = None
    made_output = False
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
             and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and os.getpriority(os.PRIO_PROCESS,0) == 10,
             "fixed_isolated_controller_flags")
        cfg = read_config()
        need(ROOT.resolve(strict=True) == ROOT and ROOT.is_dir()
             and not any(p.is_symlink() for p in (ROOT,*ROOT.parents))
             and ROOT.lstat().st_uid == os.getuid(), "same_canonical_owned_existing_root")
        need(all(not os.path.lexists(p) for p in (SOURCE,NEW_BINDING,OUTPUT,
                 ROOT/"build_run_v4",ROOT/"integration_run_v1")),
             "new_outputs_absent_and_no_new_qualification_started")
        old_root = inventory(ROOT,256)
        REPORT["old_root_before"] = old_root
        REPORT["old_inventory_before"] = old_source_inventory()
        payload, expected = prepare_payloads(cfg)
        free = os.statvfs(ROOT)
        REPORT["free_before"] = free.f_bavail*free.f_frsize
        need(REPORT["free_before"] >= FREE_FLOOR+WRITE_CAP,
             "unchanged12GiB_floor_plus_materialization_write_headroom")
        os.umask(0o077)
        root_fd = opened(ROOT, os.O_RDONLY|os.O_DIRECTORY)
        need(stamp(os.fstat(root_fd))==old_root["directory"], "opened_original_root_identity")
        os.mkdir(OUTPUT.name,0o700,dir_fd=root_fd)
        made_output = True
        output_fd = opened(OUTPUT.name,os.O_RDONLY|os.O_DIRECTORY,dir_fd=root_fd)
        os.mkdir(SOURCE.name,0o700,dir_fd=root_fd)
        source_fd = opened(SOURCE.name,os.O_RDONLY|os.O_DIRECTORY,dir_fd=root_fd)
        for fd,path in ((source_fd,SOURCE),(output_fd,OUTPUT)):
            st = os.fstat(fd)
            need(stamp(st)==stamp(path.lstat()), "created_directory_open_path_identity")
            need(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode)==0o700
                 and st.st_uid==os.getuid(), "fresh_owned700_directories")
        for relative in sorted(payload):
            if relative.startswith("source_v5/"):
                write_new(source_fd,SOURCE,Path(relative).name,payload[relative],WORK)
            else:
                need(relative == NEW_BINDING.name,"only_new_binding_sidecar")
                write_new(root_fd,ROOT,relative,payload[relative],WORK)
        for fd in (source_fd,output_fd,root_fd):
            fsynced(fd)
        REPORT["new_scan1"] = scan_new(expected,WORK)
        for relative,row in REPORT["new_scan1"].items():
            need(CREATED[relative]["write_metadata"]==row["metadata"],
                 "written_payload_readback_identity:"+relative)
        need(len(REPORT["new_scan1"])==27 and len(CREATED)==27
             and all(r["complete"] for r in CREATED.values()), "first_whole27_payload_scan")
    except BaseException as exc:
        primary = exc
        note(exc)
    finally:
        for relative, first in REPORT["old_inputs_before"].items():
            try:
                _, last = read_regular(ROOT/relative,first["pin"],FINAL)
                REPORT["old_inputs_after"][relative] = last
                need(first==last,"old_parent_input_unchanged:"+relative)
            except BaseException as exc:
                note(exc)
        if REPORT["old_inventory_before"] is not None:
            try:
                REPORT["old_inventory_after"] = old_source_inventory()
                need(REPORT["old_inventory_before"] == REPORT["old_inventory_after"],
                     "old_source_v4_inventory_preserved")
            except BaseException as exc:
                note(exc)
        if len(REPORT["new_scan1"])==27:
            try:
                REPORT["new_scan2"] = scan_new(expected,FINAL)
                need(REPORT["new_scan1"]==REPORT["new_scan2"], "second_whole27_payload_scan")
            except BaseException as exc:
                note(exc)
        if old_root is not None:
            try:
                REPORT["old_root_after"] = inventory(ROOT,256)
                check_root_delta(old_root,REPORT["old_root_after"],False)
            except BaseException as exc:
                note(exc)
        for fd in (source_fd,output_fd,root_fd):
            primary = closed(fd,primary)
        if primary is not None and REPORT["first_error"] is None:
            note(primary)
    success = (REPORT["first_error"] is None and not CLEANUP and expected is not None
        and len(REPORT["old_inputs_before"])==len(REPORT["old_inputs_after"])==27
        and REPORT["old_inputs_before"]==REPORT["old_inputs_after"]
        and REPORT["new_scan1"]==REPORT["new_scan2"] and len(REPORT["new_scan2"])==27
        and IO["opens"]==IO["closes"])
    receipt_pin = None


    REPORT["pre_receipt_checks_passed"] = success
    REPORT["old_source_preserved"] = (REPORT["old_inventory_before"] is not None
        and REPORT["old_inventory_before"]==REPORT["old_inventory_after"]
        and len(REPORT["old_inputs_before"])==len(REPORT["old_inputs_after"])==27
        and REPORT["old_inputs_before"]==REPORT["old_inputs_after"])
    REPORT["created_prefix"] = {name:dict(row) for name,row in CREATED.items()}
    REPORT["io_before_receipt"] = dict(IO)
    REPORT["elapsed_before_receipt"] = time.monotonic()-START
    REPORT["receipt_scope"] = "immutable snapshot before receipt write/readback/close; terminal summary and H exit also required"
    REPORT["old_freeze_pin"],REPORT["new_freeze_pin"] = OLD_FREEZE_PIN,NEW_FREEZE_PIN
    REPORT["old_binding_pin"],REPORT["new_binding_pin"] = OLD_BINDING_PIN,NEW_BINDING_PIN
    final_fd = None
    if made_output:
        try:
            clock(FINAL)
            need(OUTPUT.resolve(strict=True)==OUTPUT and not OUTPUT.is_symlink(),
                 "same_created_receipt_directory")
            st = OUTPUT.lstat()
            need(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode)==0o700
                 and st.st_uid==os.getuid(), "receipt_directory_owned700")
            body = canonical(REPORT)
            need(len(body)<=RECEIPT_CAP,"bounded_immutable_receipt")
            final_fd = opened(OUTPUT,os.O_RDONLY|os.O_DIRECTORY)
            need(stamp(os.fstat(final_fd))==stamp(st),"receipt_directory_open_identity")
            write_new(final_fd,OUTPUT,RECEIPT,body,FINAL)
            fsynced(final_fd)
            receipt_pin = pin(body)
            _,first = read_regular(OUTPUT/RECEIPT,receipt_pin,FINAL,True)
            _,last = read_regular(OUTPUT/RECEIPT,receipt_pin,FINAL,True)
            need(first==last and first["metadata"]==CREATED[str((OUTPUT/RECEIPT).relative_to(ROOT))]["write_metadata"],
                 "receipt_two_full_reads_and_metadata")
            if success:
                source_set()
                receipt_set = inventory(OUTPUT,4)
                need(set(receipt_set["entries"])=={RECEIPT},"exact_one_receipt_output")
                check_root_delta(old_root,inventory(ROOT,256),True)
                need(all(not os.path.lexists(p) for p in (
                    ROOT/"build_run_v4",ROOT/"integration_run_v1")),
                    "new_original13_attempt_still_not_started")
                free = os.statvfs(ROOT)
                REPORT["free_after"] = free.f_bavail*free.f_frsize
                need(REPORT["free_after"]>=FREE_FLOOR,"unchanged12GiB_final_floor")
        except BaseException as exc:
            success = False
            note(exc,True)
        finally:
            last_error = closed(final_fd,None)
            if last_error is not None:
                success = False
                note(last_error,True)
    else:
        success = False

    try:
        clock(FINAL)
        need(not CLEANUP and IO["opens"]==IO["closes"]
             and IO["directory_scans"]==IO["directory_closes"],"all_explicit_FDs_and_iterators_closed_without_error")
    except BaseException as exc:
        success = False
        note(exc,True)
    summary = {"schema":"hepta.minilm.warm-target-source-v5-terminal.v1",
        "passed":success and REPORT["first_error"] is None,
        "host":REPORT.get("host"),"source":str(SOURCE),"new_binding":str(NEW_BINDING),
        "receipt_path":str(OUTPUT/RECEIPT),"receipt_pin":receipt_pin,
        "payload_count":27,"payload_bytes":2264967,
        "created_complete":sum(int(row["complete"]) for row in CREATED.values()),
        "Python_compile_only":len(REPORT["compile_only"]),
        "old_source_preserved":REPORT["old_source_preserved"],
        "first_error":REPORT["first_error"],"late_error":REPORT["late_error"],
        "cleanup_errors":len(CLEANUP),"io":dict(IO),
        "free_before":REPORT.get("free_before"),"free_after":REPORT.get("free_after"),
        "elapsed_seconds":time.monotonic()-START,
        "Owner_calls":0,"compiler_calls":0,"model_calls":0,"science_calls":0,
        "network":0,"subprocess":0}
    raw = canonical(summary)
    need(len(raw)<=8192,"bounded_terminal_stdout")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if summary["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
