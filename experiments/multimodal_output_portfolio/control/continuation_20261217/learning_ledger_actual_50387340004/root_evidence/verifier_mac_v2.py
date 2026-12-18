import collections, hashlib, json, pathlib, resource, signal, sys, time, xml.etree.ElementTree as ET
ROOT = pathlib.Path("/Users/qianqi/HeptaRuntimeTasks/ndu-ledger-original-50387340004-v1")
ORIGINAL = ROOT / "originals"
GATE = ORIGINAL / "gate"
CFG = "engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/learning_ledger_currentness_actions_v1/RUN_ACTIONS.json"
SOURCE = "4989800740e6e2935a5f4c2c3973fa960e23717c"
TREE = "fb4dc3e4633a357f8d963f990d8edb15192cc1ab"
BASE = "f60f82132080aec361d4d1c40734c493c015d8c0"
EVENT = "76fec80a035a90493dea129461afaea267f6add8"
EXPECTED_RUN_GIT = "8cbc4044a5265835864748559c3a1cbdf9ff191e"
def timeout(*_): raise TimeoutError("pure original-data verification 30 seconds")
signal.signal(signal.SIGALRM, timeout); signal.alarm(30)
resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
if sys.platform != "darwin": raise ValueError("fixed ordinary Mac data reader")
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
    rows = [line.split(b"\t",1) for line in raw.split(b"\0") if line]
    result = {name.decode(): head.split()[2].decode() for head,name in rows}
    check(len(result) == len(rows), "unique Git tree paths")
    return result
report = {"schema":"hepta.learning-ledger.actual-independent-review.v1", "passed":False,
          "run_id":50387340004, "artifact_id":17272878215, "source_commit":SOURCE,
          "source_tree":TREE, "base_commit":BASE, "engineering_event":EVENT,
          "science_or_candidate_execution":False, "checks":checks,
          "address_space_limit_enforced":False,
          "prior_address_space_request_failed_job":"1a28b6dd2c5-774e-6793",
          "memory_scope":"fixed 16 MiB archive member data; no OS physical-memory bound"}
try:
    reception = json.loads((ROOT/"RECEPTION.json").read_bytes())
    check(reception["passed"] and reception["all_member_crc_verified"], "original reception CRC completed")
    zip_id = ident((ROOT/"original_artifact.zip").read_bytes())
    check(zip_id == reception["zip_identity"] and zip_id["bytes"] == 2280878 and
          zip_id["sha256"] == "f4f13b97cb2624e74b8d1fe46b6008a12bec60970423ad4382c743c190da91d2", "original ZIP exact")
    report["zip"] = zip_id
    manifest = json.loads(body("artifact_manifest.json"))["files"]
    for name, item in manifest.items():
        check(not pathlib.PurePosixPath(name).is_absolute() and ".." not in pathlib.PurePosixPath(name).parts
              and "\\" not in name and "\0" not in name, "manifest relative path " + name)
        check(matches(body(name), item), "manifest " + name)
    actual = {p.relative_to(ORIGINAL).as_posix() for p in ORIGINAL.rglob("*") if p.is_file()}
    expected = {"gate/"+name for name in manifest} | {"gate/artifact_manifest.json",
                "workflow_context.json","workflow_steps.json","workflow_metadata.sha256",
                "setup/rustup.stdout","setup/rustup.stderr"}
    check(actual == expected and len(actual) == 548 and len(manifest) == 542, "complete archive inventory")
    observed_members = {x["path"]:x for x in reception["members"]}
    check(set(observed_members) == actual, "receiver member inventory complete")
    for name in sorted(actual):
        check(matches((ORIGINAL/name).read_bytes(), observed_members[name]), "receiver identity " + name)
    check(sum((ORIGINAL/name).stat().st_size for name in actual) == reception["uncompressed_file_bytes"],
          "all uncompressed bytes independently re-read")
    report["archive_file_count"] = len(actual)
    report["uncompressed_bytes"] = reception["uncompressed_file_bytes"]
    report["manifest_member_count"] = len(manifest)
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
    check(context == {"sha":EVENT,"run_id":"50387340004","run_attempt":"1",
                      "source_commit":SOURCE,"format_base":BASE}, "actual outer event/source/attempt")
    cfg_raw = body(CFG); cfg = json.loads(cfg_raw)
    check(ident(cfg_raw)["git_blob"] == EXPECTED_RUN_GIT, "published exact RUN bytes")
    check((cfg["source_commit"],cfg["source_tree"],cfg["base_commit"]) == (SOURCE,TREE,BASE), "RUN fixed binding")
    check(len(cfg["pins"]) == len({x["path"] for x in cfg["pins"]}) == 64 and
          sum(x["bytes"] for x in cfg["pins"]) == 1220547, "64 actual source pins")
    for x in cfg["pins"]: check(matches(body("source/"+x["path"]), x), "original source " + x["path"])
    for x in cfg["engineering_sources"]: check(matches(body("engineering/"+x["path"]), x), "engineering " + x["path"])
    receipt = json.loads(body("execution_receipt.json")); report["receipt_identity"] = ident(body("execution_receipt.json"))
    check((receipt["source_commit"],receipt["source_tree"],receipt["format_base"],receipt["engineering_event_sha"]) ==
          (SOURCE,TREE,BASE,EVENT), "receipt source/event binding")
    commands = receipt["commands"]; bylabel = {x["label"]:x for x in commands}
    check(len(commands) == len(bylabel) and len(commands) >= 3, "unique original commands")
    for index, row in enumerate(commands):
        saved = json.loads(body("logs/%02d_%s.json" % (index,row["label"])))
        check(saved == row, "command original " + row["label"])
        check(row["exit_code"] == 0 and row["state"] == "completed" and row["group_absent"] is True,
              "command exit/group " + row["label"])
        for stream in ("stdout","stderr"):
            check(matches(body(row[stream]["path"]),row[stream]), "command log " + row["label"] + " " + stream)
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
    check({p for p in changes if p.endswith(".rs")} == set(cfg["changed_rust"]), "four actual source Rust changes")
    report["full_source_tree_entries"] = len(complete_tree); report["source_base_changed_paths"] = changes
    phases = {}
    for label,args,limit in (("just_test",["test","--locked","-p","codex-hepta-learning-ledger"],1200),
                             ("just_fix",["fix","-p","codex-hepta-learning-ledger"],600),
                             ("just_fmt",["fmt","--base",BASE],120)):
        row = bylabel[label]
        check(row == receipt["phases"][label] and pathlib.PurePosixPath(row["argv"][0]).name == "just"
              and row["argv"][1:] == args, "exact phase " + label)
        check(0 < row["timeout_seconds"] <= limit and row["elapsed_seconds"] < row["timeout_seconds"],
              "phase bounded " + label)
        phases[label] = row
    report["phases"] = phases
    pin_paths = {p["path"] for p in cfg["pins"]}
    stages = {"before_test","after_test","after_fix","after_fmt","final"}
    check(set(receipt["snapshots"]) == stages, "all five stages")
    report["postprocess"] = {}
    for stage, snapshot in receipt["snapshots"].items():
        check(json.loads(body("stages/"+stage+"/snapshot.json")) == snapshot, "original snapshot " + stage)
        check(set(snapshot["files"]) == pin_paths, "stage all pins " + stage)
        computed_changed = []
        for p in cfg["pins"]:
            data = body("stages/"+stage+"/files/"+p["path"])
            check(matches(data,snapshot["files"][p["path"]]["after"]) and
                  all(snapshot["files"][p["path"]]["before"][k] == p[k] for k in ("bytes","sha256","git_blob")),
                  "stage identity " + stage + " " + p["path"])
            if not matches(data,p): computed_changed.append(p["path"])
            if stage in {"before_test","after_test"}: check(matches(data,p), "unchanged test source " + stage + " " + p["path"])
        check(set(computed_changed) == set(snapshot["tracked_changed"]) and
              set(computed_changed) <= set(cfg["changed_rust"]), "independent stage changed scope " + stage)
        check(matches(body("stages/"+stage+"/source.patch"),snapshot["patch"]), "stage patch identity " + stage)
        check(snapshot["allowed_fix_scope"] and not snapshot["untracked"], "stage declared scope " + stage)
        report["postprocess"][stage] = {"changed":computed_changed, "patch":ident(body("stages/"+stage+"/source.patch")),
                                       "changed_files":{p:snapshot["files"][p] for p in computed_changed}}
    for p in pin_paths:
        check(body("stages/after_fmt/files/"+p) == body("stages/final/files/"+p), "after_fmt equals final " + p)
    check(body("stages/after_fmt/source.patch") == body("stages/final/source.patch"), "final patch stable")
    report["postprocess_static_semantic_review_performed"] = False
    report["postprocessed_content_tested"] = False
    xml = body("junit.xml"); root = ET.fromstring(xml); cases = list(root.iter("testcase"))
    keys = [(c.get("classname"),c.get("name")) for c in cases]
    check(len(cases) > 0 and len(cases) == len(set(keys)), "all unique original JUnit cases")
    bad_tags = {"failure","error","skipped"}
    check(all(not any(child.tag in bad_tags for child in c) for c in cases), "all JUnit cases no failure/error/skip")
    check(root.get("tests") == str(len(cases)) and all(root.get(k) == "0" for k in ("failures","errors","skipped")),
          "JUnit total attributes agree with parsed cases")
    for suite in root.iter("testsuite"):
        suite_cases = list(suite.findall("testcase"))
        check(suite.get("tests") == str(len(suite_cases)) and
              all(suite.get(k) == "0" for k in ("failures","errors","skipped")), "JUnit suite " + str(suite.get("name")))
    required = {}
    for name in cfg["required_tests"]:
        selected = [c for c in cases if c.get("name","").split("::")[-1] == name.split("::")[-1]]
        check(len(selected) == 1 and selected[0].get("classname") == "codex-hepta-learning-ledger",
              "unique required original case " + name)
        required[name] = {"attributes":dict(selected[0].attrib),"child_tags":[child.tag for child in selected[0]]}
    report["junit"] = {"identity":ident(xml),"tests":len(cases),"classes":dict(collections.Counter(c.get("classname") for c in cases)),
                       "failures":0,"errors":0,"skipped":0,
                       "child_tags":dict(collections.Counter(child.tag for c in cases for child in c)),
                       "cases":[{"attributes":dict(c.attrib),"child_tags":[child.tag for child in c]} for c in cases],
                       "required":required}
    check(matches(xml,receipt["junit_original"]) and matches(xml,receipt["junit"]), "receipt JUnit identities")
    check(receipt["gate_passed"] and receipt["tests_passed"] and receipt["test_source_unchanged"] and
          receipt["fix_exit_zero"] and receipt["fmt_exit_zero"] and receipt["postprocessed_content_tested"] is False,
          "truthful phase and postprocess flags")
    check(receipt["physical_memory_or_aggregate_cpu_limit_claimed"] is False and receipt["production_authority"] is False,
          "resource/authority scope")
    report["cost"] = {k:receipt[k] for k in ("pre_publication_elapsed_seconds","aggregate_reaped_cpu_seconds",
                      "usage_before_publication","limits","temporary_directory","free_disk_before")}
    report["source_pin_count"] = len(cfg["pins"]); report["command_count"] = len(commands); report["passed"] = True
except BaseException as error:
    report["error_type"] = type(error).__name__; report["error"] = str(error)
finally:
    report["reader_elapsed_seconds"] = time.monotonic()-START
    report["check_count"] = len(checks)
    (ROOT/"INDEPENDENT_VERIFICATION.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    signal.alarm(0)
print(json.dumps({k:report.get(k) for k in ("passed","check_count","source_pin_count","manifest_member_count",
                                         "archive_file_count","command_count","postprocess","error")}),flush=True)
raise SystemExit(0 if report["passed"] else 1)
