import collections, hashlib, json, pathlib, resource, signal, time, xml.etree.ElementTree as ET
ROOT = pathlib.Path("/dev/shm/hepta-ndu-repo-audit-publication/ndu_actual_50376429517")
ORIGINAL = ROOT / "originals"
GATE = ORIGINAL / "gate"
CFG = "engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/ndu_scalarization_actions_v1/RUN_ACTIONS.json"
SOURCE = "f3b3d4af1a654c05d3f1f90d94bd9f602e016aed"
TREE = "930924be291180f99b3cc2df3ae3ad77affcb952"
BASE = "497f712bc1a73819bac4778a173991b1163459ce"
EVENT = "18b1d6457314fd276993be2430602f54721ec14c"
EXPECTED_RUN_GIT = "80b92d2a20601fa1a1c9fcd7e667bc793f1017e7"
def timeout(*_): raise TimeoutError("pure original-data verification 30 seconds")
signal.signal(signal.SIGALRM, timeout); signal.alarm(30)
resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (8*1024**2, 8*1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
START = time.monotonic()
checks = []
def check(condition, label):
    checks.append({"label": label, "passed": bool(condition)})
    if not condition: raise ValueError(label)
def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
def body(name): return (GATE/name).read_bytes()
def matches(raw, expected): return all(ident(raw)[k] == expected[k] for k in ("bytes","sha256","git_blob"))
def nulnames(raw):
    check(not raw or raw.endswith(b"\0"), "complete NUL names")
    return [x.decode("utf-8") for x in raw.split(b"\0") if x]
def tree(raw):
    check(raw.endswith(b"\0"), "complete NUL Git tree")
    return {line.split(b"\t", 1)[1].decode(): line.split(b"\t",1)[0].split()[2].decode()
            for line in raw.split(b"\0") if line}
report = {"schema":"hepta.ndu-scalarization.actual-independent-review.v1", "passed":False,
          "run_id":50376429517, "artifact_id":17264118884, "source_commit":SOURCE,
          "source_tree":TREE, "base_commit":BASE, "engineering_event":EVENT,
          "science_or_candidate_execution":False, "checks":checks}
try:
    reception = json.loads((ROOT/"RECEPTION.json").read_bytes())
    check(reception["passed"] and reception["all_member_crc_verified"], "original reception CRC completed")
    zip_id = ident((ROOT/"original_artifact.zip").read_bytes())
    check(zip_id == reception["zip_identity"] and zip_id["bytes"] == 2118106 and
          zip_id["sha256"] == "97794b982c43036b047b0268129013a2b3cc9d2939c2b2ed3698b7defe5aa5a0", "original ZIP exact")
    report["zip"] = zip_id
    manifest = json.loads(body("artifact_manifest.json"))["files"]
    for name, item in manifest.items(): check(matches(body(name), item), "manifest " + name)
    actual = {p.relative_to(ORIGINAL).as_posix() for p in ORIGINAL.rglob("*") if p.is_file()}
    expected = {"gate/"+name for name in manifest} | {"gate/artifact_manifest.json",
                "workflow_context.json","workflow_steps.json","workflow_metadata.sha256",
                "setup/rustup.stdout","setup/rustup.stderr"}
    check(actual == expected and len(actual) == 584 and len(manifest) == 578, "complete archive inventory")
    check(sum((ORIGINAL/name).stat().st_size for name in actual) == 8303353, "all uncompressed bytes")
    lines = (ORIGINAL/"workflow_metadata.sha256").read_text().splitlines()
    check(len(lines) == 2, "two outer metadata digests")
    names = set()
    for line in lines:
        digest, name = line.split(None, 1); name = pathlib.PurePosixPath(name.lstrip("*")).name
        names.add(name)
        check(name in {"workflow_steps.json","workflow_context.json"} and
              hashlib.sha256((ORIGINAL/name).read_bytes()).hexdigest() == digest, "outer digest " + name)
    check(names == {"workflow_steps.json","workflow_context.json"}, "outer digest names")
    context = json.loads((ORIGINAL/"workflow_context.json").read_bytes())
    check(context == {"sha":EVENT,"run_id":"50376429517","run_attempt":"1",
                      "source_commit":SOURCE,"format_base":BASE}, "actual outer event/source/attempt")
    cfg_raw = body(CFG); cfg = json.loads(cfg_raw)
    check(ident(cfg_raw)["git_blob"] == EXPECTED_RUN_GIT, "published exact RUN bytes")
    check((cfg["source_commit"],cfg["source_tree"],cfg["base_commit"]) == (SOURCE,TREE,BASE), "RUN fixed binding")
    check(len(cfg["pins"]) == len({x["path"] for x in cfg["pins"]}) == 70 and
          sum(x["bytes"] for x in cfg["pins"]) == 1045617, "70 source pins")
    for x in cfg["pins"]: check(matches(body("source/"+x["path"]), x), "original source " + x["path"])
    for x in cfg["engineering_sources"]: check(matches(body("engineering/"+x["path"]), x), "engineering " + x["path"])
    receipt = json.loads(body("execution_receipt.json")); report["receipt_identity"] = ident(body("execution_receipt.json"))
    check((receipt["source_commit"],receipt["source_tree"],receipt["format_base"],receipt["engineering_event_sha"]) ==
          (SOURCE,TREE,BASE,EVENT), "receipt source/event binding")
    commands = receipt["commands"]; bylabel = {x["label"]:x for x in commands}
    check(len(commands) == len(bylabel) == 46, "46 unique original commands")
    for index, row in enumerate(commands):
        saved = json.loads(body("logs/%02d_%s.json" % (index,row["label"])))
        check(saved == row, "command original " + row["label"])
        check(row["exit_code"] == 0 and row["state"] == "completed" and row["group_absent"] is True, "command exit/group " + row["label"])
        for stream in ("stdout","stderr"): check(matches(body(row[stream]["path"]),row[stream]), "command log " + row["label"] + " " + stream)
    for label,value in (("event_head",EVENT),("source_head",SOURCE),("source_tree",TREE),("base_distance","1")):
        check(body(bylabel[label]["stdout"]["path"]).decode().strip() == value, "observed Git " + label)
    actual_pin_tree = tree(body(bylabel["source_pinned_tree"]["stdout"]["path"]))
    check(actual_pin_tree == {p["path"]:p["git_blob"] for p in cfg["pins"]}, "all pinned actual source tree entries")
    eng_tree = tree(body(bylabel["engineering_pinned_tree"]["stdout"]["path"]))
    eng_expected = {p["path"]:p["git_blob"] for p in cfg["engineering_sources"]}
    eng_expected[CFG[len("engineering/"):]] = EXPECTED_RUN_GIT
    check(eng_tree == eng_expected, "all pinned actual engineering tree entries")
    complete_tree = tree(body(bylabel["complete_source_tree"]["stdout"]["path"]))
    check(all(complete_tree[p["path"]] == p["git_blob"] for p in cfg["pins"]), "complete original workspace tree covers pins")
    changes = nulnames(body(bylabel["full_tree_diff"]["stdout"]["path"]))
    check({p for p in changes if p.endswith(".rs")} == set(cfg["changed_rust"]), "five actual source Rust changes")
    report["full_source_tree_entries"] = len(complete_tree); report["source_base_changed_paths"] = changes
    phases = {}
    for label,args,limit in (("just_test",["test","--locked","-p","codex-hepta-ndu"],1200),
                             ("just_fix",["fix","-p","codex-hepta-ndu"],600),
                             ("just_fmt",["fmt","--base",BASE],120)):
        row = bylabel[label]
        check(row == receipt["phases"][label] and pathlib.PurePosixPath(row["argv"][0]).name == "just" and row["argv"][1:] == args, "exact phase " + label)
        check(0 < row["timeout_seconds"] <= limit and row["elapsed_seconds"] < row["timeout_seconds"], "phase bounded " + label)
        phases[label] = row
    report["phases"] = phases
    for stage, snapshot in receipt["snapshots"].items():
        check(stage in {"before_test","after_test","after_fix","after_fmt","final"}, "known stage")
        check(json.loads(body("stages/"+stage+"/snapshot.json")) == snapshot, "original snapshot " + stage)
        check(set(snapshot["files"]) == {p["path"] for p in cfg["pins"]}, "stage all pins " + stage)
        for p in cfg["pins"]:
            data = body("stages/"+stage+"/files/"+p["path"])
            check(matches(data,snapshot["files"][p["path"]]["after"]) and
                  all(snapshot["files"][p["path"]]["before"][k] == p[k] for k in ("bytes","sha256","git_blob")), "stage identity " + stage + " " + p["path"])
            if stage in {"before_test","after_test","after_fix"}: check(matches(data,p), "unchanged source " + stage + " " + p["path"])
        check(matches(body("stages/"+stage+"/source.patch"),snapshot["patch"]), "stage patch identity " + stage)
        check(snapshot["allowed_fix_scope"] and not snapshot["untracked"], "stage declared scope " + stage)
    check(set(receipt["snapshots"]) == {"before_test","after_test","after_fix","after_fmt","final"}, "all five stages")
    target = "codex-rs/hepta-ndu/src/evaluator_tests.rs"
    for stage in ("after_fmt","final"):
        snap = receipt["snapshots"][stage]
        check(snap["tracked_changed"] == [target], "only formatter test layout " + stage)
        for p in cfg["pins"]:
            if p["path"] != target: check(matches(body("stages/"+stage+"/files/"+p["path"]),p), "other source unchanged " + stage + " " + p["path"])
    before = body("source/"+target); after = body("stages/final/files/"+target)
    old = b'        (weights(&[("success", one)]), NduError::IncompleteScalarization),\n'
    new = b'        (\n            weights(&[("success", one)]),\n            NduError::IncompleteScalarization,\n        ),\n'
    check(before.count(old) == 1 and before.replace(old,new) == after, "one exact tuple-format-only replacement")
    check(after == body("stages/after_fmt/files/"+target), "after_fmt equals final")
    report["postprocess"] = {"path":target,"before":ident(before),"after":ident(after),"patch":ident(body("stages/final/source.patch")),
                            "format_only_static_review":True,"postprocessed_content_tested":False}
    xml = body("junit.xml"); root = ET.fromstring(xml); cases = list(root.iter("testcase"))
    keys = [(c.get("classname"),c.get("name")) for c in cases]
    check(len(cases) == len(set(keys)) == 153, "153 unique original JUnit cases")
    check(all(not list(c) for c in cases) and root.get("tests") == "153" and
          all(root.get(k) == "0" for k in ("failures","errors","skipped")), "all original JUnit passed without skip/error/retry child records")
    required = {}
    for name in cfg["required_tests"]:
        selected = [c for c in cases if c.get("name") == name]
        check(len(selected) == 1 and selected[0].get("classname") == "codex-hepta-ndu", "exact required case " + name)
        required[name] = dict(selected[0].attrib)
    report["junit"] = {"identity":ident(xml),"tests":len(cases),"classes":dict(collections.Counter(c.get("classname") for c in cases)),
                       "failures":0,"errors":0,"skipped":0,"child_tags":[], "required":required}
    check(matches(xml,receipt["junit_original"]) and matches(xml,receipt["junit"]), "receipt JUnit identities")
    check(receipt["gate_passed"] and receipt["tests_passed"] and receipt["test_source_unchanged"] and
          receipt["fix_exit_zero"] and receipt["fmt_exit_zero"] and receipt["postprocessed_content_tested"] is False, "truthful phase and postprocess flags")
    check(receipt["physical_memory_or_aggregate_cpu_limit_claimed"] is False and receipt["production_authority"] is False, "resource/authority scope")
    report["cost"] = {k:receipt[k] for k in ("pre_publication_elapsed_seconds","aggregate_reaped_cpu_seconds","usage_before_publication","limits","temporary_directory","free_disk_before")}
    report["source_pin_count"] = 70; report["manifest_member_count"] = 578; report["archive_file_count"] = 584
    report["command_count"] = 46; report["passed"] = True
except BaseException as error:
    report["error_type"] = type(error).__name__; report["error"] = str(error)
finally:
    report["reader_elapsed_seconds"] = time.monotonic()-START
    report["check_count"] = len(checks)
    (ROOT/"INDEPENDENT_VERIFICATION.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    signal.alarm(0)
print(json.dumps({k:report.get(k) for k in ("passed","check_count","source_pin_count","manifest_member_count","archive_file_count","command_count","junit","postprocess","error")}),flush=True)
raise SystemExit(0 if report["passed"] else 1)
