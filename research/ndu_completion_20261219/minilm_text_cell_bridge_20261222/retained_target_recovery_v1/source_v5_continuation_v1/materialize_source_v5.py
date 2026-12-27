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
