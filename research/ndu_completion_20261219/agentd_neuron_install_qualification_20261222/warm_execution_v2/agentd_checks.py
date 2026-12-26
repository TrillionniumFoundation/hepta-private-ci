"""Warm original Agentd build; independent artifact preservation and the same eight exact cases."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import stat
import time
import byte_inputs as bio
import worker_checks as checks

NAMES = (
    "neuron_runtime::task::tests::neuron_owner_config_default_disabled_and_explicit_identity_is_exact",
    "neuron_runtime::task::tests::neuron_owner_config_rejects_duplicate_and_out_of_range_queue",
    "neuron_runtime::task::tests::neuron_owner_installed_tick_crosses_final_use_control_runtime_and_witness",
    "neuron_runtime::task::tests::neuron_owner_readiness_shape_and_fleet_drain_reject_before_model",
    "neuron_runtime::task::tests::neuron_owner_invalid_final_use_reaches_original_rejection_without_a_tick",
    "neuron_runtime::task::tests::neuron_owner_pending_witness_reconciles_exact_input_without_second_dispatch",
    "neuron_runtime::task::tests::neuron_owner_post_execution_drain_keeps_the_completed_fact_and_blocks_next",
    "neuron_runtime::task::tests::neuron_owner_full_queue_has_no_hidden_retry_and_shutdown_joins",
)
OBSERVED = {"compile": "not_run", "listing": "not_run", "artifact": None,
    "actual_list_names": [], "artifact_preservation": None, "cases": [{"name": n, "status": "not_run",
    "passed": False, "first_error": None} for n in NAMES]}
GIB = 1024 ** 3
FREE_RESERVE, FREE_INTERVAL_NS, FREE_SAMPLE_CAP = 2 * GIB, 1000000000, 4096


class Meter:
    aggregate_limit = 12 * GIB
    last_completed_ns = None
    last_completed_source = None

    def __init__(self, root):
        self.assets = Path(root)
        self.active_target = self.assets / "run_v1/target"
        self.samples, self.licenses = [], {}
        self.free_attempted = self.free_accepted = self.free_statvfs_calls = 0
        self.free_statvfs_returns = self.free_lstat_calls = 0
        self.free_last = self.free_root_identity = self.free_first_error = None
        self.free_completed_ns = self.free_minimum_bytes = self.free_max_gap_ns = None
        self.free_wall_ns = 0
        self.headroom = None

    def check_free(self, deadline, source, force=False):
        bio.check_time(deadline)
        bio.require(self.free_first_error is None, "free_space_prior_failure")
        now = time.monotonic_ns()
        if not force and self.free_completed_ns is not None and now - self.free_completed_ns < FREE_INTERVAL_NS:
            return None
        row = {"source": source, "forced": force, "started_ns": now, "finished_ns": None,
               "free_bytes": None, "bavail": None, "frsize": None, "accepted": False, "first_error": None}
        self.free_last = row
        try:
            bio.require(self.free_attempted < FREE_SAMPLE_CAP, "bounded_free_space_samples")
            self.free_attempted += 1
            row["sample"] = self.free_attempted
            if self.free_completed_ns is not None:
                gap = now - self.free_completed_ns
                self.free_max_gap_ns = gap if self.free_max_gap_ns is None else max(gap, self.free_max_gap_ns)
            self.free_lstat_calls += 1
            before = self.assets.lstat()
            identity = [before.st_dev, before.st_ino, before.st_mode, before.st_uid, before.st_gid]
            bio.require(stat.S_ISDIR(before.st_mode), "free_space_ordinary_root")
            if self.free_root_identity is None:
                self.free_root_identity = identity
            bio.require(identity == self.free_root_identity, "same_free_space_root_identity")
            self.free_statvfs_calls += 1
            usage = os.statvfs(self.assets)
            self.free_statvfs_returns += 1
            self.free_lstat_calls += 1
            after = self.assets.lstat()
            bio.require([after.st_dev, after.st_ino, after.st_mode, after.st_uid, after.st_gid] == identity,
                    "stable_free_space_root_identity")
            bio.require(type(usage.f_frsize) is int and 0 < usage.f_frsize <= 2 ** 30 and
                    type(usage.f_bavail) is int and 0 <= usage.f_bavail <= usage.f_blocks < 2 ** 63,
                    "finite_usable_free_fields")
            available = usage.f_bavail * usage.f_frsize
            row.update(free_bytes=available, bavail=usage.f_bavail, frsize=usage.f_frsize,
                       root_identity=identity)
            self.free_minimum_bytes = available if self.free_minimum_bytes is None else min(
                available, self.free_minimum_bytes)
            bio.require(available >= FREE_RESERVE, "sampled_usable_free_below_2GiB")
            bio.check_time(deadline)
            self.free_accepted += 1
            row["accepted"] = True
        except BaseException as exc:
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            self.free_first_error = self.free_first_error or row["first_error"]
            raise
        finally:
            row["finished_ns"] = time.monotonic_ns()
            self.free_wall_ns += row["finished_ns"] - now
            if row["accepted"]:
                self.free_completed_ns = row["finished_ns"]
        return dict(row)

    def admit_headroom(self, deadline):
        row = self.last_completed_source
        bio.require(self.headroom is None and row is not None and row["complete"] is True and
                    row["strict"] is True and row["completed_ns"] == self.last_completed_ns,
                    "headroom_uses_complete_current_strict_sample")
        remaining = self.aggregate_limit - row["bytes"]
        self.headroom = {"admitted": False, "current_bytes": row["bytes"],
            "remaining_bytes": remaining, "reserve_bytes": FREE_RESERVE, "free": None}
        observed = self.check_free(deadline, "before_warm_build", force=True)
        self.headroom["free"] = observed
        bio.require(observed["free_bytes"] >= remaining + FREE_RESERVE,
                    "same_task_remaining_growth_plus_2GiB_headroom")
        self.headroom["admitted"] = True

    def license(self, path, st, deadline):
        name = path.relative_to(self.assets).as_posix()
        allowed = {
            "run_v1/workspace/codex-rs/vendor/bubblewrap/LICENSE":
                ("COPYING", 25383, "b7993225104d90ddd8024fd838faf300bea5e83d91203eab98e29512acebd69c"),
            "run_v1/cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE":
                ("../LICENSE", 16725, "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5"),
        }
        bio.require(name in allowed and st.st_nlink == 1, "only_two_fixed_owned_license_links")
        target, size, digest = allowed[name]
        bio.require(os.readlink(path) == target, "exact_owned_license_link_text")
        resolved = path.resolve(strict=True)
        bio.require(resolved.is_relative_to(self.assets), "owned_license_resolves_inside_new_root")
        identity = {"link": list(bio.stamp(st)), "target": str(resolved),
                    "target_metadata": list(bio.stamp(resolved.lstat()))}
        if name not in self.licenses:
            actual, _, metadata = bio.read_file(resolved, deadline, size)
            bio.require(actual == {"bytes": size, "sha256": digest} and
                        metadata == identity["target_metadata"], "fixed_license_target_bytes")
            self.licenses[name] = identity
        else:
            bio.require(identity == self.licenses[name], "same_owned_license_identity")
        bio.require(list(bio.stamp(path.lstat())) == identity["link"], "stable_owned_license_link")

    def sample(self, root, deadline, strict=False):
        bio.require(Path(root) == self.assets and self.assets.resolve(strict=True) == self.assets,
                    "single_independent_agentd_root")
        bio.require(len(self.samples) < 256, "finite_complete_disk_samples")
        row = {"root": str(self.assets), "started_ns": time.monotonic_ns(),
            "completed_ns": None, "complete": False, "strict": strict, "bytes": 0, "files": 0,
            "directories": 0, "transient_absent": 0, "first_error": None}
        self.samples.append(row)
        def onerror(exc):
            if isinstance(exc, FileNotFoundError) and not strict and exc.filename and \
                    Path(exc.filename).is_relative_to(self.active_target):
                row["transient_absent"] += 1
                return
            raise exc
        try:
            for directory, dirs, files in os.walk(self.assets, followlinks=False, onerror=onerror):
                bio.check_time(deadline)
                self.check_free(deadline, "independent_disk_walk")
                row["directories"] += 1
                bio.require(row["directories"] <= 30000, "owned_directory_sample_bound")
                for name in dirs:
                    p = Path(directory) / name
                    try:
                        st = p.lstat()
                    except FileNotFoundError:
                        bio.require(not strict and p.is_relative_to(self.active_target),
                                    "only_active_target_transient_directory")
                        row["transient_absent"] += 1
                        continue
                    bio.require(stat.S_ISDIR(st.st_mode), "no_owned_directory_symlink")
                for name in files:
                    bio.check_time(deadline)
                    self.check_free(deadline, "independent_file_sample")
                    p = Path(directory) / name
                    try:
                        st = p.lstat()
                    except FileNotFoundError:
                        bio.require(not strict and p.is_relative_to(self.active_target),
                                    "only_active_target_transient_file")
                        row["transient_absent"] += 1
                        continue
                    if stat.S_ISLNK(st.st_mode):
                        self.license(p, st, deadline)
                    else:
                        bio.require(stat.S_ISREG(st.st_mode) and st.st_nlink >= 1, "owned_regular_file")
                    row["bytes"] += st.st_size
                    row["files"] += 1
                    bio.require(row["files"] <= 100000 and row["bytes"] <= self.aggregate_limit,
                                "independent_agentd_disk_cap")
            row["complete"] = True
            row["completed_ns"] = time.monotonic_ns()
            self.last_completed_ns = row["completed_ns"]
            self.last_completed_source = dict(row)
            return row["bytes"]
        except BaseException as exc:
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise

    def report(self):
        return {"scope": "whole original Agentd task root, including old evidence, reused generated state and new run_v2",
            "old_workspace_target_cache_writes_requested": True,
            "workspace_writes_authorized": False,
            "active_generated_paths": ["run_v1/cargo_home", "run_v1/target", "run_v1/tmp"],
            "full_tree_cadence_ns": 60000000000,
            "free_interval_is_a_throttle_not_a_sampling_guarantee": True,
            "unbounded_external_writer_and_observation_gaps_remain": True,
            "sampled_not_continuous_OS_disk_enforcement": True,
            "logical_path_bytes_count_hardlinks_each_time": True,
            "aggregate_limit": self.aggregate_limit, "samples": self.samples,
            "license_identities": self.licenses, "headroom": self.headroom,
            "free_space": {"reserve_bytes": FREE_RESERVE, "interval_ns": FREE_INTERVAL_NS,
                "attempt_cap": FREE_SAMPLE_CAP, "attempted": self.free_attempted,
                "accepted": self.free_accepted, "statvfs_calls": self.free_statvfs_calls,
                "statvfs_returns": self.free_statvfs_returns, "lstat_calls": self.free_lstat_calls,
                "last": self.free_last, "minimum_bytes": self.free_minimum_bytes,
                "maximum_observation_gap_ns": self.free_max_gap_ns,
                "first_error": self.free_first_error, "wall_ns": self.free_wall_ns}}


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    primary = None
    try:
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            bio.CLEANUP.append({"type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise


def select(stdout, workspace, target, output, deadline, meter):
    rows, finished = [], []
    lines = stdout.splitlines()
    bio.require(len(lines) <= 20000, "bounded_cargo_json_lines")
    crate = workspace / "codex-rs/hepta-agentd"
    for line in lines:
        bio.check_time(deadline)
        entry = json.loads(line)
        if entry.get("reason") == "build-finished":
            finished.append(entry)
        if entry.get("reason") != "compiler-artifact":
            continue
        item = entry["target"]
        if item["name"] != "codex_hepta_agentd" or entry["profile"]["test"] is not True:
            continue
        bio.require(entry["manifest_path"] == str(crate / "Cargo.toml") and
            item["kind"] == ["lib"] and item["crate_types"] == ["lib"] and
            item["src_path"] == str(crate / "src/lib.rs") and
            set(entry["features"]) == {"default", "production-cognitive-write"} and
            type(entry.get("executable")) is str and entry["executable"],
            "actual_joined_agentd_lib_test_default_features")
        rows.append(entry)
    bio.require(len(finished) == len(rows) == 1 and finished[0]["success"] is True,
                "one_successful_actual_Agentd_lib_build")
    path = Path(rows[0]["executable"])
    bio.require(str(path) in rows[0]["filenames"] and path.resolve(strict=True) == path and
        path.is_relative_to(target) and os.access(path, os.X_OK), "new_target_actual_executable")
    cap = 512 * 1024 ** 2
    before = path.lstat()
    bio.require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                not before.st_mode & 0o7000 and 0 < before.st_size <= cap,
                "bounded_ordinary_compiler_artifact")
    meter.sample(meter.assets, deadline, strict=True)
    bio.require(meter.last_completed_source["bytes"] + before.st_size <= meter.aggregate_limit,
                "artifact_copy_inside_same_12GiB_cap")
    free = meter.check_free(deadline, "before_artifact_preservation", force=True)
    bio.require(free["free_bytes"] >= before.st_size + FREE_RESERVE,
                "artifact_copy_plus_free_reserve")
    destination = output / "execution_artifacts"
    row = {"source_path": str(path), "copy_path": str(destination / path.name),
           "cap_bytes": cap, "source_pin": None, "source_metadata": None,
           "copy_pin": None, "copy_metadata": None, "copy_created": False,
           "complete": False, "first_error": None, "source_after": None, "copy_after": None,
           "source_read_is_copy_read": True, "execution_uses_independent_copy": True}
    OBSERVED["artifact_preservation"] = row
    destination.mkdir(mode=0o700)
    sync_directory(output)
    copy = Path(row["copy_path"])
    stream = None
    primary = None
    try:
        fd = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        row["copy_created"] = True
        try:
            stream = os.fdopen(fd, "wb")
        except BaseException:
            try:
                os.close(fd)
            except BaseException as exc:
                bio.CLEANUP.append({"type": type(exc).__name__, "message": str(exc)})
            raise
        actual, _, metadata = bio.read_file(path, deadline, cap, dest=stream)
        row.update(source_pin=actual, source_metadata=metadata)
        bio.require(metadata == list(bio.stamp(before)), "source_same_as_reserved_artifact")
        stream.flush()
        os.fchmod(stream.fileno(), stat.S_IMODE(before.st_mode))
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
        row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        if stream is not None:
            bio.close_one(stream, primary)
    sync_directory(destination)
    # This is the second full artifact read; source hashing was combined with copying.
    copied, _, copied_metadata = bio.read_file(copy, deadline, cap)
    row.update(copy_pin=copied, copy_metadata=copied_metadata)
    bio.require(copied == actual and copied_metadata[:2] != metadata[:2] and
                copied_metadata[5] == 1 and copied_metadata[3] == os.geteuid() and
                stat.S_IMODE(copied_metadata[2]) == stat.S_IMODE(metadata[2]),
                "independent_single_link_exact_artifact_copy")
    row["complete"] = True
    meter.sample(meter.assets, deadline, strict=True)
    return {"path": str(path), "pin": actual, "metadata": metadata,
            "execution_path": str(copy), "execution_pin": copied,
            "execution_metadata": copied_metadata, "compiler_artifact": rows[0],
            "build_finished": finished[0]}


def artifact_metadata(artifact, deadline):
    for path_key, metadata_key in (("path", "metadata"),
                                   ("execution_path", "execution_metadata")):
        bio.check_time(deadline)
        path = Path(artifact[path_key])
        bio.require(path.resolve(strict=True) == path and
                    list(bio.stamp(path.lstat())) == artifact[metadata_key],
                    "same_artifact_metadata_between_Owner_commands")


def artifact_final(which, deadline):
    row = OBSERVED["artifact_preservation"]
    if row is None or (which == "source" and row["source_pin"] is None) or \
            (which == "copy" and not row["copy_created"]):
        return None
    path = Path(row[which + "_path"])
    actual, _, metadata = bio.read_file(path, deadline, row["cap_bytes"])
    value = {"path": str(path), "pin": actual, "metadata": metadata}
    row[which + "_after"] = value
    bio.require(actual == row[which + "_pin"] and metadata == row[which + "_metadata"],
                "preserved_" + which + "_full_bytes_and_metadata_after")
    return value


def run(plan, workspace, output, target, env, compiler, deadline, meter):
    argv = [str(Path(compiler["toolchain"]) / "bin/cargo"), "test", "--offline", "--locked",
        "--manifest-path", str(workspace / "codex-rs/Cargo.toml"), "-p", "codex-hepta-agentd",
        "--lib", "--no-run", "--profile", "ci-test", "--target", "x86_64-unknown-linux-gnu",
        "-j", "1", "--message-format=json"]
    bio.require(plan["names"] == list(NAMES) and argv[1:] == plan["compile_argv"][1:],
                "same_eight_names_and_original_full_crate_compile")
    OBSERVED["compile"] = "started"
    streams, _ = checks.command(argv, workspace / "codex-rs", env, output,
        "compile_real_agentd_lib", deadline, 1500, 16 * 1024 ** 2, meter)
    artifact = select(streams["stdout"], workspace, target, output, deadline, meter)
    OBSERVED.update(compile="completed", artifact=artifact)
    OBSERVED["listing"] = "started"
    artifact_metadata(artifact, deadline)
    streams, _ = checks.command([artifact["execution_path"], "--list"], workspace / "codex-rs", env,
        output, "agentd_lib_list", deadline, 10, 1024 ** 2, meter)
    artifact_metadata(artifact, deadline)
    text = streams["stdout"].decode("utf-8")
    names = [line[:-6] for line in text.splitlines() if line.endswith(": test")]
    OBSERVED["actual_list_names"] = names
    bio.require(len(names) == len(set(names)) and 8 <= len(names) <= 5000 and
        {n for n in names if n.startswith("neuron_runtime::task::tests::")} == set(NAMES) and
        re.search(r"(?m)^" + str(len(names)) + r" tests, 0 benchmarks$", text) is not None,
        "actual_full_inventory_contains_exact_eight_new_names")
    OBSERVED["listing"] = "completed"
    for index, row in enumerate(OBSERVED["cases"]):
        row["status"] = "started"
        try:
            artifact_metadata(artifact, deadline)
            streams, item = checks.command([artifact["execution_path"], row["name"], "--exact",
                "--nocapture", "--test-threads=1"], workspace / "codex-rs", env, output,
                "agentd_case" + str(index + 1), deadline, 30, 1024 ** 2, meter)
            artifact_metadata(artifact, deadline)
            text = streams["stdout"].decode("utf-8")
            actual = re.findall(r"(?m)^test ([^\r\n]+) \.\.\.\s*ok$", text)
            row["actual_names"] = actual
            row["summary_present"] = re.search(
                r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; " +
                str(len(names) - 1) + r" filtered out;", text) is not None
            bio.require(actual == [row["name"]] and row["summary_present"] and
                        "running 1 test" in text, "one_named_case_no_empty_filter_or_skips")
            row.update(status="completed", passed=True, command=item["name"],
                       stdout_pin=item["stdout_pin"])
        except BaseException as exc:
            row["status"] = "incomplete"
            row["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
            raise
    bio.require(len(checks.OBSERVED) == 10 and
                all(c["complete"] is True for c in checks.OBSERVED), "exact_ten_original_Owner_commands")
    return artifact
