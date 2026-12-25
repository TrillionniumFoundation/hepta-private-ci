"""Byte/provenance gates only; no numerical packages or scientific imports."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys


QUALIFICATION = {"qualify.py", "qualification_identity.py", "qualification_records.py",
                 "preference_checks.py", "preference_gradients.py", "saved_faces.py",
                 "QUALIFICATION_PROTOCOL_ZH.md"}
CORE = {"formation_forward.py", "formation_math.py", "formation_reverse.py",
        "QUALIFICATION_PLAN_ZH.md", "SOURCE_BINDINGS.json"}
UPSTREAM = {
    "closed_loop": "tools/hcsn/fixed_upper_closed_loop_20261222/closed_loop.py",
    "coupled": "tools/hcsn/fixed_upper_cost_20261222/coupled.py",
    "fixed_upper": "tools/hcsn/fixed_upper_cost_20261222/fixed_upper.py",
    "temporal": "tools/hcsn/fixed_upper_temporal_20261222/temporal.py",
    "dynamic_portfolio": "research/ndu_completion_20261219/hcsn_dynamic_portfolio_20261222/dynamic_portfolio.py"}
PRIOR_PUBLICATION = "d66676eb5f533825e0225a8fcf4ea39f3bf45d77"
PRIOR_FREEZE = "302f25be042802f833d86d1925f394761fcd485556da4d4b9ad348aa96c1afb6"


def require(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "ordinary file required: "+str(path))
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def pinned(path, row):
    actual = identity(path)
    require(actual == {k: row[k] for k in ("bytes", "sha256")}, "fixed bytes differ: "+str(path))
    return actual


def closed(root, members, permitted=()):
    require(root.is_dir() and not root.is_symlink(), "ordinary closed root")
    for name in (*members, *permitted):
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, "relative closed member")
    paths = list(root.rglob("*"))
    require(not any(p.is_symlink() for p in paths)
            and all(p.is_file() or p.is_dir() for p in paths), "no links/special closed members")
    require({str(p.relative_to(root)) for p in paths if p.is_file()} == set(members) | set(permitted),
            "complete closed file inventory")
    return {str(root/name): pinned(root/name, row) for name, row in members.items()}


def tool_json(path):
    raw = json.loads(path.read_text())
    require(raw.get("isError") is not True, "saved tool error")
    return json.loads(raw["content"][0]["text"])


def prior_gate(args, freeze):
    identities = {}
    for root, row in ((args.prior_run, freeze["prior_run_manifest"]),
                      (args.prior_execution, freeze["prior_execution_manifest"])):
        manifest = root/"MANIFEST.json"
        identities[str(manifest)] = pinned(manifest, row)
        members = json.loads(manifest.read_text())["files"]
        identities.update(closed(root, members, {"MANIFEST.json"}))
    run, execution = args.prior_run, args.prior_execution
    receipt = json.loads((execution/"ACTUAL_EXIT_RECEIPT.json").read_text())
    terminal = tool_json(execution/"TOOL_TERMINAL.json")
    streams = tool_json(execution/"TOOL_READ_FINAL.json")
    require(receipt["schema"] == "hepta.ndu.affine-formation.actual-exit.v1"
            and receipt["actual_exit_code"] == receipt["actual_popen_wait"] == 0
            and receipt["terminal_state"] == "succeeded" and receipt["final_waitid"] == "ECHILD"
            and receipt["timed_out"] is False and receipt["cancelled"] is False
            and receipt["source_publication"] == PRIOR_PUBLICATION
            and receipt["source_freeze_sha256"] == PRIOR_FREEZE
            and receipt["difference_comparisons"] == 876 and receipt["optimizer_updates"] == 0,
            "fixed prior qualification receipt")
    require(terminal["job_id"] == receipt["job_id"] == streams["job_id"]
            and terminal["state"] == "succeeded" and terminal["exit_code"] == 0
            and terminal["timed_out"] is False and terminal["cancelled"] is False
            and all(terminal[k] is True and receipt[k] is True for k in
                    ("output_complete", "output_durable", "terminal_publication_confirmed")),
            "actual authoritative prior exit")
    aliases = {"tool_terminal": execution/"TOOL_TERMINAL.json", "tool_read": execution/"TOOL_READ_FINAL.json",
               "run_manifest": run/"MANIFEST.json", "outer_result": run/"RESULT.json",
               "science_manifest": run/"science/MANIFEST.json", "science_result": run/"science/RESULT.json"}
    for key, path in aliases.items():
        pinned(path, receipt[key])
    for name in ("stdout", "stderr"):
        stream = streams[name]
        data = (execution/(name+".log")).read_bytes()
        require(stream["offset"] == 0 and stream["eof"] is True
                and stream["size"] == stream["next_offset"] == len(data)
                and bytes.fromhex(stream["bytes_hex"]) == data
                and terminal["log_bytes"][name] == dict(seen=len(data), stored=len(data))
                and terminal["log_synced"][name] is True and terminal["log_truncated"][name] is False
                and terminal["log_errors"][name] is None, "complete actual prior stream")
        pinned(execution/(name+".log"), receipt[name])
    outer = json.loads((run/"RESULT.json").read_text())
    result = json.loads((run/"science/RESULT.json").read_text())
    require(outer["passed"] is True and outer["actual_popen_wait"] == outer["kernel_terminal_code"] == 0
            and outer["timed_out"] is False and not outer["errors"] and not outer["io_failures"]
            and outer["source_freeze_sha256"] == receipt["execution_freeze_sha256"]
            and outer["source_publication"] == receipt["execution_publication"]
            and outer["source_before_after_equal"] is True
            and outer["adopted"]["complete"] is True and outer["adopted"]["final_waitid"] == "ECHILD"
            and outer["adopted"]["observed"] == [] and outer["science_result"] == result,
            "prior owned wait and science binding")
    require(result["passed"] is True and not result["errors"] and not result["failed_checks"]
            and not result["io_failures"] and result["source_identity_before_after_equal"] is True
            and result["planned_difference_comparisons"] == 876 and result["optimizer_updates"] == 0
            and result["counts"]["coordinate_comparisons"] == 822
            and result["counts"]["state_direction_comparisons"] == 54
            and result["source_freeze_sha256"] == PRIOR_FREEZE
            and result["source_publication"] == PRIOR_PUBLICATION, "prior finite scientific scope")
    old_before = json.loads((run/"science/IDENTITY_BEFORE.json").read_text())
    require(old_before == json.loads((run/"science/IDENTITY_AFTER.json").read_text()), "prior identities equal")
    inner = json.loads((run/"science/MANIFEST.json").read_text())["files"]
    identities.update(closed(run/"science", inner, {"MANIFEST.json"}))
    return identities


def verify(args, here):
    require(args.freeze.resolve() == here/"SOURCE_FREEZE.json"
            and identity(args.freeze)["sha256"] == args.freeze_sha256, "local fixed science freeze")
    freeze = json.loads(args.freeze.read_text())
    require(freeze["schema"] == "hepta.ndu.direct-preference.qualification-freeze.v1", "new freeze schema")
    require(set(freeze["adapter"]) == {"preference_portfolio.py"}
            and set(freeze["qualification"]) == QUALIFICATION and set(freeze["base_core"]) == CORE
            and set(freeze["upstream"]) == set(UPSTREAM.values()), "fixed source role inventories")
    require(identity(args.publication_receipt)["sha256"] == args.publication_receipt_sha256,
            "actual new publication receipt identity")
    receipt = json.loads(args.publication_receipt.read_text())
    require(receipt["schema"] == "hepta.ndu.direct-preference.publication.v1"
            and receipt["commit"] == args.publication == receipt["observed_commit"]
            and receipt["source_freeze_sha256"] == args.freeze_sha256
            and receipt["all_content_equal"] is True and receipt["all_git_blob_equal"] is True
            and receipt["actual_ref_exit_code"] == 0, "new source actually published and read back")
    identities = {str(args.freeze): identity(args.freeze),
                  str(args.publication_receipt): identity(args.publication_receipt)}
    for root, key, permitted in ((args.adapter, "adapter", ()), (here, "qualification", ("SOURCE_FREEZE.json",)),
                                 (args.base_core, "base_core", ()), (args.upstream, "upstream", ())):
        identities.update(closed(root, freeze[key], permitted))
    require(identity(args.prior_freeze)["sha256"] == PRIOR_FREEZE, "original source freeze")
    old = json.loads(args.prior_freeze.read_text())
    require(old["core"] == freeze["base_core"] and old["upstream"] == freeze["upstream"]
            and old["runtime"] == freeze["runtime"], "unchanged qualified kernel and runtime anchors")
    identities[str(args.prior_freeze)] = identity(args.prior_freeze)
    identities.update(prior_gate(args, freeze))
    runtime = freeze["runtime"]
    require(sys.implementation.name == "cpython" and list(sys.version_info[:3]) == runtime["python"]["version"]
            and Path(sys.executable).resolve() == Path(runtime["python"]["path"]).resolve(), "fixed interpreter")
    identities[str(Path(sys.executable).resolve())] = pinned(Path(sys.executable).resolve(), runtime["python"])
    require(set(runtime["packages"]) == {"numpy", "scipy", "mpmath"}, "three package anchors")
    for name, row in runtime["packages"].items():
        require(importlib.metadata.version(name) == row["version"], "fixed package metadata: "+name)
        identities[row["entry"]["path"]] = pinned(Path(row["entry"]["path"]), row["entry"])
    return freeze, identities
