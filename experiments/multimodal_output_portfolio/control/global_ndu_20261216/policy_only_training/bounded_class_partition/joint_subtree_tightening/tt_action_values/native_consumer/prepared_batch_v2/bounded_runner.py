"""One bounded native/VM consumption of the immutable completed TT q artifact."""
import time
START = time.monotonic()
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import traceback
import types

PINS = {
    "upstream_bundle.json": {"bytes":780259,"sha256":"a3480590f3461fda3e5aa48bf49a6026f620ce8b0a17e39b9dbbab7e350f836a","git_blob":"6eeec3d60281c507b3676241b2682a7367f70e41"},
    "bounded_odds_r20085_b1000.hia": {"bytes":9721,"sha256":"da8d31b37fa81301be98aa6430991854d3bf4755f0f942f90b24324312c8eb40","git_blob":"646831e46590d1f0227797e5baaa204a7b9b0724"},
    "bounded_odds_r20085_b1000.core.json": {"bytes":61089,"sha256":"6d3a2d8ebf56621fe237efc26eacfd21a8dc6ff0c674e4dee05f89a86256165f","git_blob":"e7f4d4500d03a5e6a217069542437dadcb397f43"},
    "bounded_odds_r20086_b1000.hia": {"bytes":9721,"sha256":"53dd1da0252b0c64a4fb2a686b8c2b1acf3dbdc33d1a150c96a468086e9414e1","git_blob":"8b791f795741f50a4e36a4d1d761c2053df18abe"},
    "bounded_odds_r20086_b1000.core.json": {"bytes":61089,"sha256":"e90bea4fbe35ceed06cc0193fb80210c21c4871e646f10dba2991f40239f392a","git_blob":"2f6d7473d723f0fbac49021face737df4386b767"},
    "rational_odds_oracle.py": {"bytes":6430,"sha256":"d2b13dbfdb30eeee3048d7b875b69c36a8bd416ca4e795b1be3eb16b719d0994","git_blob":"e335a8eed002888d9738c77beadea55c263623a6"},
    "frozen_native_host.py": {"bytes":21417,"sha256":"cc6834cdeb253470d24539ebab0d1388b47ae4439e5aa061153188b79d5103b7","git_blob":"3cd3cb5f164f874353d55e78fa98ab8249f01dde"},
    "tt_native_requests.py": {"bytes":11068,"sha256":"d1dcbd8febf2371105debf1efd3db0f64caf359cd7baa27c1178e7fbec8cf6af","git_blob":"32882015cf66cdcf6ad7a1299f6af5529c0d5533"},
    "TT_PRODUCER_SOURCE_MANIFEST.json": {"bytes":3327,"sha256":"dd074629c1e481196c722cbfc2d90c79475d09f8a87c1cf603db36aa5732c684","git_blob":"b68b3bc2fe763a9e14c1ec5e01a5bfaf7f9eb66c"},
    "TT_ORIGINAL_INPUT_INDEX.json": {"bytes":3690,"sha256":"ae3618917692a808ffb96ac2523b354d752837a42fae38c20b0d05eb0b8b7dea","git_blob":"3ef4bcd259ab43180c7bfb4d5247076fbd4f9112"},
    "consume_tt_native.py": {"bytes":15150,"sha256":"78886ac67078f4c5aa07a0a76236c14fe7e33056b539c94b282bf56de47161a9","git_blob":"a6db95dc0138cc784be165ef6aa25f06eed752e6"},
    "frozen_phase.py": {"bytes":5614,"sha256":"20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71","git_blob":"b6e6ffa8e1fad77d9f23b217582d38409198567e"},
    "PROTOCOL_ZH.md": {"bytes":5068,"sha256":"c1d832d08ebdd331bb0a888bedd08a0535b96c1661dd1904fac0bb8a57e9bcc2","git_blob":"1f00541754d70c5c0c9cc255a17c1f7b7a43fe84"},
    "TT_ACTUAL_INPUT_INDEX.json": {"bytes":6216,"sha256":"221c6f522e29aa66acf1405bc86e2712b1b0e45f445ea1da2eb968deb63dd78c","git_blob":"ab63af13eaac67db88c3b530bc5dab12de389ade"},
    "artifact_manifest.json": {"bytes":14189,"sha256":"ea8484b23f1ce647d92ff7ff6fc01596ae07dde7cd989b7ba62cce1187ef7be6","git_blob":"addc21c563a45a3e8bf905c6dccc708d7b74664c"},
    "child_receipt.json": {"bytes":16033,"sha256":"d9d8d5caccf2b401185bc996f00abcb399251899212b6cbdcf1ee63ce123b6bb","git_blob":"9ed3f17a2f21c0242ac9a70372889a73b7c30271"},
    "parent_receipt.json": {"bytes":13308,"sha256":"7885bb7cbdbbfa9a3085fe5b837fc86dfa7284f09fb21395f475ee8c91b9442a","git_blob":"478e03b1216cd5350fff269bc46c8bc810d8ff28"},
    "prompt_00.json": {"bytes":44663,"sha256":"32351bbc710f456b34356882f1d66b0b80719dafd76bf47f8875044f7e39087b","git_blob":"36f59b1433e9c462f3ea08e67dd55347b7bdc960"},
    "prompt_01.json": {"bytes":44658,"sha256":"0aa05203aafcce7911d7a6605734432c6a4ad0aef18a7d67b296159fae4b7350","git_blob":"9f466fdba41dd206a04584e83d34fc815335d676"},
    "prompt_02.json": {"bytes":47028,"sha256":"1b3d7497a590c9f5042d19dbd6790d061177d39c739a7dd71addc8667e6ad1e5","git_blob":"301923d67f4af66c8ea52ff045c6e9d727afd6bd"},
    "prompt_03.json": {"bytes":47020,"sha256":"9c954bf30f8c1dd092c75a1d61e906c4f8c540881f10922536e8aafa2c129976","git_blob":"cd0c26e1c5b4a8cc48ca09fc1e2f88156200a24d"},
    "prompt_04.json": {"bytes":44645,"sha256":"e024c61b1a800e934125b909c11b6c43cf35e3a46fe0f518b67f4176037b49e0","git_blob":"76440c19bbffe45a42ee520a853ee3da7bc6f278"},
    "prompt_05.json": {"bytes":44641,"sha256":"93226fb89e61d2ff8a857cff6b1f69b050a413f1bed810ec15779081c47ed059","git_blob":"9e495c3351818cbf34b80e19de85ebbfea6b438f"},
    "prompt_06.json": {"bytes":47022,"sha256":"b428f2c7165960acc8de231a735c90b35d464666db87b789c1f3a2ac619a1145","git_blob":"aca3574ef7c59079793f4566aa9bc02a0e4d992c"},
    "prompt_07.json": {"bytes":47037,"sha256":"0f12030da781b6f440880aae2fcbf06cacb69e4c49d026eaa9f106251c7ae843","git_blob":"bea2885f4f34cdf912854867ee75c566cb967e3f"},
    "prompt_08.json": {"bytes":47039,"sha256":"3f234c5aace715971d122cdb236d0871ae75aaf758dcdd08871901461dbf4b0b","git_blob":"6b00bdf3d580e8d0fdc7e60cade90c99d4cfb0cd"},
    "prompt_09.json": {"bytes":47039,"sha256":"220d794b75949d9fde5f9f73b56e77821d23fa7ab0beade10efcf8af3aa8f55a","git_blob":"52115ac455b564a2f2bf045ca4a8fe54e579995c"},
    "prompt_10.json": {"bytes":44437,"sha256":"c986a9d29281b422342e3056c7b7f9f720eb4a318ae565a16004f16dad1c15f3","git_blob":"529571742758431bc8d394fcdae33e18096655d1"},
    "prompt_11.json": {"bytes":44440,"sha256":"b3ba3606b49da63d1acacab930ff10c8a2f6abbcf5c1d89b65964afbb055a9ba","git_blob":"57ea833ccf20f651824daf7828b49b2e15679dfe"},
    "prompt_12.json": {"bytes":47031,"sha256":"5a7ed75fe3ade78cf57aa206f4604abf73b26aa05e4d6d4ecc8e1b308a25a594","git_blob":"ae0940985933a9a266c7e0985afa058df650535d"},
    "prompt_13.json": {"bytes":47037,"sha256":"c0f5fe001f4f0f625d65879e6684df118a970131445d2a5cdaf4fad9aa5be7f3","git_blob":"5c0c18b5074e3092132bf7b8f8c82cbc20bc62fd"},
    "prompt_14.json": {"bytes":44436,"sha256":"af6a195ba0091a363ac22c6ab188115bae1ba3150f5a9610e606b04d03bc11fa","git_blob":"eb0d45bdb97a011c0c814982044c24aca1ded098"},
    "prompt_15.json": {"bytes":44437,"sha256":"49e6677194bae46a211b0e318bf08686857d549ef8b36bc17e6951d60782a295","git_blob":"cee6db98c4c9259d74fc85fd59d35dd74bac619f"},
    "result.json": {"bytes":9489,"sha256":"f6a1e366e09a00e85baaa0d50f3dc8aaeaf6279d8c75078c483d8fd035e25104","git_blob":"bc064cdd5da7022a777c3baefe242cb3f1deb8c2"},
    "prepared_scalar_batch.py": {"bytes":5260,"sha256":"ada2c47ccc7d4d7b19c14da636841912698c8f8a4f20172d446d3e5e4c20437d","git_blob":"8fc44f4a2376ffce497b4a1b90c43a18ce4c32fe"}
}
WALL = 60.0
TOTAL = 8 << 20
FINAL_CAP = 256 << 10
AS_LIMIT = 256 << 20


def require(ok, text):
    if not ok:
        raise ValueError(text)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, expected=None, cap=2 << 20):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 <= st.st_size <= cap,
            "bounded ordinary single-link input required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        raw = f.read(cap + 1)
        end = os.fstat(f.fileno())
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(len(raw) <= cap and key(st) == key(end) == key(path.lstat()), "file changed while read")
    if expected is not None:
        require(identity(raw) == expected, "pinned source bytes differ: " + path.name)
    return raw


def json_bytes(value, cap=FINAL_CAP):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= cap, "metadata publication cap")
    return raw


def write(path, raw, replace=False):
    with path.open("wb" if replace else "xb") as f:
        f.write(raw)


def cpu_state():
    a = resource.getrusage(resource.RUSAGE_SELF)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"parent_cpu_seconds": a.ru_utime + a.ru_stime,
            "reaped_descendant_cpu_seconds": b.ru_utime + b.ru_stime,
            "total_observed_cpu_seconds": a.ru_utime + a.ru_stime + b.ru_utime + b.ru_stime,
            "parent_maxrss_bytes": a.ru_maxrss * 1024,
            "reaped_child_maxrss_bytes": b.ru_maxrss * 1024}


def configure():
    require(sys.platform == "linux" and platform.machine().lower() in ("x86_64", "amd64"),
            "Linux x86-64 required")
    require(platform.python_version() == "3.12.16" and sys.flags.isolated == 1
            and sys.flags.optimize == 0 and sys.dont_write_bytecode, "isolated pinned Python required")
    require(not any(k.startswith("HEPTA_") for k in os.environ), "Hepta helper selections must be absent")
    require(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_LIBRARY_PATH"),
            "loader override outside profile")
    allowed = os.sched_getaffinity(0)
    require(bool(allowed), "empty CPU affinity")
    os.sched_setaffinity(0, {min(allowed)})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    resource.setrlimit(resource.RLIMIT_AS, (AS_LIMIT, AS_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (TOTAL, TOTAL))
    state = {"affinity": sorted(os.sched_getaffinity(0)),
             "nice": os.getpriority(os.PRIO_PROCESS, 0), "python": platform.python_version(),
             "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
             "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
             "rlimit_core": list(resource.getrlimit(resource.RLIMIT_CORE)),
             "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
    require(len(state["affinity"]) == 1 and state["nice"] == 15, "actual scheduler limits")
    return state


def child_mode(args):
    require(sys.platform == "linux" and args.expected_parent > 1, "Linux child guardian")
    self_raw = read(Path(__file__).resolve())
    require(hashlib.sha256(self_raw).hexdigest() == args.runner_sha256, "child launcher source")
    libc = ctypes.CDLL(None, use_errno=True)
    require(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0
            and os.getppid() == args.expected_parent, "parent-death guardian")
    os.execv(sys.executable, [sys.executable, "-I", "-B",
        str(args.sources / "consume_tt_native.py"), "--root", str(args.sources),
        "--actual-inputs", str(args.sources), "--input-index", str(args.sources / "TT_ACTUAL_INPUT_INDEX.json"),
        "--input-index-sha256", PINS["TT_ACTUAL_INPUT_INDEX.json"]["sha256"],
        "--worker-sha256", PINS["consume_tt_native.py"]["sha256"],
        "--output", str(args.output), "--remaining-seconds", str(args.remaining_seconds)])
    raise RuntimeError("exec unexpectedly returned")


def inventory(root):
    rows, total = {}, 0
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink(), "output symlink")
        if p.is_dir():
            continue
        name = p.relative_to(root).as_posix()
        if name in ("artifact_manifest.json", "runner_receipt.json"):
            continue
        raw = read(p, cap=TOTAL)
        rows[name] = identity(raw)
        total += len(raw)
        require(total <= TOTAL - 2 * FINAL_CAP, "output payload reservation exceeded")
    return {"schema": "hepta.tt-actual-native.artifact-inventory.v1", "files": rows,
            "payload_bytes": total, "reserved_final_metadata_bytes": 2 * FINAL_CAP,
            "downloaded_artifact_verified": False}


def wire_u64(text):
    require(type(text) is str and 1 <= len(text) <= 20 and text.isascii()
            and text.isdigit() and (len(text) == 1 or text[0] != "0"),
            "canonical decimal word required")
    value = int(text)
    require(value < 1 << 64, "decimal word outside u64")
    return value


def validate(result, case_path, snapshot):
    require(result["schema"] == "hepta.teacher.tt-actual-q-native.prepared.v1" and result["passed"] is True
            and result["accepted"] is False and result["Q_recomputed"] is False
            and result["old_cohort_replayed"] is False and result["old_cohort_calls_attempted"] == 0,
            "actual TT native comparison failed or changed scope")
    for name in ("native_calls", "vm_calls", "native_call_attempts", "vm_call_attempts",
                 "vm_lossless_reconstructions"):
        require(type(result[name]) is int and result[name] == 2304, "actual fixed totals")
    require(result["prepared_factory_admissions"] == 2, "two actual prepared factory admissions")
    for name in ("LP_calls", "CDF_calls", "actor_calls", "RNG_calls"):
        require(type(result[name]) is int and result[name] == 0, "forbidden new work")
    require(result["scope"] == {"same_original1152_states": True, "all_inputs_machine_proof": False,
        "safe_core_refinement_proved": False, "shared85_representability_verified": False,
        "global_NDU_optimality_verified": False, "F64_physical_sampling_error_verified": False,
        "policy_update_executed": False, "immutable_prepared_batch": True}, "finite same-data scope")
    index = json.loads(read(snapshot / "TT_ACTUAL_INPUT_INDEX.json", PINS["TT_ACTUAL_INPUT_INDEX.json"]))
    input_pins = index["files"]
    core_names = ("upstream_bundle.json", "rational_odds_oracle.py", "frozen_native_host.py",
        "bounded_odds_r20085_b1000.hia", "bounded_odds_r20085_b1000.core.json",
        "bounded_odds_r20086_b1000.hia", "bounded_odds_r20086_b1000.core.json",
        "tt_native_requests.py", "TT_PRODUCER_SOURCE_MANIFEST.json", "TT_ORIGINAL_INPUT_INDEX.json",
        "consume_tt_native.py", "prepared_scalar_batch.py")
    require(result["source_before"] == result["source_after"] == {n: PINS[n] for n in core_names}
            and result["input_after"] == input_pins, "actual immutable source/data closure")
    admitted = result["input_admission"]
    require(admitted["input_index"] == PINS["TT_ACTUAL_INPUT_INDEX.json"]
            and admitted["input_files"] == input_pins and admitted["states"] == 1152
            and admitted["requests"] == admitted["prefix_checks"] == 2304
            and admitted["producer_manifest"] == PINS["TT_PRODUCER_SOURCE_MANIFEST.json"]
            and admitted["original_physical_input_index"] == PINS["TT_ORIGINAL_INPUT_INDEX.json"]
            and all(admitted[k] is False for k in ("q_LP_recomputed", "CDF_recomputed",
                                                   "tau_log_recomputed", "accepted")),
            "original data admission not complete")
    bundle = json.loads(read(snapshot / "upstream_bundle.json", PINS["upstream_bundle.json"]))
    upstream_pins = {f["path"]: {k: f[k] for k in ("bytes", "sha256", "git_blob")} for f in bundle["files"]}
    require(result["upstream_after"] == upstream_pins and len(upstream_pins) == 56
            and len(result["loaded_modules"]) > 0, "actual imported upstream closure")
    for item in result["loaded_modules"].values():
        require({k: item[k] for k in ("bytes", "sha256", "git_blob")} == upstream_pins[item["path"]],
                "loaded module identity")
    prompts = [json.loads(read(snapshot / ("prompt_%02d.json" % p), input_pins["prompt_%02d.json" % p]))
               for p in range(16)]
    rows = read(case_path).splitlines()
    require(len(rows) == 2304 and len(result["variants"]) == 2, "complete original request rows")
    output, templates = case_path.parent, []
    for variant, (a, role) in zip(result["variants"], (("20086", "optimistic_Rhi"), ("20085", "feasible_Rlo"))):
        export = "bounded_odds_r" + a + "_b1000"
        require(variant["export"] == export and variant["role"] == role
                and variant["odds_numerator"] == a and variant["odds_denominator"] == "1000"
                and all(variant[k] == 1152 for k in ("native_calls", "vm_calls", "native_call_attempts",
                    "vm_call_attempts", "vm_lossless_reconstructions")), "actual per-variant counts")
        require(variant["build"]["status"] == "native_emitted_not_executed"
                and variant["build"]["claims"]["backend_refinement_proved"] is False
                and variant["build"]["claims"]["self_hosted"] is False, "unchanged ordinary backend scope")
        raw = read(output / (export + ".vm_template.json"), variant["vm_template_identity"])
        template = json.loads(raw)
        require(template == variant["vm_template"] and "result" not in template and "values" not in template
                and template["schema"] == "hepta.hia.program-execution.v1"
                and template["status"] == "returned" and template["function"] == export
                and template["steps"] == "175" and template["word_bits"] == "64"
                and template["source_used"] is False
                and all(wire_u64(x) == 0 for x in template["resources"].values())
                and template["claims"] == {"finite_core_execution": True,
                    "whole_language_soundness_proved": False, "backend_refinement_proved": False}
                and template["program_sha256"] == hashlib.sha256(
                    read(output / (export + ".canonical.json"))).hexdigest(), "complete VM template")
        admission = variant["prepared_admission"]
        require(admission == {"schema": "hepta.tt-prepared-scalar-batch.admission.v1",
            "canonical_bytes": len(read(output / (export + ".canonical.json"))),
            "program_sha256": template["program_sha256"], "input_sha256": template["input_sha256"],
            "factory_full_verifier_admissions": 1, "public_verifier_modified": False,
            "fresh_original_machine_each_call": True, "runtime_result_cache": False},
            "same canonical program, one factory admission and fresh per-case VM")
        templates.append(template)
    for i, raw in enumerate(rows):
        row = json.loads(raw)
        variant, j = divmod(i, 1152)
        p, local = divmod(j, 72)
        gap, n = divmod(local, 8)
        source = prompts[p]["state_records"][local]
        refs, original = source[2], source[3 if variant == 0 else 4]
        column = "lower_word" if variant == 0 else "upper_word"
        q = [prompts[p]["q_catalog"][k][column] for k in refs]
        arguments = q[:3] + ["65535", q[3], "23"]
        require(len(raw) + 1 <= 768 and row["complete"] is True and row["state"] == [p, gap, n]
                and source[:2] == [gap, n]
                and row["role"] == ("optimistic_Rhi" if variant == 0 else "feasible_Rlo")
                and row["arguments"] == arguments and row["expected"] == original,
                "row must be the original fixed request in original order")
        require(len(arguments) == 6 and len(original) == 4, "six inputs and full host tuple")
        tuple(wire_u64(x) for x in arguments)
        numerator, denominator, mask, expected = map(wire_u64, original)
        word = wire_u64(row["native_word"])
        require(word == expected == wire_u64(row["vm_word"]) and (word >> 22) == numerator
                and ((word >> 5) & 131071) == denominator and (word & 31) == mask,
                "actual native/VM/original whole-u64 mismatch")
        rebuilt = dict(templates[variant], result=row["vm_word"], values=[row["vm_word"]])
        canonical = (json.dumps(rebuilt, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        require(hashlib.sha256(canonical).hexdigest() == row["vm_sha256"], "lossless actual VM record SHA")


def parent(args):
    deadline = START + WALL
    receipt = {"schema": "hepta.tt-actual-native.prepared.runner.v1", "passed": False, "child_launches": 0,
               "whole_wall_seconds": WALL, "cleanup_seconds": 2, "actual_execution": True,
               "safe_core_refinement_proved": False, "model_or_training_executed": False,
               "runtime_or_shared_worker_adopted": False, "automatic_retries": 0}
    output = args.output.absolute()
    require(not output.exists() and not output.is_symlink(), "output must be new")
    output.mkdir(parents=False)
    own, raw, snapshot, sources = None, None, None, None
    try:
        receipt["limits"] = configure()
        sources = args.sources.resolve(strict=True)
        require(sources != output and sources not in output.parents and output not in sources.parents,
                "source and output directories must be disjoint")
        self_path = Path(__file__).resolve()
        own = read(self_path)
        require(hashlib.sha256(own).hexdigest() == args.runner_sha256, "trusted runner SHA")
        raw = {name: read(sources / name, pin) for name, pin in PINS.items()}
        require(sum(len(v) for v in raw.values()) + len(own) <= 2 << 20, "source snapshot budget")
        receipt["source_before"] = {name: identity(data) for name, data in raw.items()}
        receipt["runner_before"] = identity(own)
        snapshot = output / "source_snapshot"
        snapshot.mkdir()
        for name, data in raw.items():
            write(snapshot / name, data)
        write(snapshot / "bounded_runner.py", own)
        for name, pin in PINS.items():
            read(snapshot / name, pin)
        require(read(snapshot / "bounded_runner.py") == own, "launcher snapshot")
        phase = types.ModuleType("frozen_native_phase")
        phase.__file__ = str(snapshot / "frozen_phase.py")
        exec(compile(raw["frozen_phase.py"], phase.__file__, "exec", dont_inherit=True), phase.__dict__)
        remaining = deadline - time.monotonic() - 3
        require(remaining > 0, "deadline exhausted before unique child")
        argv = [sys.executable, "-I", "-B", str(snapshot / "bounded_runner.py"),
                "--child", "--sources", str(snapshot), "--output", str(output / "results"),
                "--runner-sha256", args.runner_sha256, "--expected-parent", str(os.getpid()),
                "--remaining-seconds", str(remaining)]
        receipt["child_launch_attempts"] = 1
        receipt["child_launches"] = None
        phase_result = phase.run_phase(argv, environment=dict(os.environ),
            logs={"stdout": output / "child.stdout.txt", "stderr": output / "child.stderr.txt"},
            deadline=deadline - 3, cap=256 << 10)
        receipt["phase"] = phase_result
        receipt["child_launches"] = int("pid" in phase_result)
        write(output / "phase.json", json_bytes(phase_result))
        require(phase_result["complete"] is True and phase_result.get("group_absent") is True
                and receipt["child_launches"] == 1, "unique child phase did not complete")
        result = json.loads(read(output / "results" / "verification.json"))
        validate(result, output / "results" / "actual_request_results.jsonl", snapshot)
        receipt["result"] = {"native_calls": 2304, "vm_calls": 2304, "states": 1152,
            "variant_numerators": ["20086", "20085"], "odds_denominator": "1000",
            "actual_input_index": PINS["TT_ACTUAL_INPUT_INDEX.json"], "old_cohort_replayed": False,
            "Q_recomputed": False, "accepted": False, "finite_comparison_passed": True,
            "word_encoding": "canonical_decimal_strings", "VM_record_encoding_lossless": True,
            "original_tau_upper_range": result["input_admission"]["tau_upper_range"],
            "prepared_factory_admissions": result["prepared_factory_admissions"],
            "public_runtime_adopted": False}
        require(time.monotonic() <= deadline, "whole deadline before inventory")
        require(cpu_state()["total_observed_cpu_seconds"] <= 20, "aggregate observed CPU budget")
        receipt["passed"] = True
    except BaseException as exc:
        receipt["error"] = {"type": type(exc).__name__, "message": str(exc),
                            "traceback": traceback.format_exc()}
    try:
        if raw is not None:
            receipt["source_after"] = {name: identity(read(sources / name, pin)) for name, pin in PINS.items()}
            require(receipt["source_before"] == receipt["source_after"], "source changed")
        if snapshot is not None and raw is not None:
            for name, pin in PINS.items():
                read(snapshot / name, pin)
        if own is not None:
            require(read(Path(__file__).resolve()) == own, "runner source changed")
            if snapshot is not None:
                require(read(snapshot / "bounded_runner.py") == own, "runner snapshot changed")
    except BaseException as exc:
        receipt["passed"] = False
        receipt["source_recheck_error"] = {"type": type(exc).__name__, "message": str(exc)}
    try:
        inv = inventory(output)
        write(output / "artifact_manifest.json", json_bytes(inv))
        receipt["artifact_manifest"] = identity(read(output / "artifact_manifest.json", cap=FINAL_CAP))
    except BaseException as exc:
        receipt["passed"] = False
        receipt["inventory_error"] = {"type": type(exc).__name__, "message": str(exc)}
    receipt["usage"] = cpu_state()
    receipt["elapsed_before_publication"] = time.monotonic() - START
    if receipt["elapsed_before_publication"] > WALL or receipt["usage"]["total_observed_cpu_seconds"] > 20:
        receipt["passed"] = False
        receipt["late_failure"] = "whole phase wall or aggregate CPU exceeded"
    receipt_path = output / "runner_receipt.json"
    write(receipt_path, json_bytes(receipt))
    print(json.dumps({"passed": receipt["passed"], "child_launches": receipt["child_launches"],
                      "elapsed": time.monotonic() - START, "usage": cpu_state()}), flush=True)
    if time.monotonic() > deadline or cpu_state()["total_observed_cpu_seconds"] > 20:
        receipt["passed"] = False
        receipt["late_failure"] = "post-publication or post-stdout deadline/CPU"
        receipt["usage"] = cpu_state()
        write(receipt_path, json_bytes(receipt), replace=True)
    return 0 if receipt["passed"] else 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sources", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--runner-sha256", required=True)
    p.add_argument("--child", action="store_true")
    p.add_argument("--expected-parent", type=int, default=0)
    p.add_argument("--remaining-seconds", type=float, default=0)
    args = p.parse_args()
    if args.child:
        require(math.isfinite(args.remaining_seconds) and 0 < args.remaining_seconds <= WALL, "duration")
        child_mode(args)
    return parent(args)


if __name__ == "__main__":
    raise SystemExit(main())
