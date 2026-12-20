"""One pinned desktop fixed-677d physical promise integration.
22 hidden-J / unknown-preaction-error-rate columns. No new sampling or adoption.
Two fixed saved catalogue evaluations precede the single physical forward cohort.
"""
import argparse
import hashlib
import gzip
import zlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time
import traceback
import types

TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-fixed677d-promise-real-tree-v1"
PRIOR = "/home/qian-qi/HeptaRuntimeTasks/ndu-p50-dyadic64-real-tree-677d-v1"
UNIT = "hepta-fixed677d-promise-real-tree-v1.service"
PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
PY_SHA = "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
LOCK_SHA = "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623"
CHECKPOINT = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR_CHECKPOINT = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
SOURCE_GIT = {
    "dyadic64_controller": "88071665c31c0f1c77e2c75dcc09503e9dd40dff",
    "neural_media_codecs": "1e6ede5207f0a41ab642e5d551460e025e1b5f97",
    "neural_media_model": "281650ab9c84f747bf87d44b771c5837e12ae51b",
    "episode_policy_adapter": "6523f1269da702d8f3be54c7b53662bae7cb89f9",
    "worker_helpers": "97481871a5e3907985dc8bc9cbfa88364450a4d8",
    "recursive_event_ndu": "b46b2c5f8a9c17018ce0b915d0dccca0d517f8cf",
    "promise_event_compiler": "c1842a6aa47b61d03f1e9844023b4b50406f6932",
    "promise_event_adapter": "459c96582a1faddd9a2072043dc7dccdbcd9aa6c",
    "neural_media_tree_promise": "3f69d522a7bb27221d03f148142f1604446c7a8a",
    "promise_tree_caller": "7bbc4bb99ff93c249bdcdc052c306db45fd4c886",
    "promise_cohort_caller": "3f217ad2a7d42b1dd5c864eaed93c08b8f188a65",
}
DATA_GIT = {
    "controller": "5134783afdd839794434024af0771bb0d59fca6b",
    "public_mapping": "65a2eaf2c33de1966550cf7c0e3637001e1339d6",
    "feature_mapping": "6ac5ddb9c48a6a62870afe7edf0d375ca18a0473",
    "exp_cache": "9de0a1078bb964144a2847a7a8aad533f489e164",
    "archive": "1191f64743433f3c27a01f26b62807007ca1ab3a",
    "audit": "b460be3b18021b5272352b6216726839f1e74013",
    "real_tree_manifest": "0a79bc8df6ab9d044c17d55bbe219d7056816fe0",
}
ASSEMBLY_GIT = {
    "report": "8a301c71cd5574b916aa74475493e02d5e81f56b",
    "receipt": "ae6b8effbcac984ef3550bd1da6ca415bed45559",
    "manifest": "82637c23517fa25a0caf84b3b8b15d9ef94b6b54",
    "normal": "ae7ac5313be460d5f2c487c43c6199a5f9c8f218",
}
SAVED_BULK = {
    "p64": ("catalog_hidden_J_p64.json.gz", "387aaf5ac46b54105de6aa78445f77e9fc147e33"),
    "all_A": ("catalog_hidden_J_all_A.json.gz", "cd5dd95ea455eafe50c1fe71209d6a9f2934ddf5"),
    "replay": ("replay_hidden_J_unknown_preaction_error_rate.json.gz", "c21755035985e6b635fe968e9476dce7ea4cfc02"),
}
START, CPU_START = time.monotonic(), time.process_time()
LIMIT, RESERVE = 96 << 20, 512 << 10
READS = {}
REPORT = {"schema": "hepta.fixed677d.promise-tree-execution.v1", "complete": False,
    "scientific_start_attempts": 0, "scientific_retries": 0,
    "deployment_accepted": False, "weights_updated": False,
    "new_entropy_calls": 0, "new_exp_log_DP_LP_calls": 0,
    "general_recursive_evaluator_calls_during_physical_generation": 0,
    "pre_forward_catalogue_evaluation_cap": 2, "pre_forward_R_aggregate_cap": 864,
    "promise_values_installed": False, "dependency_work_wall_seconds_from_source_start": 100,
    "failed_or_unknown_prefix_is_not_a_validated_law": True}


class Limited(Exception):
    pass


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def parse(raw):
    def unique(rows):
        value = {}
        for key, item in rows:
            need(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_mode, info.st_nlink)


def plain_path(value):
    path = Path(value)
    need(path.is_absolute() and ".." not in path.parts, "absolute canonical path")
    for part in (path, *path.parents):
        need(not part.is_symlink(), "no symlink in fixed paths")
    return path


def check():
    if time.monotonic()-START >= 576 or time.process_time()-CPU_START >= 480:
        raise Limited("shared scientific work budget")


def read_fixed(item, label, cap=4 << 20):
    check()
    path = plain_path(item["path"])
    need(type(item["bytes"]) is int and 0 <= item["bytes"] <= cap, "bounded input size")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == item["bytes"], "regular single-link input")
        raw = stream.read(item["bytes"]+1)
        after = os.fstat(stream.fileno())
    need(stamp(before) == stamp(after) == stamp(path.lstat())
         and len(raw) == item["bytes"] and sha(raw) == item["sha256"], "stable full input SHA")
    if item.get("git_blob") is not None:
        need(identity(raw)["git_blob"] == item["git_blob"], "input Git identity")
    row = {"path": str(path), **identity(raw), "version": list(map(str, stamp(after)))}
    need(READS.setdefault(label, row) == row, "input unchanged across all complete reads")
    return raw


def alarm(signum, frame):
    raise Limited("bounded signal deadline")


def lower_limit(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    def cap(old, proposed):
        return proposed if old == resource.RLIM_INFINITY else min(old, proposed)
    new_hard = cap(old_hard, hard)
    resource.setrlimit(kind, (min(cap(old_soft, soft), new_hard), new_hard))
    return list(resource.getrlimit(kind))


def cgroup_snapshot():
    groups = [x[3:] for x in Path("/proc/self/cgroup").read_text().splitlines()
              if x.startswith("0::/")]
    need(len(groups) == 1 and ".." not in Path(groups[0]).parts
         and Path(groups[0]).name == UNIT, "dedicated cgroup-v2 service")
    cg = Path("/sys/fs/cgroup")/groups[0].lstrip("/")
    memory, swap = (cg/"memory.max").read_text().strip(), (cg/"memory.swap.max").read_text().strip()
    cpu = (cg/"cpu.max").read_text().split()
    need(memory.isdecimal() and 0 < int(memory) <= 1 << 30 and swap == "0"
         and len(cpu) == 2 and all(x.isdecimal() for x in cpu)
         and 0 < int(cpu[0]) <= int(cpu[1]), "1GiB, zero swap, at most one CPU")
    result = {"path": groups[0], "memory_max_bytes": int(memory),
              "swap_max_bytes": 0, "cpu_max": cpu, "not_RLIMIT_AS": True}
    for name in ("memory.current", "memory.peak", "memory.events", "cpu.stat", "cgroup.procs"):
        path = cg/name
        if path.exists():
            result[name] = path.read_text()[:8192]
    return result


def resource_state():
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3)
         and sys.byteorder == "little" and platform.machine() == "x86_64"
         and str(Path(sys.executable).resolve()) == PYTHON, "fixed desktop interpreter")
    group = cgroup_snapshot()
    need(os.nice(0) <= 15, "nice cannot be raised")
    os.nice(15-os.nice(0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    limits = {"cpu": lower_limit(resource.RLIMIT_CPU, 480, 481),
              "core": lower_limit(resource.RLIMIT_CORE, 0, 0),
              "file": lower_limit(resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
              "nofile": lower_limit(resource.RLIMIT_NOFILE, 128, 128),
              "address_space_unchanged": list(resource.getrlimit(resource.RLIMIT_AS))}
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 576-(time.monotonic()-START)))
    return {"cgroup_initial": group, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "rlimits": limits, "python": sys.version,
            "platform": platform.platform(), "libc": platform.libc_ver(),
            "same_version_is_not_backend_bit_identity": True}


def output_caps():
    caps = {f"graphs/column_{i:02d}.json.gz": 4 << 20 for i in range(22)}
    caps.update({"evidence/catalog_hidden_J_"+name+".json.gz": 1 << 20 for name in ("p64", "all_A")})
    caps.update({"RESULT.json": 1 << 20, "source.original.py": 65536,
        "input.original.json": 65536, "source_manifest.json": 65536,
        "input_admission.json": 262144, "verification.json": 262144,
        "runtime_resources.json": 131072, "process_receipt.json": 131072,
        "ARTIFACT_MANIFEST.json": 131072})
    caps.update({"source_originals/"+name+".py": 65536 for name in SOURCE_GIT})
    need(len(caps) == 44 and sum(caps.values()) == 97255424 < LIMIT, "frozen44 file cap sum")
    return caps


class Output:
    def __init__(self, root):
        self.root = plain_path(root)
        self.root.mkdir(parents=False, exist_ok=False, mode=0o700)
        self.files, self.bytes, self.caps = {}, 0, output_caps()

    def write(self, name, raw, final=False):
        if not final:
            check()
        need(name in self.caps and name not in self.files and type(raw) is bytes
             and len(raw) <= self.caps[name], "bounded exact create-only namespace")
        need(self.bytes+len(raw) <= (LIMIT if final else LIMIT-RESERVE), "whole output cap")
        path = plain_path(str(self.root/name))
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            need(stream.write(raw) == len(raw), "complete write")
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            actual = stream.read(self.caps[name]+1)
        need(actual == raw and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
             and stamp(info) == stamp(path.lstat()), "complete output readback")
        row = {"name": name, **identity(raw)}
        self.files[name] = row
        self.bytes += len(raw)
        return row

    def json(self, name, value, final=False):
        return self.write(name, canonical(value), final)

    def graph(self, index, graph, encoded):
        check()
        need(type(index) is int and 0 <= index < 22 and type(encoded) is bytes
             and len(encoded) <= 12 << 20, "complete bounded decoded graph")
        packed = gzip.compress(encoded, compresslevel=1, mtime=0)
        need(len(packed) <= 4 << 20, "unchanged physical FSIZE cap")
        decoder = zlib.decompressobj(31)
        decoded = decoder.decompress(packed, (12 << 20)+1)
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
             and decoded == encoded, "single-member complete graph CRC and raw equality")
        del decoded, decoder
        row = self.write(f"graphs/column_{index:02d}.json.gz", packed)
        row["decoded"] = identity(encoded)
        row["encoding"] = "gzip-level1-mtime0-single-member"
        return {"domain": graph["domain"], "policy_root_key_hex": graph["policy_root_key_hex"],
                "private_column_id": graph["tree"]["controller"]["private_column_id"], **row}

    def seal(self, complete):
        actual, total = set(), 0
        for base, dirs, files in os.walk(self.root, followlinks=False):
            for d in dirs:
                need(not (Path(base)/d).is_symlink(), "no output symlink")
            for name in files:
                path = plain_path(str(Path(base)/name))
                rel = path.relative_to(self.root).as_posix()
                need(rel in self.files and rel not in actual, "all output files were fully recorded")
                row = self.files[rel]
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
                with os.fdopen(fd, "rb") as stream:
                    a = os.fstat(stream.fileno()); raw = stream.read(self.caps[rel]+1)
                    b = os.fstat(stream.fileno())
                need(stamp(a) == stamp(b) == stamp(path.lstat()) and a.st_nlink == 1
                     and stat.S_ISREG(a.st_mode) and identity(raw) == {k: row[k] for k in ("bytes","sha256","git_blob")},
                     "actual namespace lengths and full SHA remain equal")
                actual.add(rel); total += len(raw)
        need(actual == set(self.files) and total == self.bytes <= LIMIT, "complete observed output inventory")
        if complete:
            need(actual == set(self.caps), "all44 required outputs")
        return {"observed_files": len(actual), "observed_bytes": total}

def admit(spec, source, stdin):
    need(spec["schema"] == "hepta.fixed677d.promise-tree-desktop-input.v1"
         and spec["task_root"] == TASK and spec["source_path"] == TASK+"/runner.py"
         and spec["output_root"] == TASK+"/run_01" and spec["bank_root"] == TASK+"/bank"
         and spec["current_checkpoint"] == CHECKPOINT and spec["floor_checkpoint"] == FLOOR_CHECKPOINT
         and spec["output_caps"] == output_caps(), "fixed controller execution scope")
    need(spec["limits"] == {"work_wall_seconds": 576, "publication_alarm_seconds": 590,
        "service_runtime_seconds": 595, "cpu_soft_seconds": 480, "cpu_hard_seconds": 481,
        "memory_bytes": 1073741824, "swap_bytes": 0, "cpu_quota_percent": 100,
        "nice": 15, "output_bytes": LIMIT, "reserve_bytes": RESERVE,
        "dependency_work_wall_seconds_from_source_start": 100,
        "dependency_need_functions_unchanged": True}, "frozen resource profile")
    need(spec["schedule"] == {"conditional_column_trees": 22, "initial_calls": 22,
        "generation_head_calls": 1672, "generation_decodes": 1672, "input_target_decodes": 64,
        "reference_policy_calls": 198, "advance_calls": 176, "controller_act_calls": 990,
        "controller_observe_calls": 176, "terminal_calls": 1606,
        "new_entropy_calls": 0, "new_exp_log_DP_LP_calls": 0,
        "recursive_evaluator_calls_during_physical_generation": 0,
        "pre_forward_catalogue_evaluations": 2, "pre_forward_R_aggregate_cap": 864,
        "actual_event_records": 2794, "actual_visibility": "hidden_J",
        "actual_probability_mode": "unknown_preaction_error_rate"},
        "fixed complete support enumeration")
    need(set(spec["sources"]) == set(SOURCE_GIT) and set(spec["data"]) == set(DATA_GIT),
         "only eleven modules and seven original data inputs")
    inputs = {}
    for name, git in SOURCE_GIT.items():
        row = spec["sources"][name]
        need(row["path"] == TASK+"/sources/"+name+".py" and row["git_blob"] == git,
             "fixed source role and relative location")
        inputs["source:"+name] = read_fixed(row, "source:"+name, 65536)
    for name, git in DATA_GIT.items():
        row = spec["data"][name]
        expected = (TASK+"/archives/originals_59_failed_prefix.zip.xz" if name == "archive"
                    else PRIOR+"/run_01/ARTIFACT_MANIFEST.json" if name == "real_tree_manifest"
                    else TASK+"/data/"+name+".json")
        need(row["path"] == expected and row["git_blob"] == git, "fixed original data role")
        inputs[name] = read_fixed(row, "data:"+name)
    need(set(spec["assembly"]) == set(ASSEMBLY_GIT) and set(spec["saved_bulk"]) == set(SAVED_BULK),
         "complete saved-menu admission evidence")
    for name, git in ASSEMBLY_GIT.items():
        row = spec["assembly"][name]
        need(row["path"] == TASK+"/evidence/assembly_"+name+".json" and row["git_blob"] == git,
             "fixed successful assembler evidence")
        inputs["assembly:"+name] = read_fixed(row, "assembly:"+name, 262144)
    manifest = parse(inputs["assembly:manifest"])
    indexed = {r["name"]: r for r in manifest["files"]}
    need(manifest["schema"] == "hepta.fixed677d.promise-staged-menu-assembly.v3.manifest"
         and manifest["complete"] is True and len(indexed) == len(manifest["files"]) == 12
         and manifest["success_file_count"] == 13 and manifest["original_one_shot_exit_code"] == 2,
         "complete independently checked staged menu preserves old exit2")
    for role, name in (("report", "REPORT.json"), ("receipt", "RECEIPT.json")):
        need(identity(inputs["assembly:"+role]) == {k: indexed[name][k] for k in ("bytes","sha256","git_blob")},
             "assembler receipt and report are manifest originals")
    need(indexed["source.original.py"]["git_blob"] == "b9c2a539d8baca32153335a020ae13c67b6345f4"
         and indexed["input.original.json"]["git_blob"] == "5b105e29c3446867f6dedde2a452f7d619ccf7b1",
         "fixed assembler source and input")
    report, receipt = parse(inputs["assembly:report"]), parse(inputs["assembly:receipt"])
    normal = parse(inputs["assembly:normal"])
    need(report["status"] == "STAGED_SAVED_MENU_ASSEMBLED" and report["complete"] is True
         and report["unique_assembled_menu"] == {"catalogs":4,"events":11176,"gzip_files":8,"replays":88}
         and report["all_quality_and_posterior_physical_towers"] is True
         and receipt["complete"] is True and receipt["program_exit_code"] == 0
         and normal["root_is_sole_launcher"] is True and normal["terminal"]["exit_code"] == 0,
         "actual positive saved-menu gate")
    terminal_lines = normal["terminal"]["output"].splitlines()
    terminal = parse(terminal_lines[-1])
    need(terminal["complete"] is True and terminal["namespace_verified"] is True
         and terminal["files"] == 13 and terminal["bytes"] == 5780435
         and normal["process"]["source"]["git_blob"] == indexed["source.original.py"]["git_blob"]
         and normal["process"]["input"]["git_blob"] == indexed["input.original.json"]["git_blob"],
         "normal exit and final namespace match actual prepared identity")
    for role, (name, git) in SAVED_BULK.items():
        row = spec["saved_bulk"][role]
        need(row["path"] == TASK+"/data/saved_menu/"+name and row["git_blob"] == git
             and {k:row[k] for k in ("bytes","sha256","git_blob")} ==
                 {k:indexed[name][k] for k in ("bytes","sha256","git_blob")}
             and type(row["decoded"]["bytes"]) is int and row["decoded"]["bytes"] <= 12 << 20,
             "same complete published bulk and bounded decoded pin")
        inputs["saved_bulk:"+role] = read_fixed(row, "saved_bulk:"+role)
    old_manifest = parse(inputs["real_tree_manifest"])
    old_rows = {r["name"]:r for r in old_manifest["files"]}
    need(old_manifest["complete"] is True and old_manifest["expected_success_file_count_including_manifest"] == 38
         and len(spec["graphs"]) == 22 and sum(r["bytes"] for r in spec["graphs"]) == 45538452,
         "all22 previously generated graphs")
    for index, row in enumerate(spec["graphs"]):
        member = f"graphs/column_{index:02d}.json"
        need(row["path"] == PRIOR+"/run_01/"+member and row["member"] == member
             and {k:row[k] for k in ("bytes","sha256","git_blob")} ==
                 {k:old_rows[member][k] for k in ("bytes","sha256","git_blob")},
             "original conditional graph identity and ordering")
        inputs["graph:"+str(index)] = read_fixed(row, "graph:"+str(index))
    need(spec["bank_files"]["path"] == TASK+"/BANK_FILES.json"
         and spec["runtime_lock"] == {"path": TASK+"/evidence/runtime_lock.original.json",
            "bytes": 2971, "sha256": LOCK_SHA}, "fixed bank table and provenance")
    bank = parse(read_fixed(spec["bank_files"], "bank_files", 65536))
    need(len(bank) == 73 and sum(x["bytes"] for x in bank.values()) == 925649
         and bank["BANK_MANIFEST.json"]["sha256"] == "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c",
         "train73 only and original manifest")
    for name, row in bank.items():
        need(not name.startswith("/") and ".." not in Path(name).parts and "\\" not in name,
             "relative bank file name")
        read_fixed({"path": TASK+"/bank/"+name, **row}, "bank:"+name)
    read_fixed(spec["runtime_lock"], "runtime_lock", 4096)
    python = {"path": PYTHON, "bytes": 8014048, "sha256": PY_SHA}
    read_fixed(python, "python_executable", 16 << 20)
    path = plain_path(TASK+"/environment.json")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 65536,
             "bounded stage environment record")
        raw = stream.read(65537); after = os.fstat(stream.fileno())
    need(stamp(before) == stamp(after) == stamp(path.lstat()), "stable observed staging identity")
    read_fixed({"path": str(path), **identity(raw)}, "stage_environment", 65536)
    environment = parse(raw)
    need(environment["complete"] is True and environment["python_resolved"] == python
         and environment["runner_sha256"] == sha(source) and environment["input_sha256"] == sha(stdin)
         and environment["installation_performed"] is False
         and environment["runtime_lock_sha256"] == LOCK_SHA, "normal staged runtime binding")
    return inputs, environment


def import_fixed(spec, inputs, out):
    loaded = {}
    for name in SOURCE_GIT:
        raw, item = inputs["source:"+name], spec["sources"][name]
        need(name not in sys.modules, "no prior module with same public name")
        out.write("source_originals/"+name+".py", raw)
        module = types.ModuleType(name)
        module.__file__ = item["path"]
        sys.modules[name] = module
        exec(compile(raw, item["path"], "exec"), module.__dict__)
        loaded[name] = module
        if name in ("dyadic64_controller", "recursive_event_ndu"):
            need(module.START is None, "dependency clock not previously initialized")
            module.START = START
        if name == "promise_event_compiler":
            need(module.WORK_GUARD is None, "declared compiler guard not already replaced")
            module.WORK_GUARD = check
    out.json("source_manifest.json", {"sources": spec["sources"],
        "source_module_main_functions_called": False, "old_worker_run_or_propose_called": False,
        "entrypoint": "promise_cohort_caller.build_verified_cohort",
        "dependency_clock_bound_once_to_driver_source_start": True,
        "dependency_need_functions_modified": False,
        "dependency_work_wall_seconds": 100,
        "operator_reference_policy_is_not_operative_counts": True})
    return loaded


def postread():
    for label, row in list(READS.items()):
        read_fixed(row, label, max(4 << 20, row["bytes"]))


def run(spec, source, stdin, out, resources):
    inputs, environment = admit(spec, source, stdin)
    out.json("input_admission.json", {"schema": "hepta.fixed677d.promise-tree-input-admission.v1",
        "complete": True, "full_byte_inputs": READS.copy(), "environment": environment,
        "no_development_payloads": True, "current_checkpoint": CHECKPOINT,
        "floor_checkpoint": FLOOR_CHECKPOINT, "original_failed59_keeps_its_failed_status": True})
    # Actual imports only occur in the separately authorized normal science process.
    import torch
    need(torch.__version__ == "2.14.1+cpu" and torch.get_default_dtype() == torch.float32,
         "declared original CPU Torch version and F32 dtype")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    need(torch.get_num_threads() == torch.get_num_interop_threads() == 1, "one Torch worker")
    resources["torch"] = {"version": torch.__version__, "num_threads": torch.get_num_threads(),
        "interop_threads": torch.get_num_interop_threads(), "default_dtype": str(torch.get_default_dtype()),
        "configuration": torch.__config__.show(), "grad_enabled_before_tree": torch.is_grad_enabled(),
        "no_backend_identity_inferred_from_version": True}
    loaded = import_fixed(spec, inputs, out)
    check()
    REPORT["scientific_start_attempts"] = 1
    graph_inputs = [(inputs["graph:"+str(i)], {"path": row["member"],
        **{k:row[k] for k in ("bytes","sha256","git_blob")}}) for i, row in enumerate(spec["graphs"])]
    saved_bulk = {role: (inputs["saved_bulk:"+role], row) for role, row in spec["saved_bulk"].items()}
    result = loaded["promise_cohort_caller"].build_verified_cohort(
        spec["bank_root"], inputs["archive"], inputs["controller"],
        inputs["public_mapping"], inputs["feature_mapping"], inputs["exp_cache"],
        inputs["audit"], graph_inputs, saved_bulk, out.graph)
    check()
    need(result["status"] == "COMPLETE_FIXED_COLUMN_PROMISE_FORWARD_LAWS" and result["full_trees"] == 22
         and result["weights_updated"] is False and result["acceptance_or_deployment"] is False
         and len(result["graphs"]) == 22 and len(result["root_laws"]) == 16,
         "complete fixed caller result")
    references = result["graphs"]
    need([r["name"] for r in references] == [f"graphs/column_{i:02d}.json.gz" for i in range(22)]
         and all(out.files[r["name"]]["decoded"] == r["decoded"] for r in references),
         "all22 complete streamed graphs and decoded identities")
    for role in ("p64", "all_A"):
        out.write("evidence/catalog_hidden_J_"+role+".json.gz", inputs["saved_bulk:"+role])
    result["saved_menu_admission"] = {name: identity(inputs["assembly:"+name]) for name in ASSEMBLY_GIT}
    result["actual_preaction_source_cost"] = None
    result["deployment_accepted"] = False
    result["scope"] = "22 real hidden-J unknown-rate conditional forward laws and promise views; no source-law or deployment claim"
    postread()
    end = cgroup_snapshot()
    start = resources["cgroup_initial"]
    need(all(end[k] == start[k] for k in ("path","memory_max_bytes","swap_max_bytes","cpu_max")),
         "same dedicated cgroup and hard limits at completion")
    resources["cgroup_final"] = end
    resources["grad_enabled_after_tree"] = torch.is_grad_enabled()
    out.json("runtime_resources.json", resources)
    out.json("RESULT.json", result)
    REPORT.update(complete_forward_laws=True, complete_trees=22, root_laws=16,
        promise_values_installed=True, complete_actual_event_records=2794,
        other_three_T_profiles_reexecuted=False,
        completed_schedule=result["actual_head_outputs"],
        partial_call_counts_on_failure_are_not_inferred=True,
        actual_preaction_source_cost=None, current_checkpoint=CHECKPOINT,
        floor_checkpoint=FLOOR_CHECKPOINT, source_postimages_equal=True,
        full_input_postimages_equal=True, output_graphs=references)


def main():
    out, code = None, 1
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--source-sha256", required=True)
        parser.add_argument("--input-sha256", required=True)
        args = parser.parse_args()
        resources = resource_state()
        stdin = sys.stdin.buffer.read(65537)
        need(len(stdin) <= 65536 and sha(stdin) == args.input_sha256, "frozen complete stdin")
        spec = parse(stdin)
        need(sys.argv[0] == TASK+"/runner.py" == spec["source_path"], "fixed entrypoint")
        path = plain_path(spec["source_path"])
        source = read_fixed({"path": str(path), "bytes": path.lstat().st_size,
                             "sha256": args.source_sha256}, "driver_source", 65536)
        out = Output(spec["output_root"])
        out.write("source.original.py", source)
        out.write("input.original.json", stdin)
        run(spec, source, stdin, out, resources)
        need(set(out.files) == set(out.caps)-{"verification.json","process_receipt.json","ARTIFACT_MANIFEST.json"},
             "all41 full outputs before three final records")
        out.seal(False)
        REPORT["complete"] = True
        code = 0
    except BaseException as exc:
        REPORT.update(complete=False, exception_type=type(exc).__name__, exception=str(exc)[:2048],
            traceback=traceback.format_exc()[-8192:],
            failure_status="UNKNOWN_RESOURCE" if isinstance(exc, (Limited, MemoryError, OSError, TimeoutError))
                           or (type(exc).__name__ == "Unknown" and str(exc) == "work_deadline")
                           else "UNVERIFIED_INPUT_OR_FORWARD_PREFIX")
    finally:
        # Publication stays inside the original 590s/595s hard service window.
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 590-(time.monotonic()-START)))
        REPORT.update(program_exit_code=code, wall_seconds=time.monotonic()-START,
            cpu_seconds=time.process_time()-CPU_START,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            normal_outer_terminal_independently_required=True, scientific_source_not_retried=True)
        try:
            if out is not None:
                prefix = out.seal(False)
                REPORT["prefix_inventory"] = prefix
                out.json("verification.json", REPORT, True)
                out.json("process_receipt.json", {"schema": "hepta.fixed677d.promise-tree-receipt.v1",
                    "complete": REPORT["complete"], "program_exit_code": code,
                    "deployment_accepted": False, "expected_success_files_including_manifest": 44,
                    "dependency_work_wall_seconds_from_source_start": 100,
                    "dependency_need_functions_unchanged": True,
                    "output_limit_bytes": LIMIT, "bytes_before_receipt": out.bytes,
                    "complete_files_before_receipt": list(out.files.values()),
                    "wall_seconds": time.monotonic()-START, "cpu_seconds": time.process_time()-CPU_START,
                    "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                    "separate_launcher_not_charged_to_scientific_cgroup": True,
                    "external_normal_terminal_required": True, "snapshot_atomicity_claimed": False}, True)
                out.json("ARTIFACT_MANIFEST.json", {"schema": "hepta.fixed677d.promise-tree-manifest.v1",
                    "complete": REPORT["complete"], "manifest_excludes_itself": True,
                    "files": list(out.files.values()), "total_before_manifest": out.bytes,
                    "expected_success_file_count_including_manifest": 44,
                    "source_input_and_archive_originals_are_external": True}, True)
                out.seal(REPORT["complete"])
        except BaseException as exc:
            code = 2
            print(json.dumps({"status": "UNKNOWN_PUBLICATION_PREFIX", "complete": False,
                "exception_type": type(exc).__name__, "reason": str(exc)[:1024]}), flush=True)
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps({"schema": REPORT["schema"], "complete": REPORT["complete"] and code == 0,
            "program_exit_code": code, "deployment_accepted": False,
            "failure_type": REPORT.get("exception_type")}, sort_keys=True), flush=True)
    raise SystemExit(code)


if __name__ == "__main__":
    main()

