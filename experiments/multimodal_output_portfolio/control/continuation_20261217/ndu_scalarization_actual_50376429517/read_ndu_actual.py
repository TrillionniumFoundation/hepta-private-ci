import hashlib, json, stat, zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET

root = Path("/tmp/hepta-ndu-root-20261218-recovered")
packet = json.loads((root / "ndu_actual_root_packet.json").read_text())
delivery = json.loads(packet["delivery_text"])
base = Path(delivery["local_root"])
count = 0
def need(ok, label):
    global count
    count += 1
    if not ok:
        raise ValueError(label)
def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
need(identity(packet["delivery_text"].encode())["git_blob"] == "e828836f9f225b55059d2956d7332a890958286f", "delivered original identity")
payload_identity = []
for item in delivery["payload"]:
    path = base / item["name"]
    if not path.is_file():
        path = base / item["origin"]["local_path"]
    need(path.is_relative_to(base) and not path.is_symlink(), "explicit local payload")
    actual = identity(path.read_bytes())
    need(actual == {"bytes": item["bytes"], "sha256": item["sha256"], "git_blob": item["git_blob_sha"]}, "full payload identity " + item["name"])
    payload_identity.append({"name": item["name"], **actual})
zip_path = base / "original_artifact.zip"
need(identity(zip_path.read_bytes()) == delivery["original_zip"], "full original ZIP")
with zipfile.ZipFile(zip_path) as archive:
    entries = archive.infolist()
    names = [v.filename for v in entries]
    need(len(entries) == len(set(names)) == 584, "584 unique members")
    need(sum(v.file_size for v in entries) == 8303353, "full original member bytes")
    for v in entries:
        path = PurePosixPath(v.filename)
        need(not path.is_absolute() and ".." not in path.parts and not v.is_dir()
             and not stat.S_ISLNK(v.external_attr >> 16), "ordinary member path")
    raw = {n: archive.read(n) for n in names}
    member_ids = {n: identity(v) for n, v in raw.items()}
    manifest = json.loads(raw["gate/artifact_manifest.json"])
    need(len(manifest["files"]) == 578, "578 manifest entries")
    for name, wanted in manifest["files"].items():
        need(member_ids["gate/" + name] == wanted, "manifest full bytes " + name)
    extras = set(names) - {"gate/" + n for n in manifest["files"]}
    need(extras == {"gate/artifact_manifest.json", "setup/rustup.stdout", "setup/rustup.stderr",
                    "workflow_context.json", "workflow_steps.json", "workflow_metadata.sha256"}, "complete manifest partition")
    receipt = json.loads(raw["gate/execution_receipt.json"])
    ctx = json.loads(raw["workflow_context.json"])
    need(ctx["sha"] == receipt["engineering_event_sha"] == "18b1d6457314fd276993be2430602f54721ec14c", "actual event binding")
    need(ctx["run_id"] == "50376429517" and ctx["run_attempt"] == "1", "actual run and attempt")
    for key, value in {"source_commit": "f3b3d4af1a654c05d3f1f90d94bd9f602e016aed",
                       "source_tree": "930924be291180f99b3cc2df3ae3ad77affcb952",
                       "format_base": "497f712bc1a73819bac4778a173991b1163459ce"}.items():
        need(receipt[key] == value, "actual " + key)
    steps = json.loads(raw["workflow_steps.json"])
    need(all(v["outcome"] == v["conclusion"] == "success" for v in steps.values()), "original recorded workflow outcomes")
    run_name = next(n for n in names if n.endswith("/RUN_ACTIONS.json"))
    cfg = json.loads(raw[run_name])
    need(len(cfg["pins"]) == 70 and len({v["path"] for v in cfg["pins"]}) == 70, "70 fixed source pins")
    need(sum(v["bytes"] for v in cfg["pins"]) == 1045617, "source pin byte sum")
    need(len(cfg["engineering_sources"]) == 2, "two engineering pins")
    for scope, pins in (("source", cfg["pins"]), ("engineering", cfg["engineering_sources"])):
        for item in pins:
            wanted = {k: item[k] for k in ("bytes", "sha256", "git_blob")}
            need(member_ids["gate/" + scope + "/" + item["path"]] == wanted, "actual pinned bytes " + item["path"])
    commands = receipt["commands"]
    need(len(commands) == 46, "46 actual commands")
    need(len({v["label"] for v in commands}) == 46, "unique command records")
    for i, command in enumerate(commands):
        need(command.get("exit_code") == 0 and command.get("group_absent") is True
             and command.get("state") == "completed" and not command.get("timed_out"), "actual command result " + command["label"])
        for stream in ("stdout", "stderr"):
            item = command[stream]
            need(member_ids["gate/" + item["path"]] == {k: item[k] for k in ("bytes", "sha256", "git_blob")}, "actual original log " + item["path"])
        if command["label"] in ("source_pinned_tree", "engineering_pinned_tree"):
            found = {}
            for row in raw["gate/" + command["stdout"]["path"]].split(b"\0"):
                if row:
                    header, path = row.split(b"\t", 1)
                    found[path.decode()] = header.split()[2].decode()
            pins = cfg["pins"] if command["label"] == "source_pinned_tree" else cfg["engineering_sources"] + [{"path": run_name[len("gate/engineering/"):], **member_ids[run_name]}]
            need(found == {v["path"]: v["git_blob"] for v in pins}, "actual original Git tree " + command["label"])
    phases = {}
    for label, args in (("just_test", ["test", "--locked", "-p", "codex-hepta-ndu"]),
                        ("just_fix", ["fix", "-p", "codex-hepta-ndu"]),
                        ("just_fmt", ["fmt", "--base", "497f712bc1a73819bac4778a173991b1163459ce"])):
        row = receipt["phases"][label]
        need(row["argv"][1:] == args and row["exit_code"] == 0 and row["group_absent"] is True, "actual " + label)
        phases[label] = {k: row[k] for k in ("argv", "exit_code", "group_absent", "elapsed_seconds")}
    tests = list(ET.fromstring(raw["gate/junit.xml"]).iter("testcase"))
    need(len(tests) == len({(v.get("classname"), v.get("name")) for v in tests}) == 153, "153 unique JUnit cases")
    need(not any(v.find(t) is not None for v in tests for t in ("failure", "error", "skipped")), "all selected actual JUnit passed")
    required = ["evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape",
                "owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store"]
    required_records = {}
    for name in required:
        matching = [v for v in tests if v.get("name") == name]
        need(len(matching) == 1, "actual required " + name)
        required_records[name] = matching[0].attrib
    target = "codex-rs/hepta-ndu/src/evaluator_tests.rs"
    for stage in ("before_test", "after_test", "after_fix", "after_fmt", "final"):
        snap = json.loads(raw["gate/stages/" + stage + "/snapshot.json"])
        need(snap == receipt["snapshots"][stage], "original snapshot " + stage)
        for path, rec in snap["files"].items():
            need(rec["before"] == member_ids["gate/source/" + path], "original source snapshot " + stage + " " + path)
            need(rec["after"] == member_ids["gate/stages/" + stage + "/files/" + path], "actual source snapshot " + stage + " " + path)
        if stage in ("before_test", "after_test", "after_fix"):
            need(snap["worktree_clean"] and snap["pinned_bytes_unchanged"] and not snap["tracked_changed"] and not snap["untracked"], "unchanged source " + stage)
        else:
            need(snap["tracked_changed"] == [target] and not snap["untracked"] and snap["allowed_fix_scope"], "only scoped formatter change " + stage)
    before = raw["gate/source/" + target].decode()
    after = raw["gate/stages/final/files/" + target].decode()
    old = '        (weights(&[("success", one)]), NduError::IncompleteScalarization),\n'
    new = '        (\n            weights(&[("success", one)]),\n            NduError::IncompleteScalarization,\n        ),\n'
    need(before.count(old) == 1 and before.replace(old, new) == after, "exact single tuple wrapping")
    need(packet["current_preimage"]["sha"] == identity(before.encode())["git_blob"]
         and packet["current_preimage"]["content"] == before, "fresh current source exact preimage")
    need(receipt["gate_passed"] is True and receipt["postprocessed_content_tested"] is False
         and receipt["scientific_trial"] is False and receipt["production_authority"] is False, "engineering result and limits")
report = {"schema": "hepta.ndu-actual.root-full-reception.v1", "check_count": count, "all_checks_passed": True,
          "original_zip": delivery["original_zip"], "members": 584, "uncompressed_bytes": 8303353, "manifest_entries": 578,
          "payload": payload_identity, "source_commit": receipt["source_commit"], "event_commit": receipt["engineering_event_sha"],
          "actual_junit": {"count": 153, "classes": dict(Counter(v.get("classname") for v in tests)), "required": required_records,
                          "failures": 0, "errors": 0, "skipped": 0}, "phases": phases,
          "actual_cpu_seconds_self_and_reaped_children": receipt["aggregate_reaped_cpu_seconds"],
          "actual_pre_publication_wall_seconds": receipt["pre_publication_elapsed_seconds"],
          "maxrss_values": receipt["usage_before_publication"], "RSS_not_additive": True,
          "postprocess": delivery["postprocess"], "observed_head_before_apply": packet["current_head"],
          "candidate_execution": False, "AST": False, "science_rerun": False, "postprocessed_content_tested": False}
(root / "ndu_actual_ROOT_RECEPTION.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({"checks": count, "JUnit": 153, "members": 584, "candidate_execution": False, "passed": True}))
