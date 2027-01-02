"""Create-only GitHub binding; this module never imports a candidate."""
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from CI_IO import BASE, MARKER, PACKET_BYTES, PACKET_SHA, RUN_KEY, WORKFLOW
from CI_IO import census, describe, encode, identity, pin, private_root, put, read, root_path

def prepare():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 75))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    root = root_path()
    os.mkdir(root, 0o700)
    for name in ("metadata", "inputs", "task", "git"):
        os.mkdir(root / name, 0o700)
    private_root(root)
    report = {"schema": "hepta.poll23.github-prepare.v1", "passed": False,
              "first_error": None, "secondary_errors": [], "candidate_launches": 0}
    try:
        context_keys = ("GITHUB_REPOSITORY", "GITHUB_REF", "GITHUB_SHA", "GITHUB_RUN_ID",
                        "GITHUB_RUN_ATTEMPT", "GITHUB_EVENT_NAME", "GITHUB_WORKFLOW_REF",
                        "GITHUB_WORKFLOW_SHA", "RUNNER_OS", "RUNNER_ARCH",
                        "RUNNER_ENVIRONMENT", "ImageOS", "ImageVersion")
        context = {key: os.environ.get(key) for key in context_keys}
        put(root / "metadata/CI_CONTEXT.json", encode(context), 16384)
        put(root / "metadata/PREPARE_INTENT.json", encode({"run_key": RUN_KEY, "context": context,
            "candidate_launches": 0, "root": str(root)}), 16384)
        if (context["GITHUB_REPOSITORY"] != "TrillionniumFoundation/hepta-private-ci"
                or context["GITHUB_REF"] != "refs/heads/research/ndu-reference-policy-282018-r386-v1"
                or context["GITHUB_EVENT_NAME"] != "push" or context["GITHUB_RUN_ATTEMPT"] != "1"
                or context["RUNNER_OS"] != "Linux" or context["RUNNER_ARCH"] != "X64"
                or context["RUNNER_ENVIRONMENT"] != "github-hosted"):
            raise ValueError("exact first GitHub-hosted push profile required")
        if not re.fullmatch(r"[1-9][0-9]{0,24}", context["GITHUB_RUN_ID"] or ""):
            raise ValueError("bounded GitHub run identity required")
        if not re.fullmatch(r"[0-9a-f]{40}", context["GITHUB_SHA"] or ""):
            raise ValueError("full triggering commit required")
        workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
        base = workspace / BASE
        req_raw, _ = read(base / "CI_REQUEST.json", 32768)
        req = json.loads(req_raw)
        marker_raw, _ = read(workspace / MARKER, 4096)
        marker = json.loads(marker_raw)
        expected_marker = {
            "schema": "hepta.poll23.github-marker.v1",
            "run_key": RUN_KEY,
            "request_pin": pin(req_raw),
            "source_commit": marker.get("source_commit"),
            "normal_launch_authorized": True}
        if marker != expected_marker or not re.fullmatch(r"[0-9a-f]{40}", marker["source_commit"] or ""):
            raise ValueError("exact bounded single marker required")
        if req["run_key"] != RUN_KEY or req["source"]["packet_pin"] != {"bytes": PACKET_BYTES, "sha256": PACKET_SHA}:
            raise ValueError("fixed CI request and original source packet required")
        if sys.version_info[:2] != (3, 12) or sys.version_info.releaselevel != "final" or platform.python_implementation() != "CPython":
            raise ValueError("explicit normal final CPython3.12 profile required")
        if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode) or sys.flags.optimize:
            raise ValueError("isolated nonoptimized source preparation required")
        event_raw, _ = read(os.environ["GITHUB_EVENT_PATH"], 4 << 20, allow_links=True)
        event = json.loads(event_raw)
        event_binding = {key: event.get(key) for key in ("before", "after", "ref", "created", "deleted", "forced")}
        report["event_binding"] = event_binding
        if (event_binding["before"] != marker["source_commit"]
                or event_binding["after"] != context["GITHUB_SHA"]
                or event_binding["ref"] != context["GITHUB_REF"]
                or any(event_binding[key] for key in ("created", "deleted", "forced"))):
            raise ValueError("one non-forced update of the reviewed source parent required")

        git_rows = []
        report["git_queries"] = git_rows
        def git(label, args, codes):
            row = {"label": label, "args": args, "complete": False}
            git_rows.append(row)
            try:
                result = subprocess.run(["git", "--no-pager", *args], cwd=workspace,
                                        stdin=subprocess.DEVNULL, capture_output=True,
                                        timeout=15, check=False)
                stdout, stderr, code = result.stdout, result.stderr, result.returncode
            except subprocess.TimeoutExpired as error:
                stdout, stderr, code = error.stdout or b"", error.stderr or b"", None
                row["timeout"] = describe(error)
            row.update(exit_code=code, stdout=pin(stdout), stderr=pin(stderr))
            for stream, data in (("stdout", stdout), ("stderr", stderr)):
                saved = data[:4096]
                row[stream + "_retained_complete"] = len(data) <= 4096
                put(root / ("git/" + label + "." + stream), saved, 4096)
            row["complete"] = code is not None and len(stdout) <= 4096 and len(stderr) <= 4096
            if not row["complete"] or code not in codes:
                raise ValueError("Git binding query failed: " + label)
            return stdout

        actual_head = git("head", ["rev-parse", "HEAD"], (0,)).decode().strip()
        parents = git("parents", ["rev-list", "--parents", "-n", "1", "HEAD"], (0,)).decode().split()
        if actual_head != context["GITHUB_SHA"] or parents != [actual_head, marker["source_commit"]]:
            raise ValueError("trigger must have exactly the reviewed source parent")
        git("only_marker", ["diff", "--quiet", marker["source_commit"], actual_head, "--",
                            ".", ":(exclude)" + MARKER], (0,))
        git("marker_absent", ["cat-file", "-e", marker["source_commit"] + ":" + MARKER], (1, 128))
        names = git("marker_added", ["diff", "--name-status", "--no-renames",
                                    marker["source_commit"], actual_head, "--", MARKER], (0,))
        if names != ("A\t" + MARKER + "\n").encode():
            raise ValueError("the one launch marker must be newly added")

        freeze_raw, _ = read(base / "CI_SOURCE_FREEZE.json", 32768)
        freeze = json.loads(freeze_raw)
        source_before = {}
        for item in freeze["files"]:
            name = item["path"]
            if not (name == WORKFLOW or name.startswith(BASE + "/")) or ".." in Path(name).parts:
                raise ValueError("fixed CI source path")
            data, meta = read(workspace / name, 512 << 10)
            if pin(data) != {"bytes": item["bytes"], "sha256": item["sha256"]}:
                raise ValueError("CI control/source pin changed")
            source_before[name] = {"pin": pin(data), "identity": meta}
            put(root / "inputs" / Path(name).name, data, 512 << 10)
        if set(source_before) != {
                WORKFLOW, BASE + "/CI_REQUEST.json", BASE + "/SOURCE_ONLY.local-owner.packet.json",
                BASE + "/CI_IO.py", BASE + "/CI_BOOTSTRAP.py", BASE + "/CI_TRANSPORT.py",
                BASE + "/CI_FINALIZE.py", BASE + "/BIND_MARKER.py"}:
            raise ValueError("fixed CI implementation file menu required")
        put(root / "inputs/CI_SOURCE_FREEZE.json", freeze_raw, 32768)
        put(root / "inputs/RUN_ONCE.json", marker_raw, 4096)
        packet_raw, _ = read(base / "SOURCE_ONLY.local-owner.packet.json", 512 << 10)
        if pin(packet_raw) != {"bytes": PACKET_BYTES, "sha256": PACKET_SHA}:
            raise ValueError("original complete owner packet pin required")
        packet = json.loads(packet_raw)
        members = {}
        for item in packet["files"]:
            data = item["content"].encode("utf-8")
            if item["path"] in members or pin(data) != {"bytes": item["bytes"], "sha256": item["sha256"]}:
                raise ValueError("original owner packet member pin")
            members[item["path"]] = data
        config = json.loads(members["CONFIG.json"])
        if len(config["source_pins"]) != 14 or len(config["fixed_menu"]["methods"]) != 23:
            raise ValueError("fixed original source and method count")
        source_AST = []
        for name, expected in config["source_pins"].items():
            data = members["runtime/" + name]
            if pin(data) != expected or len(data) > 32768:
                raise ValueError("original runtime source pin")
            ast.parse(data.decode("utf-8"), filename=name)
            source_AST.append(name)
            put(root / "task" / name, data, 32768)

        python_path = str(Path(sys.executable).resolve(strict=True))
        python_raw, python_meta = read(python_path, 32 << 20, allow_links=True)
        allowed = sorted(os.sched_getaffinity(0))
        if not allowed:
            raise ValueError("no originally allowed CPU")
        selected_cpu = allowed[0]
        config["run_id"] = RUN_KEY + "-run-" + context["GITHUB_RUN_ID"]
        config["source_root"] = str(root / "task")
        config["output_root"] = str(root / "task/actual")
        config["cpu_id"] = selected_cpu
        config["python"] = {"realpath": python_path, "version": list(sys.version_info), "pin": pin(python_raw)}
        config["ci_binding"] = {
            "profile": req["profile"]["name"], "source_commit": marker["source_commit"],
            "trigger_commit": actual_head, "run_id": context["GITHUB_RUN_ID"], "run_attempt": 1,
            "request_pin": pin(req_raw), "marker_pin": pin(marker_raw), "allowed_cpu_ids": allowed,
            "cpu_rule": req["profile"]["cpu_selection"], "selected_cpu": selected_cpu,
            "original_local_run_not_launched": True}
        config_raw = (json.dumps(config, sort_keys=False, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        config_pin = put(root / "task/CONFIG.json", config_raw, 32768)
        argv = [python_path, "-I", "-B", "-S", str(root / "task/RUN_OWNER.py"),
                "launch", str(root / "task/CONFIG.json"), config_pin["sha256"]]
        inherited = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "TZ") if key in os.environ}
        exact = {"schema": "hepta.poll23.github-bound-owner-request.v1",
                 "argv": argv, "cwd": str(root / "task"), "env": inherited,
                 "config_pin": config_pin, "run_id": config["run_id"], "original_request": pin(members["EXECUTION_REQUEST.json"])}
        exact_raw = encode(exact)
        put(root / "task/EXECUTION_REQUEST.json", exact_raw, 16384)
        bound_freeze = json.loads(members["SOURCE_FREEZE.json"])
        bound_freeze.update(schema="hepta.poll23.github-source-freeze.v1",
            status="CI_SOURCE_PREPARED_QUALIFICATION_UNRUN", config=config_pin,
            execution_request=pin(exact_raw), new_control_AST_completed=True,
            original_source_freeze=pin(members["SOURCE_FREEZE.json"]), ci_binding=config["ci_binding"])
        put(root / "task/SOURCE_FREEZE.json", encode(bound_freeze), 32768)
        free = os.statvfs(root).f_bavail * os.statvfs(root).f_frsize
        if free < 256 << 20:
            raise ValueError("original256MiB actual output filesystem gate")
        if (root / "task/actual").exists():
            raise ValueError("actual root must be absent before unique execution")
        after = {}
        for name in source_before:
            data, meta = read(workspace / name, 512 << 10)
            after[name] = {"pin": pin(data), "identity": meta}
        if source_before != after:
            raise ValueError("CI source changed during binding")
        report.update(passed=True, context=context, source_before=source_before,
                      python=config["python"], python_identity=python_meta,
                      allowed_cpu_ids=allowed, selected_cpu=selected_cpu, disk_free=free,
                      config_pin=config_pin, exact_owner_request=exact, source_AST=source_AST,
                      candidate_imports=0, config_changes=[
                          "run_id", "source_root", "output_root", "cpu_id", "python", "ci_binding"])
        put(root / "metadata/PREPARED.json", encode(report), 65536)
        census(root)
    except BaseException as error:
        report["passed"], report["first_error"] = False, describe(error)
        try:
            put(root / "metadata/PREPARE_FAILURE.json", encode(report), 65536)
        except BaseException as secondary:
            sys.stderr.buffer.write(encode({"first": report["first_error"], "retention": describe(secondary)}))
        raise
    print(json.dumps({"prepared": True, "root": str(root), "config_pin": report["config_pin"],
                      "candidate_launches": 0}))

if __name__ == "__main__":
    prepare()
