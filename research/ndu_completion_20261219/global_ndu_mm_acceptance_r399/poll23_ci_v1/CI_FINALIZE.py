"""Read-only saved qualification join; no candidate imports or repeated calls."""
import json
import os
from pathlib import Path
import resource
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from CI_IO import MIB, census, describe, encode, pin, private_root, put, read, root_path

def finish():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    root = root_path()
    private_root(root)
    report = {"schema": "hepta.poll23.github-final.v1", "passed": False,
              "first_error": None, "secondary_errors": [], "candidate_calls": 0}
    try:
        prepared = json.loads(read(root / "metadata/PREPARED.json", 65536)[0])
        transport = json.loads(read(root / "metadata/TRANSPORT_RESULT.json", 256 << 10)[0])
        config_raw, _ = read(root / "task/CONFIG.json", 32768)
        config = json.loads(config_raw)
        if pin(config_raw) != prepared["config_pin"] or not prepared["passed"]:
            raise ValueError("prepared config join")
        if (not transport["passed"] or not transport["quiescent"] or transport["first_error"] is not None
                or transport["secondary_errors"] or not transport["owner"]["terminal_known"]
                or transport["owner"]["exit_code"] != 0):
            raise ValueError("complete original CI owner terminal required")
        actual = root / "task/actual"
        launcher_raw, _ = read(actual / "LAUNCHER_RESULT.json", MIB)
        worker_raw, _ = read(actual / "WORKER_RESULT.json", 64 * MIB)
        launcher, worker = json.loads(launcher_raw), json.loads(worker_raw)
        if (not launcher["passed"] or launcher["first_error"] is not None
                or launcher["secondary_errors"] or not launcher["child"]["terminal_known"]
                or launcher["child"]["exit_code"] != 0 or launcher["worker_result"] != pin(worker_raw)):
            raise ValueError("original launcher and worker pin")
        if (not worker["passed"] or worker["first_error"] is not None or worker["secondary_errors"]
                or worker["qualification_status"] != "COMPLETE"
                or worker["counts"] != config["fixed_menu"]["totals_if_all_original_assertions_complete"]):
            raise ValueError("original fixed method/count completion required")
        if read(actual / "CONFIG.original.json", 32768)[0] != config_raw:
            raise ValueError("owner config bytes changed")
        before_raw = read(actual / "SOURCES.before.json", 65536)[0]
        after_raw = read(actual / "SOURCES.after.json", 65536)[0]
        before, after = json.loads(before_raw), json.loads(after_raw)
        if before != after:
            raise ValueError("source before/after identities differ")
        for name, expected in config["source_pins"].items():
            data, meta = read(actual / "sources" / name, 32768)
            if pin(data) != expected or before[name] != {"pin": expected, "identity": meta}:
                raise ValueError("full unchanged runtime source identity")
        py_before = json.loads(read(actual / "PYTHON.before.json", 65536)[0])
        py_after = json.loads(read(actual / "PYTHON.after.json", 65536)[0])
        if py_before != py_after or any(py_before[key] != config["python"][key] for key in config["python"]):
            raise ValueError("exact CI Python before/after")
        py_raw, py_meta = read(config["python"]["realpath"], 32 << 20, allow_links=True)
        if pin(py_raw) != config["python"]["pin"] or py_meta != prepared["python_identity"]:
            raise ValueError("physical Python changed after qualification")
        for scope, rows, paths, observed_key, written_key in (
                ("owner", transport["streams"], root / "metadata", "observed", "written"),
                ("child", launcher["streams"], actual, "observed_bytes", "written_bytes")):
            expected_names = ("OWNER.stdout", "OWNER.stderr") if scope == "owner" else ("CHILD.stdout", "CHILD.stderr")
            if tuple(row["name"] for row in rows) != expected_names:
                raise ValueError("two exact retained streams required")
            for row in rows:
                data, _ = read(paths / row["name"], MIB)
                if (not row["eof"] or row["pending_chunk"] is not None
                        or len(data) != row[observed_key] or len(data) != row[written_key]
                        or pin(data)["sha256"] != row["observed_sha256"]):
                    raise ValueError("complete original bounded stream join")
        workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
        source_after = {}
        for name, expected in prepared["source_before"].items():
            data, meta = read(workspace / name, 512 << 10)
            source_after[name] = {"pin": pin(data), "identity": meta}
            if source_after[name] != expected:
                raise ValueError("CI implementation source changed")
        expected_names = {"sources/" + name for name in config["source_pins"]}
        expected_names.update(("CONFIG.original.json", "START.json", "PYTHON.before.json", "PYTHON.after.json",
                               "SOURCES.before.json", "SOURCES.after.json", "WORKER_RESULT.json",
                               "LAUNCHER_RESULT.json", "CHILD.stdout", "CHILD.stderr"))
        expected_names.update("calls/%02d.%s.json" % (i, k) for i in range(48) for k in ("INPUT", "OUTCOME"))
        expected_names.update("controllers/%02d.%s.json" % (i, k) for i in range(33) for k in ("INPUT", "OUTCOME", "FINAL"))
        expected_names.update("owners/%02d.%s.json" % (i, k) for i in range(6) for k in ("INPUT", "OUTCOME"))
        expected_names.update("methods/%02d.json" % i for i in range(23))
        inventory = census(root)
        actual_rows = [dict(row, path=row["path"][12:]) for row in inventory["files"]
                       if row["path"].startswith("task/actual/")]
        if len(actual_rows) != 254 or {row["path"] for row in actual_rows} != expected_names:
            raise ValueError("all original254 artifacts required")
        free = os.statvfs(root).f_bavail * os.statvfs(root).f_frsize
        if free < 256 * MIB:
            raise ValueError("unchanged after-run disk gate")
        report.update(passed=True, original_actual_files=254,
                      launcher=pin(launcher_raw), worker=pin(worker_raw), counts=worker["counts"],
                      source_after=source_after, disk_free_after=free,
                      qualification_not_physical_owner_or_model=True)
    except BaseException as error:
        report["first_error"] = describe(error)
    try:
        inventory = census(root)
        put(root / "metadata/CENSUS_BEFORE_FINAL.json", encode(inventory), 256 << 10)
    except BaseException as error:
        if report["first_error"] is None:
            report["first_error"] = describe(error)
        else:
            report["secondary_errors"].append(describe(error))
        report["passed"] = False
    try:
        put(root / "metadata/CI_FINAL_RESULT.json", encode(report), 65536)
        final_inventory = census(root)
    except BaseException as error:
        sys.stderr.buffer.write(encode({"prior": report["first_error"], "retention": describe(error)}))
        return 1
    print(json.dumps({"passed": report["passed"], "files": len(final_inventory["files"]),
                      "bytes": final_inventory["bytes"], "extra_bytes": final_inventory["extra_bytes"]}))
    return 0 if report["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(finish())
