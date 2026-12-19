import collections, hashlib, json, os, pathlib, re, resource, signal, stat, sys, time, xml.etree.ElementTree as ET
# Only existing, completely received CI data. Never import an archive member.
PROFILES = json.loads(r'''{
  "private": {
    "root": "/Users/qianqi/HeptaRuntimeTasks/ndu-private-original-50386516568-v1",
    "run_id": 50386516568,
    "artifact_id": 17275675945,
    "source": "8c4bc467385f24206fce64d2c05f9e4b4758f16b",
    "tree": "14ce29df470d5c07352d0cdb875ffe1744d0fd5b",
    "base": "2bc2d45fb1d138c76a51160e2e8d8b911242f66b",
    "event": "c61ca848e5ffdfe8383d94082a8369dcb57f23a0",
    "run_blob": "fcdf2914f90d26b4e27acfc85ff5007f0d79ffc8",
    "cfg": "engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/terminal_table_update_actions_v2/RUN_ACTIONS.json",
    "pin_count": 68,
    "pin_bytes": 1087588,
    "distance": 14,
    "zip": {"bytes":1976177,"sha256":"b3e2bb952b823945a3069dcdf6d8c904629eb0d5a197177a647609771ac7ea3a","git_blob":"3620dd0441031ffeae2ef496417c6d2b09f6f378"},
    "file_members": 491,
    "uncompressed_bytes": 7995209,
    "manifest_git": "964090c6cf7fb42f7509442dace99e99f72342e4",
    "reception_sha256": "e5b04db26ce6968aeacd3671d92def347389949036715c4e060948cec574e943",
    "receipt_sha256": "35944dd1526ba57e2e275e20b09ea5e20a06e1ed6015dba83f7cf6b2078a6298",
    "phases": {"build_codex":1800,"cleanup":2,"command_deadline":4500,"final_capture":90,"fix":600,"fmt":120,"short":30,"test":1800},
    "command_labels": ["python","just","rustc","cargo","nextest","clippy","rustfmt","git","event_head","source_head","source_tree","base_ancestor","base_distance","sparse_scope","complete_source_tree","source_pinned_tree","engineering_pinned_tree","full_tree_diff","before_build_head","before_build_patch","before_build_status","before_build_names","before_build_untracked","build_codex","codex_version","before_test_head","before_test_patch","before_test_status","before_test_names","before_test_untracked","just_test","after_test_head","after_test_patch","after_test_status","after_test_names","after_test_untracked","just_fix","final_head","final_patch","final_status","final_names","final_untracked"],
    "stages": ["after_test","before_build","before_test","final"],
    "required": ["codex-hepta-agentd::native_original_sink_to_bound_training_publication_load_and_current_use","codex-hepta-agentd::reported_process_budget_counts_old_peak_and_rejects_missing_or_regressed_observation","codex-hepta-agentd::status_parser_refuses_ambiguous_units_identity_overflow_and_missing_fields","codex-hepta-bellman-operator::action_coverage_and_original_unit_raw_bounds_are_not_weakened","codex-hepta-bellman-operator::actual_freeze_units_and_new_fit_use_clocks_cancellation_and_support_are_enforced","codex-hepta-bellman-operator::actual_owner_numeric_reference_binding_has_exact_counts_and_input_words","codex-hepta-bellman-operator::actual_owner_pairs_survive_reverse_outcome_order_and_change_risk_ranking","codex-hepta-bellman-operator::controlled_owner_fit_preserves_actual_artifact_and_ledger","codex-hepta-bellman-operator::controlled_owner_fit_rejects_changed_owner_evidence_and_old_time","codex-hepta-bellman-operator::controlled_owner_fit_rejects_short_budget_and_cancelled_control","codex-hepta-bellman-operator::distinct_process_load_changes_prediction_and_rolls_back_without_retraining","codex-hepta-bellman-operator::new_rows_do_not_enter_old_cut_but_real_correction_invalidates_fit_and_use","codex-hepta-bellman-operator::numeric_observation_preserves_owner_correction_and_work_admission","codex-hepta-bellman-operator::observed_owner_fit_does_not_count_an_unfinished_cell","codex-hepta-bellman-operator::observed_owner_fit_records_success_without_inventing_memory","codex-hepta-bellman-operator::observed_owner_fit_reports_zero_completed_units_for_preflight_failures","codex-hepta-bellman-operator::observed_owner_fit_retains_partial_units_and_original_missing_cell_error"],
    "final_changed": [],
    "final_patch": {"bytes":0,"git_blob":"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391","sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
  },
  "cache": {
    "root": "/Users/qianqi/HeptaRuntimeTasks/ndu-cache-postprocess-original-50395766805-v1",
    "run_id": 50395766805,
    "artifact_id": 17274518966,
    "source": "f6c34307bdd884b577783bac6e5617779eaaaae9",
    "tree": "d0f02b1772c101b8aea870df5e1fe3b1b362dfce",
    "base": "c3955df63675bcfdb759974d914d585e21980731",
    "event": "67aef93e161c611620de7fb2073e547f163a3f8d",
    "run_blob": "4353bb8e4bf3eba723ea2c2f71259801525c9077",
    "cfg": "engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/sequence_cache_postprocess_v1/RUN_ACTIONS.json",
    "pin_count": 34,
    "pin_bytes": 778174,
    "distance": 5,
    "zip": {"bytes":1466194,"sha256":"730eec871f5abc945ee314746bb1808752f377d0187bab808e4b7372caa8c63f","git_blob":"d62feaa742e4d46e902a2de058a8bfd29a567877"},
    "file_members": 316,
    "uncompressed_bytes": 5946019,
    "manifest_git": "272925f09390cbecf4655017826c0a620f48d29e",
    "reception_sha256": "87aff22d408cd9472d50804ef7049c0cbc18bd38e96ce62843c384de13b8f41d",
    "receipt_sha256": "27797b1d9dde6ea7280ba163cfc4bb6478cb5ecbc48dc5b9213696d2db84c133",
    "phases": {"cleanup":2,"command_deadline":2040,"final_capture":90,"fix":1800,"fmt":120,"short":30},
    "command_labels": ["python","just","rustc","cargo","nextest","clippy","rustfmt","git","event_head","source_head","source_tree","base_ancestor","base_distance","sparse_scope","complete_source_tree","source_pinned_tree","engineering_pinned_tree","full_tree_diff","before_fix_head","before_fix_patch","before_fix_status","before_fix_names","before_fix_untracked","just_fix","after_fix_head","after_fix_patch","after_fix_status","after_fix_names","after_fix_untracked","just_fmt","after_fmt_head","after_fmt_patch","after_fmt_status","after_fmt_names","after_fmt_untracked","final_head","final_patch","final_status","final_names","final_untracked"],
    "stages": ["after_fix","after_fmt","before_fix","final"],
    "required": ["sequence_feature_v3::cache_v4::tests::revoked_borrow_and_owned_clone_keep_capacity_until_payloads_drop","sequence_feature_v3::cache_v4::tests::expiry_replacement_charges_old_borrow_and_preserves_expected_hash","sequence_feature_v3::cache_v4::tests::empty_cache_fences_persist_and_never_roll_back_or_admit_future_generation","sequence_feature_v3::cache_v4::tests::fence_capacity_seals_reuse_and_keeps_outstanding_loan_charge","sequence_feature_v3::cache_v4::tests::a_separately_borrowed_mask_keeps_the_retired_entry_charged","model_worker::sequence_v3::tests::cached_sequence_read_revalidates_epoch_and_preserves_the_whole_observation","native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone"],
    "final_changed": ["codex-rs/hepta-infer-core/src/sequence_feature_cache_v4.rs","codex-rs/hepta-infer-core/src/sequence_feature_cache_v4_tests.rs","codex-rs/hepta-infer-worker-host/src/model_worker_sequence_cache_v4.rs","codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3_tests.rs"],
    "final_patch": {"bytes":17898,"git_blob":"7f7fc6dcdb7a19d6cbb59884172047fa0e23366b","sha256":"f2e6d27c3d7f3287d98799b27184e497b6250e67ea54ecab1fdabfc3295e3bbd"}
  }
}''')
if len(sys.argv) != 2 or sys.argv[1] not in PROFILES:
    raise SystemExit("usage: verify_private_cache_originals.py private|cache")
PROFILE = sys.argv[1]
P = PROFILES[PROFILE]
ROOT = pathlib.Path(P["root"])
ORIGINAL = ROOT / "originals"
GATE = ORIGINAL / "gate"
CFG = P["cfg"]
SOURCE, TREE, BASE, EVENT = (P[k] for k in ("source","tree","base","event"))
EXPECTED_RUN_GIT = P["run_blob"]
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
def relative(name):
    check(type(name) is str and name and not pathlib.PurePosixPath(name).is_absolute() and
          all(x not in ("", ".", "..") for x in name.split("/")) and "\\" not in name and "\0" not in name,
          "bounded relative path " + str(name))
    return name
def version(s): return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read_file(path, cap=8*1024**2):
    check(not path.is_symlink(), "regular non-symlink " + str(path))
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        check(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular file " + str(path))
        raw = bytearray()
        while len(raw) <= before.st_size:
            block = os.read(fd, min(65536, before.st_size-len(raw)+1))
            if not block: break
            raw.extend(block)
        check(len(raw) == before.st_size and version(before) == version(os.fstat(fd)) ==
              version(os.stat(path,follow_symlinks=False)), "stable full file " + str(path))
        return bytes(raw)
    finally: os.close(fd)
def body(name): return read_file(GATE/relative(name))
def original(name): return read_file(ORIGINAL/relative(name))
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
def protected_lines(raw):
    return [s.strip() for s in raw.decode("utf-8").splitlines()
            if "DENY_ALL" in s or "grants_any" in s or s.lstrip().startswith(("#[cfg(", "#[cfg_attr("))]
def parse_junit(raw, count, required, binary_prefix=False):
    check(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw, "JUnit no DTD/entity")
    root = ET.fromstring(raw); cases = list(root.iter("testcase"))
    keys = [(c.get("classname"),c.get("name")) for c in cases]
    check(len(cases) == count == len(set(keys)), "exact unique original JUnit cases")
    check(all(not any(n.tag in {"failure","error","skipped"} for n in c) for c in cases),
          "original JUnit cases no failure/error/skip")
    check(root.get("tests") == str(count) and all(root.get(k) == "0" for k in ("failures","errors","skipped")),
          "JUnit root total attributes")
    for suite in root.iter("testsuite"):
        check(suite.get("tests") == str(len(suite.findall("testcase"))) and
              all(suite.get(k) == "0" for k in ("failures","errors","skipped")), "JUnit suite totals")
    selected = {}
    for name in required:
        binary, leaf = name.split("::",1) if binary_prefix else (None,name.split("::")[-1])
        found = [c for c in cases if c.get("name","").split("::")[-1] == leaf and
                 (binary is None or c.get("classname") == binary)]
        check(len(found) == 1, "unique required original case " + name)
        selected[name] = {"attributes":dict(found[0].attrib),"child_tags":[n.tag for n in found[0]]}
    return {"identity":ident(raw),"tests":count,"classes":dict(collections.Counter(c.get("classname") for c in cases)),
            "required":selected,"cases":[{"attributes":dict(c.attrib),"child_tags":[n.tag for n in c]} for c in cases]}
def verify_text_patch(raw, changed):
    rows = raw.splitlines(keepends=True); index = 0; found = []
    while index < len(rows):
        header = re.fullmatch(rb"diff --git a/([^\n ]+) b/([^\n ]+)\n", rows[index])
        check(header is not None and header[1] == header[2], "plain same-path full-index patch")
        name = relative(header[1].decode("utf-8")); found.append(name)
        check(name in changed and len(found) == len(set(found)), "unique allowed patch file " + name)
        old, new = body("source/"+name), body("stages/final/files/"+name)
        words = re.fullmatch(rb"index ([0-9a-f]{40})\.\.([0-9a-f]{40}) 100644\n", rows[index+1])
        check(words is not None and words[1].decode() == ident(old)["git_blob"] and
              words[2].decode() == ident(new)["git_blob"], "patch full old/new Git identity " + name)
        check(rows[index+2] == b"--- a/"+header[1]+b"\n" and rows[index+3] == b"+++ b/"+header[1]+b"\n",
              "patch exact old/new names " + name)
        index += 4; old_rows = old.splitlines(keepends=True); out = []; cursor = 0; hunks = 0
        while index < len(rows) and not rows[index].startswith(b"diff --git "):
            h = re.fullmatch(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*\n", rows[index])
            check(h is not None, "supported complete text hunk " + name)
            a,n,b,m = (int(h[1]),int(h[2] or b"1"),int(h[3]),int(h[4] or b"1"))
            start = a-1 if n else a
            check(cursor <= start <= len(old_rows), "ordered old hunk " + name)
            out.extend(old_rows[cursor:start]); check(len(out) == (b-1 if m else b), "new hunk position " + name)
            index += 1; left = []; right = []; hunks += 1
            while index < len(rows) and not rows[index].startswith((b"@@ ",b"diff --git ")):
                line = rows[index]; check(line[:1] in (b" ",b"+",b"-") and line.endswith(b"\n"), "whole patch line")
                if line[:1] != b"+": left.append(line[1:])
                if line[:1] != b"-": right.append(line[1:])
                index += 1
            check(len(left) == n and len(right) == m and old_rows[start:start+n] == left, "exact hunk preimage " + name)
            out.extend(right); cursor = start+n
        out.extend(old_rows[cursor:])
        check(hunks > 0 and b"".join(out) == new, "whole patch reconstructs exact postimage " + name)
    check(set(found) == set(changed), "patch covers all changed files")
    return found
report = {"schema":"hepta.private-cache.actual-independent-review.v1","passed":False,"profile":PROFILE,
          "run_id":P["run_id"],"artifact_id":P["artifact_id"],"source_commit":SOURCE,"source_tree":TREE,
          "base_commit":BASE,"engineering_event":EVENT,"science_or_candidate_execution":False,"checks":checks,
          "address_space_limit_enforced":False,"http_requests":0,"new_tests_executed":False,
          "memory_scope":"16 MiB existing archive member data; no OS physical-memory bound",
          "postprocessed_content_tested":False,"postprocess_static_semantic_review_performed":False,
          "patch_applied":False,"strict_interval_checked":False,"production_numeric_bound_modified":False}
try:
    reception_raw = read_file(ROOT/"RECEPTION.json")
    check(ident(reception_raw)["sha256"] == P["reception_sha256"], "fixed actual reception bytes")
    reception = json.loads(reception_raw)
    check(reception["passed"] is True and reception["all_member_crc_verified"] is True, "actual original CRC reception")
    zip_id = ident(read_file(ROOT/"original_artifact.zip"))
    check(zip_id == P["zip"] == reception["zip_identity"], "fixed complete local ZIP, no download")
    report["zip"] = zip_id; report["crc_scope"] = "pinned actual reader; no repeated ZIP decompression"
    manifest_raw = body("artifact_manifest.json")
    check(ident(manifest_raw)["git_blob"] == P["manifest_git"], "fixed original manifest bytes")
    manifest = json.loads(manifest_raw)["files"]
    check(type(manifest) is dict and len(manifest) <= 1024, "bounded manifest")
    for name,item in manifest.items(): check(matches(body(relative(name)),item), "manifest " + name)
    actual = set()
    for path in ORIGINAL.rglob("*"):
        check(not path.is_symlink(), "no symlink in originals")
        if path.is_file(): actual.add(path.relative_to(ORIGINAL).as_posix())
    expected = {"gate/"+name for name in manifest} | {"gate/artifact_manifest.json",
                "workflow_context.json","workflow_steps.json","workflow_metadata.sha256","setup/rustup.stdout","setup/rustup.stderr"}
    check(actual == expected and len(actual) == P["file_members"] <= 1024, "complete bounded archive inventory")
    observed_members = {x["path"]:x for x in reception["members"]}
    check(len(observed_members) == len(reception["members"]) and set(observed_members) == actual,
          "receiver complete unique member inventory")
    total = 0
    for name in sorted(actual):
        raw = original(name); total += len(raw)
        check(matches(raw,observed_members[name]) and observed_members[name]["crc_verified"] is True,
              "receiver identity " + name)
    check(total == P["uncompressed_bytes"] == reception["uncompressed_file_bytes"] and total <= 16*1024**2,
          "all received bytes independently re-read within 16 MiB")
    report.update(archive_file_count=len(actual),uncompressed_bytes=total,manifest_member_count=len(manifest))
    lines = original("workflow_metadata.sha256").decode("utf-8").splitlines()
    check(len(lines) == 2, "two outer metadata digests")
    names = set()
    for line in lines:
        digest, name = line.split(None, 1); name = pathlib.PurePosixPath(name.lstrip("*")).name
        names.add(name)
        check(name in {"workflow_steps.json","workflow_context.json"} and
              hashlib.sha256(original(name)).hexdigest() == digest, "outer digest " + name)
    check(names == {"workflow_steps.json","workflow_context.json"}, "outer digest names")
    context = json.loads(original("workflow_context.json"))
    check(context == {"sha":EVENT,"run_id":str(P["run_id"]),"run_attempt":"1",
                      "source_commit":SOURCE,"format_base":BASE}, "actual outer event/source/attempt")
    report["workflow_steps"] = json.loads(original("workflow_steps.json"))
    cfg_raw = body(CFG); cfg = json.loads(cfg_raw)
    check(ident(cfg_raw)["git_blob"] == EXPECTED_RUN_GIT, "published exact RUN bytes")
    check((cfg["source_commit"],cfg["source_tree"],cfg["base_commit"]) == (SOURCE,TREE,BASE), "RUN fixed binding")
    check(len(cfg["pins"]) == len({x["path"] for x in cfg["pins"]}) == P["pin_count"] and
          sum(x["bytes"] for x in cfg["pins"]) == P["pin_bytes"], "complete frozen source pins")
    for x in cfg["pins"]: check(matches(body("source/"+x["path"]), x), "original source " + x["path"])
    for x in cfg["engineering_sources"]: check(matches(body("engineering/"+x["path"]), x), "engineering " + x["path"])
    receipt_raw = body("execution_receipt.json"); receipt = json.loads(receipt_raw)
    report["receipt_identity"] = ident(receipt_raw)
    check(report["receipt_identity"]["sha256"] == P["receipt_sha256"], "fixed complete actual execution receipt")
    check([{k:p[k] for k in ("path","bytes","sha256","git_blob")} for p in receipt["verified_pins"] if p["scope"] == "source"]
          == cfg["pins"], "original actual source verification identities")
    check((receipt["source_commit"],receipt["source_tree"],receipt["format_base"],receipt["engineering_event_sha"]) ==
          (SOURCE,TREE,BASE,EVENT), "receipt source/event binding")
    commands = receipt["commands"]; bylabel = {x["label"]:x for x in commands}
    check(len(commands) == len(bylabel) and [x["label"] for x in commands] == P["command_labels"],
          "complete original ordered command sequence")
    check(receipt["limits"] == P["phases"], "original engineering limits")
    for index, row in enumerate(commands):
        saved = json.loads(body("logs/%02d_%s.json" % (index,row["label"])))
        check(saved == row, "command original " + row["label"])
        failed_fix = PROFILE == "private" and row["label"] == "just_fix"
        check(row["group_absent"] is True and
              ((failed_fix and row["exit_code"] == 143 and row["state"] == "timed_out" and row.get("timed_out") is True) or
               (not failed_fix and row["exit_code"] == 0 and row["state"] == "completed" and not row.get("timed_out"))),
              "actual command outcome/group " + row["label"])
        for stream in ("stdout","stderr"):
            check(matches(body(row[stream]["path"]),row[stream]), "command log " + row["label"] + " " + stream)
    for label,value in (("event_head",EVENT),("source_head",SOURCE),("source_tree",TREE),("base_distance",str(P["distance"]))):
        check(body(bylabel[label]["stdout"]["path"]).decode().strip() == value, "observed Git " + label)
    actual_pin_tree = tree(body(bylabel["source_pinned_tree"]["stdout"]["path"]))
    check(actual_pin_tree == {p["path"]:p["git_blob"] for p in cfg["pins"]}, "all pinned actual source tree entries")
    eng_tree = tree(body(bylabel["engineering_pinned_tree"]["stdout"]["path"]))
    eng_expected = {p["path"]:p["git_blob"] for p in cfg["engineering_sources"]}
    eng_expected[CFG[len("engineering/"):]] = EXPECTED_RUN_GIT
    if PROFILE == "cache":
        folder = pathlib.PurePosixPath(CFG[len("engineering/"):]).parent
        eng_expected.update({str(folder/"prior"/name):pin["git_blob"] for name,pin in cfg["prior_evidence"].items()})
    check(eng_tree == eng_expected, "all pinned actual engineering tree entries")
    complete_tree = tree(body(bylabel["complete_source_tree"]["stdout"]["path"]))
    check(all(complete_tree[p["path"]] == p["git_blob"] for p in cfg["pins"]), "complete original workspace tree covers pins")
    changes = nulnames(body(bylabel["full_tree_diff"]["stdout"]["path"]))
    check({p for p in changes if p.endswith(".rs")} == set(cfg["changed_rust"]), "exact frozen source Rust changes")
    report["full_source_tree_entries"] = len(complete_tree); report["source_base_changed_paths"] = changes
    packages = ["codex-hepta-bellman-operator","codex-hepta-agentd"] if PROFILE == "private" else cfg["packages"]
    specs = {"just_fix":("just",["fix","-p",packages[0],"-p",packages[1]],600 if PROFILE == "private" else 1800)}
    if PROFILE == "private":
        specs.update(build_codex=("cargo",["build","--locked","-p","codex-cli","--bin","codex"],1800),
                     just_test=("just",["test","--locked","-p",packages[0],"-p",packages[1],"--success-output","immediate"],1800))
        check("just_fmt" not in bylabel and receipt["phases"]["just_fmt"] == {"exit_code":None,"state":"not_started"},
              "private fmt actually never started")
    else: specs["just_fmt"] = ("just",["fmt","--base",BASE],120)
    for label,(tool,args,limit) in specs.items():
        row = bylabel[label]
        check(row == receipt["phases"][label] and pathlib.PurePosixPath(row["argv"][0]).name == tool and
              row["argv"][1:] == args and row["timeout_seconds"] == limit, "exact phase arguments/limit " + label)
        check(row["elapsed_seconds"] >= limit if row.get("timed_out") else 0 < row["elapsed_seconds"] < limit,
              "actual phase elapsed/outcome " + label)
    report["phases"] = receipt["phases"]
    report["command_count"] = len(commands)
    report["command_logs"] = [{"label":x["label"],"stdout":x["stdout"],"stderr":x["stderr"],
                              "state":x["state"],"group_absent":x["group_absent"]} for x in commands]
    env = receipt["environment"]
    check(all(env[k] == "1" for k in ("CARGO_BUILD_JOBS","NEXTEST_TEST_THREADS","RUST_TEST_THREADS")) and
          env["RUSTUP_TOOLCHAIN"] == "1.96.0", "original single-worker environment")
    temp = receipt["temporary_directory"]
    check(temp["path"] == env["TMPDIR"] and temp["mode"] == "0o700" and
          temp["path"].startswith("/tmp/ht-"), "original short private temporary path")
    pin_paths = {p["path"] for p in cfg["pins"]}
    stages = set(P["stages"])
    check(set(receipt["snapshots"]) == stages, "all actual stages; no invented post-timeout snapshot")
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
            if PROFILE == "private" or stage in {"before_fix","after_fix"}:
                check(matches(data,p), "unchanged source at actual stage " + stage + " " + p["path"])
            if p["path"] in cfg["changed_rust"]:
                check(protected_lines(data) == protected_lines(body("source/"+p["path"])),
                      "protected source lines unchanged " + stage + " " + p["path"])
        check(set(computed_changed) == set(snapshot["tracked_changed"]) and
              set(computed_changed) <= set(cfg["changed_rust"]), "independent stage changed scope " + stage)
        check(matches(body("stages/"+stage+"/source.patch"),snapshot["patch"]), "stage patch identity " + stage)
        check(snapshot["allowed_fix_scope"] is True and not snapshot["untracked"], "stage declared scope " + stage)
        check(body(bylabel[stage+"_head"]["stdout"]["path"]).decode().strip() == SOURCE and
              set(nulnames(body(bylabel[stage+"_names"]["stdout"]["path"]))) == set(computed_changed) and
              not nulnames(body(bylabel[stage+"_untracked"]["stdout"]["path"])) and
              body(bylabel[stage+"_patch"]["stdout"]["path"]) == body("stages/"+stage+"/source.patch"),
              "actual stage Git logs " + stage)
        check(snapshot["worktree_clean"] == (not body(bylabel[stage+"_status"]["stdout"]["path"])) and
              snapshot["pinned_bytes_unchanged"] == (not computed_changed), "independent stage clean flags " + stage)
        report["postprocess"][stage] = {"changed":computed_changed, "patch":ident(body("stages/"+stage+"/source.patch")),
                                       "changed_files":{p:snapshot["files"][p] for p in computed_changed}}
    final = receipt["snapshots"]["final"]
    check(set(final["tracked_changed"]) == set(P["final_changed"]) and final["patch"] == P["final_patch"],
          "actual final changed set and full patch identity")
    if PROFILE == "private":
        check(all(not s["tracked_changed"] and s["worktree_clean"] for s in receipt["snapshots"].values()),
              "private all actual source snapshots unchanged")
        report["junit"] = parse_junit(body("junit.xml"),391,P["required"],True)
        check(report["junit"]["classes"] == receipt["junit"]["observed_by_binary"],
              "complete original JUnit binary class counts match receipt")
        family_counts = collections.Counter()
        for binary, count in report["junit"]["classes"].items():
            family_counts[binary.split("::",1)[0]] += count
        check(dict(family_counts) == {"codex-hepta-bellman-operator":68,"codex-hepta-agentd":323},
              "391 actual cases in exact Bellman 68 and Agentd 323 families")
        check(matches(body("junit.xml"),receipt["junit"]) and receipt["junit"]["observed_testcases"] == 391,
              "complete original JUnit bytes and actual 391 count match receipt")
        check({k:v["attributes"] for k,v in report["junit"]["required"].items()} == receipt["junit"]["required_tests"],
              "exact 17 original required testcase attribute dictionaries match receipt")
        check(receipt["junit"]["all_attempts_success_claimed"] is False, "no all-retry-attempt success claim")
        binary = receipt["codex_binary"]
        check(receipt["codex_build_passed"] is True and receipt["codex_binary_unchanged"] is True and
              binary["before_test"] == binary["final"] and binary["source_commit"] == SOURCE and
              binary["source_tree"] == TREE and env["CARGO_BIN_EXE_codex"] == binary["path"] and
              bylabel["codex_version"]["argv"] == [binary["path"],"--version"] and
              body(bylabel["codex_version"]["stdout"]["path"]).decode().strip() == binary["reported_version"],
              "same-source CLI recorded build/path/version/unchanged identity")
        report["codex_binary_recorded_identity"] = binary; report["codex_binary_bytes_rehashed_here"] = False
        marker = b"HEPTA_OWNER_NUMERIC_V1 "; payloads = []; locations = []; observed = set(); summary = []
        expected = {(e,a) for e in ("3f50000000000000","3fe6666666666666","4030000000000000")
                    for a in ("72656164","6162737461696e")}
        for stream in ("stdout","stderr"):
            name = bylabel["just_test"][stream]["path"]; offset = 0
            for number,line in enumerate(body(name).splitlines(keepends=True),1):
                index = line.find(marker)
                if index >= 0:
                    check(line.count(marker) == 1, "one numeric marker in original line")
                    payload = line[index+len(marker):].rstrip(b"\r\n")
                    check(len(payloads) < 6 and len(payload) <= 64*1024, "six bounded original numeric rows")
                    value = json.loads(payload); estimate = value["estimate"]; source = value["source"]
                    key = (estimate["eta_f64_bits"],source["action_id_hex"])
                    check(value["schema"] == "owner-terminal-rust-numeric-observation-v1" and value["fixture_only"] is True and
                          key in expected and key not in observed, "unique original eta/action numeric fixture")
                    raw = bytes.fromhex(value["input_json_hex"]); argument = json.loads(raw)
                    check(raw.hex() == value["input_json_hex"] and hashlib.sha256(raw).hexdigest() == value["input_sha256"],
                          "original numeric input bytes and SHA")
                    atoms = [{"count":x["count"],"reward_q32_raw":x["reward_q32_raw"],
                              "continuation_f64_bits":"0000000000000000"} for x in source["atoms"]]
                    check(argument == {"eta_f64_bits":key[0],"point_f64_bits":estimate["value_f64_bits"],"atoms":atoms} and
                          [(x["count"],x["reward_q32_raw"]) for x in atoms] ==
                          ([(1,-4294967296),(2,4294967296)] if key[1] == "72656164" else [(2,0)]),
                          "exact integer-count/word input, no entropic reevaluation")
                    check(source["sample_count"] == sum(x["count"] for x in atoms) and
                          source["authority_grants_any"] is False and estimate["authority_grants_any"] is False and
                          source["synthetic"] is True and estimate["numerical_error_bound"] is None and
                          estimate["population_error_bound"] is None, "original fixture and None/deny scope")
                    check(hashlib.sha256(b"hepta.owner-terminal-joint.numeric-observation.v1"+
                          bytes.fromhex(value["owner_output_digest"])+bytes.fromhex(value["input_sha256"])).hexdigest() ==
                          value["observation_digest"], "numeric observation hash binds original input and owner output")
                    observed.add(key); payloads.append(payload+b"\n")
                    locations.append({"origin":name,"line":number,"marker_byte_offset":offset+index,
                                      "raw_line":ident(line),"extracted_json":ident(payload)})
                    summary.append({"eta_bits":key[0],"action_hex":key[1],"value_bits":estimate["value_f64_bits"],
                                    "input":ident(raw),"observation_digest":value["observation_digest"]})
                offset += len(line)
        check(observed == expected and b"".join(payloads) == body("numeric_observations.jsonl") and
              locations == json.loads(body("numeric_observation_locations.json")) and
              matches(b"".join(payloads),receipt["numeric_observations"]), "exact six original lines and byte locations")
        report["numeric"] = {"rows":summary,"locations":locations,"original_lines_reconstructed":True,
                             "owner_binding_framing_recomputed":False,"strict_interval_checked":False}
        check(receipt["gate_passed"] is False and receipt["tests_passed"] is True and
              receipt["test_source_unchanged"] is True and receipt["fix_exit_zero"] is False and
              receipt["fmt_exit_zero"] is False and receipt["error"] == "ValueError('command timeout')" and
              receipt["numeric_observations_retained"] is True, "private original fix timeout preserved")
    else:
        check("just_test" not in bylabel and "build_codex" not in bylabel and
              receipt["tests_executed_this_gate"] is False and receipt["cli_build_executed_this_gate"] is False,
              "cache new gate contains no test or CLI build")
        for name,pin in cfg["prior_evidence"].items():
            check(matches(body("prior/"+name),pin), "four pinned prior originals " + name)
        prior = json.loads(body("prior/receipt.json")); prior_cfg = json.loads(body("prior/RUN_ACTIONS.original.json"))
        pc = json.loads(body("prior/workflow_context.json"))
        check(pc == {"sha":"7c6aef7e557b5397e68ec01f46d9dca82f81df26","run_id":"50373299389","run_attempt":"1",
                     "source_commit":SOURCE,"format_base":BASE}, "exact earlier source test event")
        check((prior["source_commit"],prior["source_tree"],prior["format_base"],prior["engineering_event_sha"]) ==
              (SOURCE,TREE,BASE,pc["sha"]) and
              all(prior_cfg[k] == cfg[k] for k in ("pins","changed_rust","packages","required_tests")),
              "same earlier source and test scope")
        check([{k:p[k] for k in ("path","bytes","sha256","git_blob")} for p in prior["verified_pins"] if p["scope"] == "source"]
              == cfg["pins"], "prior actual complete source identities")
        test, fix = prior["phases"]["just_test"],prior["phases"]["just_fix"]
        check(test["argv"][1:] == ["test","--locked","-p",packages[0],"-p",packages[1]] and test["exit_code"] == 0 and
              test["state"] == "completed" and test["group_absent"] is True and not test.get("timed_out") and
              prior["tests_passed"] is True and prior["test_source_unchanged"] is True,
              "earlier whole-crate test actually succeeded")
        check(prior["gate_passed"] is False and fix["state"] == "timed_out" and fix["timeout_seconds"] == 600 and
              fix["group_absent"] is True and prior["phases"]["just_fmt"]["state"] == "not_started",
              "earlier cache fix600 timeout not overwritten")
        for stage in ("before_test","after_test","final"):
            snap = prior["snapshots"][stage]
            check(snap["worktree_clean"] is True and snap["pinned_bytes_unchanged"] is True and
                  not snap["tracked_changed"] and not snap["untracked"] and set(snap["files"]) == pin_paths,
                  "prior unchanged source stage " + stage)
            for p in cfg["pins"]:
                pin = {k:p[k] for k in ("bytes","sha256","git_blob")}
                check(snap["files"][p["path"]]["before"] == pin == snap["files"][p["path"]]["after"],
                      "prior before/after source identity " + stage + " " + p["path"])
        report["prior_junit"] = parse_junit(body("prior/junit.xml"),236,P["required"])
        check(matches(body("prior/junit.xml"),prior["junit_original"]) and
              report["prior_junit"]["required"] == receipt["prior_test_evidence"]["required_tests"],
              "prior XML parsed independently, not new tests")
        for name in pin_paths:
            check(body("stages/after_fmt/files/"+name) == body("stages/final/files/"+name), "stable final postimage " + name)
        patch = body("stages/final/source.patch")
        check(patch == body("stages/after_fmt/source.patch") and len(P["final_changed"]) == 4, "same four-file fmt patch")
        report["patch_text"] = patch.decode("utf-8")
        report["patch_exact_reconstruction"] = verify_text_patch(patch,P["final_changed"])
        check(receipt["gate_passed"] is True and receipt["prior_tests_verified"] is True and
              receipt["fix_exit_zero"] is True and receipt["fmt_exit_zero"] is True and
              receipt["semantic_equivalence_established"] is False, "cache actual postprocess-only success")
    check(receipt["postprocessed_content_tested"] is False and receipt["final_capture_complete"] is True and
          receipt["physical_memory_or_aggregate_cpu_limit_claimed"] is False and receipt["production_authority"] is False,
          "resource, final capture, postprocess and authority scope")
    report["original_gate_passed"] = receipt["gate_passed"]
    report["source_pin_count"] = len(cfg["pins"])
    report["cost"] = {k:receipt[k] for k in ("pre_publication_elapsed_seconds","aggregate_reaped_cpu_seconds",
                      "usage_before_publication","limits","temporary_directory","free_disk_before")}
    check(receipt["peak_RSS_values_not_additive"] is True and receipt["gate_command_replays"] == 0 and
          receipt["scientific_trial"] is False, "original non-additive RSS and no replay/science")
    recorded_cpu = sum(x["user_cpu_seconds"]+x["system_cpu_seconds"] for x in receipt["usage_before_publication"].values())
    check(abs(recorded_cpu-receipt["aggregate_reaped_cpu_seconds"]) <= 1e-8, "reported self plus reaped-child CPU")
    report["reader_source_identity"] = ident(read_file(pathlib.Path(__file__),256*1024))
    report["passed"] = True
except BaseException as error:
    report["error_type"] = type(error).__name__; report["error"] = str(error)
finally:
    report["reader_elapsed_seconds"] = time.monotonic()-START
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report["reader_usage"] = {"user_cpu_seconds":usage.ru_utime,"system_cpu_seconds":usage.ru_stime,
                             "maxrss_bytes":usage.ru_maxrss,"platform":sys.platform}
    report["reader_limits"] = {"cpu":resource.getrlimit(resource.RLIMIT_CPU),
                              "fsize":resource.getrlimit(resource.RLIMIT_FSIZE),"core":resource.getrlimit(resource.RLIMIT_CORE),
                              "alarm_seconds":30,"address_space_limit_enforced":False}
    report["check_count"] = len(checks)
    raw_report = (json.dumps(report,indent=2,allow_nan=False)+"\n").encode("utf-8")
    if len(raw_report) > 8*1024**2:
        report = {"schema":report["schema"],"profile":PROFILE,"passed":False,"error":"report exceeds 8 MiB",
                  "check_count":len(checks),"raw_originals_modified":False,"verification_report_truncated":True}
        raw_report = (json.dumps(report,indent=2)+"\n").encode()
    target = ROOT/"INDEPENDENT_VERIFICATION_V3.json"
    fd = os.open(str(target),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw_report); stream.flush(); os.fsync(stream.fileno())
    signal.alarm(0)
print(json.dumps({k:report.get(k) for k in ("profile","passed","original_gate_passed","check_count",
                                         "source_pin_count","archive_file_count","command_count","error")}),flush=True)
raise SystemExit(0 if report["passed"] else 1)
