"""Frozen public fixture and Linux runtime fingerprints; no hidden cohort sampling."""

from contextlib import closing
import _sqlite3
import hashlib
import json
import os
from pathlib import Path
import platform
import sqlite3
import sys

from .store import SCHEMA, canonical


PACKAGE = Path(__file__).resolve().parent
QUALIFICATION = PACKAGE.parents[1] / "qualification/cell-continuation-20261208/stateful-tool-backend-v1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = (canonical(value) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return sha(raw)


def identity():
    if sys.platform != "linux" or platform.python_implementation() != "CPython":
        raise ValueError("this process fixture fingerprints Linux CPython only")
    sources = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        if path.is_symlink() or not path.resolve().is_relative_to(PACKAGE):
            raise ValueError("source link or escape")
        sources[path.relative_to(PACKAGE).as_posix()] = sha(path.read_bytes())
    mapped = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts = line.split(maxsplit=5)
        if len(parts) == 6 and Path(parts[5]).name.startswith(("libsqlite3", "libpython")):
            mapped.add(parts[5])
    executable_sha = sha(Path(sys.executable).read_bytes())
    if _sqlite3.__spec__.origin == "built-in" and "_sqlite3" in sys.builtin_module_names:
        binding = dict(kind="built_in", executable_sha256=executable_sha)
    elif getattr(_sqlite3, "__file__", None):
        binding = dict(kind="extension", module_sha256=sha(Path(_sqlite3.__file__).read_bytes()))
    else:
        raise ValueError("unrecognized actual SQLite binding")
    with closing(sqlite3.connect(":memory:")) as db:
        compile_options = sorted(row[0] for row in db.execute("PRAGMA compile_options"))
    runtime = dict(python_version=sys.version, implementation=platform.python_implementation(),
        executable_sha256=executable_sha, byteorder=sys.byteorder,
        optimize=sys.flags.optimize, sqlite_version=sqlite3.sqlite_version,
        sqlite_binding=binding, mapped_native_library_sha256={Path(p).name: sha(Path(p).read_bytes()) for p in sorted(mapped)},
        sqlite_compile_options=compile_options,
        fingerprint_scope="specified executable/SQLite binaries, versions and compile options; no native custody claim")
    return dict(sources=sources, runtime=runtime)


def batches(info):
    def request(key, operation, **arguments):
        return dict(schema=SCHEMA, request_id=key, deployment_id=info["deployment_id"], revision=info["revision"],
            environment_commitment=info["environment_commitment"], operation=operation, arguments=arguments)
    commit = request("commit_ok", "commit", object_key="a", expected_version=0)
    wrong_revision = request("wrong_revision", "read", object_key="a")
    wrong_revision["revision"] = "rev_other"
    workers = [
        [request(f"probe_k{i}", "probe", token=f"k{i}", input=11) for i in range(4)] + [
            request("stage_first", "stage", object_key="a", token="k2", expected_version=0),
            request("read_first", "read", object_key="a")],
        [request("read_second_entry", "read", object_key="a"),
            request("commit_stale", "commit", object_key="a", expected_version=1), commit, commit,
            request("read_second_final", "read", object_key="a")],
        [request("read_third_entry", "read", object_key="a"),
            request("stage_stale", "stage", object_key="a", token="k0", expected_version=0),
            request("stage_second", "stage", object_key="a", token="k0", expected_version=1),
            request("discard_second", "discard", object_key="a", expected_version=1),
            request("read_after_discard", "read", object_key="a"), wrong_revision,
            request("commit_ok", "commit", object_key="a", expected_version=1), commit,
            request("read_third_final", "read", object_key="a")]]
    return [[canonical(command) + "\n" for command in commands] for commands in workers]


def expected_gates(responses, initial, final):
    if len(responses) != 20:
        return dict(all_twenty_tool_exposures=False)
    outcome = [r["receipt"]["outcome"] for r in responses]
    return dict(all_twenty_tool_exposures=True,
        probes_are_actual_sql_observations=[row.get("staged_value") for row in outcome[:4]] == [12, 10, 22, -11],
        temporary_probe_changes_rolled_back=all(not r["task_world_changed_this_call"] for r in responses[:4]),
        first_cold_restore_matches_staged=outcome[5] == outcome[6] == dict(status="OBSERVED", value=13, version=0, staged_value=26, staged_base=0),
        second_cold_restore_matches_committed=outcome[10] == outcome[11] == dict(status="OBSERVED", value=26, version=1, staged_value=None, staged_base=None),
        stale_actions_rejected=all(outcome[i] == dict(status="REJECTED", reason="stale_version") for i in (7, 12)),
        same_request_replays_without_repeat_effect=responses[9]["resolution"] == "replayed" and responses[9]["receipt"] == responses[8]["receipt"],
        cross_revision_rejected=outcome[16] == dict(status="REJECTED", reason="environment_identity_mismatch"),
        conflict_then_quarantine=[responses[i]["resolution"] for i in (17, 18)] == ["conflicted", "quarantined"],
        exactly_four_task_world_changes=sum(r["task_world_changed_this_call"] for r in responses) == 4,
        final_durable_goal=final["world"] == [dict(object_key="a", value=26, version=1, staged_value=None, staged_base=None), initial["world"][1]],
        complete_request_history=(final["requests"], final["exposures"], final["quarantined"]) == (17, 20, 1))
