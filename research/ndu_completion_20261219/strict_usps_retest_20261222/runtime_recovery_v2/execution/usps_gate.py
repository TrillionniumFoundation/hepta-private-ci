"""Pre-import source, runtime and candidate-byte gate; metadata collection remains stdlib only."""
import hashlib
import json
import os
import stat
from pathlib import Path
import sys
from bootstrap import frozen, need
from legacy_gate import identity
from usps_upstream import upstream
import runtime_extra

SCIENCE = ("forward_ledger", "row_ops", "directed_path", "exact_law", "pinned_inputs", "row_metrics",
           "row_evidence", "bias_fit", "bias_edit", "endpoint_law", "endpoint_row", "endpoint_metrics",
           "usps_admission", "usps_inputs", "usps_summary", "usps_work", "usps_phases", "usps_io", "usps_driver")
REFERENCES = ("model", "positive_midpoint", "interval_math")

CPU_SITE = "/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages/"
RUNTIME_NLINK = {CPU_SITE + "numpy-2.3.5.dist-info/METADATA": 10,
                 CPU_SITE + "torch/lib/libc10.so": 1}


RECOVERED = CPU_SITE + "torch/lib/libc10.so"
RUNTIME_V2_PIN = {"bytes": 7555, "sha256": "af63a277d4a8650bd5cf16424602a457dcde21d3c2797ecb021d4224814ac343"}
LIBC10_PIN = {"bytes": 1553824, "sha256": "9c142dbe5f1c5291e57605586bf22eaa07cd27da720825b1cf02fc2f6eb8047e"}
PREFIX_PIN = {
    "path": "/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v1/wheels/torch-2.14.0+cpu-cp314-cp314-manylinux_2_28_x86_64.whl.part",
    "bytes": 103809024, "sha256": "0031a183fba66152b3c130e2a4ca905ed1f7e73fbcb996c41ecf76c611e04340"}
MEMBER = {"name": "torch/lib/libc10.so", "header_offset": 36049579, "data_offset": 36049628,
          "compressed_bytes": 541535, "bytes": 1553824, "method": 8, "crc32": 1281767120,
          "sha256": "9c142dbe5f1c5291e57605586bf22eaa07cd27da720825b1cf02fc2f6eb8047e"}


RESTORATION_RESULT = {
    "path": "/home/qian-qi/.cache/ndu-runtime-libc10-recovery-result-282018167c22-v1/RESULT.json",
    "bytes": 2095, "sha256": "204ff6fc8394e6c49f64b6229ec0c3cf5239d9b2e4767d40604dbf1a7cc20039"}
RESTORATION_H = {
    "path": "/home/qian-qi/.cache/ndu-runtime-libc10-recovery-source-282018167c22-v1/actual_binding_v1/H_PUBLIC.json",
    "bytes": 718, "sha256": "a9746c46a7a5baaf2f9dc7d698f6e34ab6ae9c87f26b82eb5f02a0ce3ef9f052"}
RESTORATION_JOB = "1a2a7617779-d253-1a617"


def same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def bounded_json(path, expected=None, cap=65536):
    need(path.is_absolute() and path.resolve(strict=True) == path and 0 < path.stat().st_size <= cap,
         "bounded_canonical_recovery_evidence")
    before = identity(path)
    need(expected is None or before == expected, "recovery_evidence_pin")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    need(len(raw) == before["bytes"] and hashlib.sha256(raw).hexdigest() == before["sha256"]
         and identity(path) == before, "complete_stable_recovery_evidence")
    return json.loads(raw)


def restored_identity(profile):
    expected = profile["restored_file"]
    keys = {"path", "resolved", "bytes", "sha256", "device", "inode", "nlink", "uid", "gid",
            "mode", "mtime_ns", "ctime_ns"}
    need(type(expected) is dict and set(expected) == keys
         and expected["path"] == expected["resolved"] == RECOVERED
         and {k: expected[k] for k in ("bytes", "sha256")} == LIBC10_PIN, "exact_restored_library_profile")
    for key in ("bytes", "device", "inode", "nlink", "uid", "gid", "mode", "mtime_ns", "ctime_ns"):
        need(type(expected[key]) is int and expected[key] >= 0, "actual_restoration_stat:" + key)
    need(expected["inode"] > 0 and expected["nlink"] == 1 and expected["uid"] == expected["gid"] == 1000
         and expected["mode"] == 0o755 and expected["mtime_ns"] > 0 and expected["ctime_ns"] > 0,
         "exact_new_single_link_identity")
    path = Path(RECOVERED)
    need(path.resolve(strict=True) == path and not path.is_symlink(), "canonical_recovered_library")
    st = path.stat()
    actual = dict(path=str(path), resolved=str(path), bytes=st.st_size, sha256=LIBC10_PIN["sha256"],
                  device=st.st_dev, inode=st.st_ino, nlink=st.st_nlink, uid=st.st_uid, gid=st.st_gid,
                  mode=stat.S_IMODE(st.st_mode), mtime_ns=st.st_mtime_ns, ctime_ns=st.st_ctime_ns)
    need(stat.S_ISREG(st.st_mode) and same(actual, expected), "same_new_library_inode_and_metadata")
    return actual


def recovery_profile(runtime):
    own = Path(__file__).resolve(strict=True).parent
    prior = bounded_json(own / "RUNTIME.json", RUNTIME_V2_PIN)
    need(same(prior, runtime), "unchanged_original_runtime_manifest")
    profile = bounded_json(own / "RUNTIME_RECOVERY.json")
    need(profile["schema"] == "hepta.cpu-runtime.explicit-byte-restoration-profile.v1"
         and profile["pending_actual_restoration"] is False
         and same(profile["original_runtime_manifest"], RUNTIME_V2_PIN)
         and type(profile["previous_declared_nlink"]) is int and profile["previous_declared_nlink"] == 3
         and type(profile["new_declared_nlink"]) is int and profile["new_declared_nlink"] == 1
         and profile["original_hardlink_topology_recreated"] is False
         and profile["original_scientific_library_bytes_preserved"] is True
         and profile["source_prefix_currently_rehashed_here"] is False
         and same(profile["source_prefix"], PREFIX_PIN) and same(profile["source_member"], MEMBER)
         and profile["prefix_inspection_job_id"] == "1a2a75aff90-d253-1a521", "new_explicit_runtime_epoch")
    pin = profile["restoration_H_public"]
    need(type(pin) is dict and set(pin) == {"path", "bytes", "sha256"}
         and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 65536
         and same(pin, RESTORATION_H)
         and type(pin["sha256"]) is str and len(pin["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in pin["sha256"]), "actual_restoration_H_pin")
    h = bounded_json(Path(pin["path"]), {k: pin[k] for k in ("bytes", "sha256")})
    job = profile["restoration_job_id"]
    need(type(job) is str and job == RESTORATION_JOB
         and job not in ("1a2a75aff90-d253-1a521", "1a2a74e3869-d253-1a366", "1a2a745c4c8-d253-1a232")
         and h["schema"] == "hepta.runtime.libc10-restoration-actual-H.v1"
         and h["job_id"] == job and h["host"] == "rog" and h["state"] == "succeeded"
         and h["request_digest"] == "1d54087cb911a306da45fb388e5e6d397905495627f0742f2929d3baaaacc08b"
         and type(h["exit_code"]) is int and h["exit_code"] == 0
         and h["timed_out"] is False and h["cancelled"] is False
         and h["output_complete"] is True and h["output_durable"] is True
         and h["terminal_publication_confirmed"] is True
         and h["stdout_eof"] is True and h["stderr_eof"] is True, "actual_restoration_H_zero_complete")
    need(same(profile["restoration_result"], RESTORATION_RESULT)
         and same(h["result"], RESTORATION_RESULT), "same_actual_restoration_RESULT_pin")
    result = bounded_json(Path(RESTORATION_RESULT["path"]),
                          {k: RESTORATION_RESULT[k] for k in ("bytes", "sha256")})
    need(result["schema"] == "hepta.runtime.libc10-restoration.v1"
         and result["passed"] is True and result["failure"] is None and result["target_written"] is True
         and result["target_path"] == RECOVERED and result["chosen_restore_mode"] == 0o755
         and result["preserved_old_nlink_observation"] == 3 and result["new_required_nlink"] == 1
         and result["complete_wheel_verified"] is False and same(result["prefix"], PREFIX_PIN)
         and same(result["source_before"], result["source_after"]), "actual_restoration_facts")
    for key in ("downloads", "installations", "hardlinks_created", "model_calls", "reverse_API_calls"):
        need(type(result[key]) is int and result[key] == 0, "restoration_zero_effect:" + key)
    saved = result["restored_target"]
    st = saved["signature"]
    expected = dict(path=RECOVERED, resolved=RECOVERED, bytes=saved["bytes"], sha256=saved["sha256"],
                    device=st["st_dev"], inode=st["st_ino"], nlink=st["st_nlink"],
                    uid=st["st_uid"], gid=st["st_gid"], mode=stat.S_IMODE(st["st_mode"]),
                    mtime_ns=st["st_mtime_ns"], ctime_ns=st["st_ctime_ns"])
    need(st["st_size"] == saved["bytes"] and stat.S_ISREG(st["st_mode"])
         and same(profile["restored_file"], expected), "profile_from_original_integer_metadata")
    restored_identity(profile)
    return profile


def runtime_check(runtime):
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
         and sys.flags.dont_write_bytecode == 1, "isolated assertions and no bytecode")
    profile = recovery_profile(runtime)
    need(sys.version == runtime["python_version"] and sys.executable == runtime["executable"],
         "retained CPU interpreter")
    for row in runtime["link_chain"]:
        need(os.readlink(row["path"]) == row["target"], "interpreter link")
    rows = [runtime["python_binary"], runtime["venv_config"]]
    if "libpython" in runtime:
        rows.append(runtime["libpython"])
    rows += [row for package in runtime["packages"].values() for row in package["files"]]
    actual = {}
    for row in rows:
        for link in row.get("links", []):
            need(os.readlink(link["path"]) == link["target"], "runtime library link")
        need(str(Path(row["path"]).resolve(strict=True)) == row["resolved"], "runtime resolution")
        actual[row["path"]] = identity(Path(row["resolved"]), RUNTIME_NLINK.get(row["resolved"], 1))
        need(actual[row["path"]] == {k: row[k] for k in ("bytes", "sha256")}, "runtime bytes")
    restored_identity(profile)
    return actual



def literal_plan(root):
    plan = json.loads((root / "PLAN.json").read_bytes())
    need(plan["schema"] == "hepta.usps.evaluation-plan.v1", "new_evaluation_contract")
    p, limits = plan["planned"], plan["limits"]
    need(p["seeds"] == [7103, 8207, 9301] and p["rows_per_seed"] == 2007 and p["roles"] == ["baseline", "candidate"]
         and p["paired_rows"] == 6021 and p["volumes"] == 189 and p["volume_rows"] == 32
         and p["final_volume_rows"] == 23 and p["npz_opens"] == 12 and p["role_copies"] == 24087
         and p["fit_calls"] == p["optimizer_steps"] == p["explicit_sampler_draws"] == 0
         and p["candidate_count_per_seed"] == p["source_data_decode_calls"] == 1
         and p["science_files"] == 395 and p["outer_and_science_files"] == 401
         and p["gzip_streams"] == 192 and p["paired_trace_records"] == p["ce_records"] == 6021
         and p["total_jsonl_records"] == 12042, "fixed_complete_domain_before_import")
    keys = ("child_seconds", "owner_seconds", "final_seconds", "supervisor_seconds", "output_limit_bytes",
            "start_free_bytes", "keep_free_bytes", "cpu_percent", "memory_limit_bytes")
    need(set(limits) == set(keys) and all(type(limits[k]) is int and limits[k] > 0 for k in keys),
         "actual_frozen_budget_required")
    need(limits["child_seconds"] < limits["owner_seconds"] < limits["final_seconds"] < limits["supervisor_seconds"]
         and limits["cpu_percent"] == 200 and limits["memory_limit_bytes"] == 1 << 31
         and (1 << 26) <= limits["output_limit_bytes"] <= (1 << 32) and limits["keep_free_bytes"] >= 1 << 26
         and limits["start_free_bytes"] >= limits["output_limit_bytes"] + limits["keep_free_bytes"],
         "new_budget_not_inherited_from_512")
    return plan


def check_modules(root, complete):
    observed = {}
    for names, directory in ((SCIENCE, root / "source"), (REFERENCES, root / "source/references")):
        for name in names:
            if not complete and name not in sys.modules:
                continue
            need(name in sys.modules and Path(sys.modules[name].__file__).resolve(strict=True)
                 == directory / (name + ".py"), "scientific_module_location:" + name)
            observed[name] = str(directory / (name + ".py"))
    return observed


def snapshot(root, freeze_sha, publication, receipt, receipt_sha, cache, science_loaded=False):
    f, source = frozen(root, freeze_sha, publication, receipt, receipt_sha)
    need(f["plan"] == literal_plan(root) and f["limits"] == f["plan"]["limits"], "frozen_usps_contract")
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir())
         and sys.pycache_prefix == str(cache), "unused_fresh_bytecode_cache")
    runtime = runtime_check(json.loads((root / "execution/RUNTIME.json").read_bytes()))
    extra = runtime_extra.check(json.loads((root / "execution/RUNTIME_EXTRA.json").read_bytes()), root, science_loaded)
    bindings = json.loads((root / "INPUT_BINDINGS.json").read_bytes())
    prior = upstream(root, bindings)
    return dict(source=source, runtime=runtime, extra=extra, previous=prior), bindings, f
