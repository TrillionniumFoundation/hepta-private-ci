"""Replay the fixed mainline delta offline in throwaway local repositories."""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import stat
import subprocess
import sys
import tempfile
import tomllib
import zipfile

PIN = "99a54c37953d8681597c405f4430dd8dea4d53ee5889e2d846d1f05a64dadd0f"
BATCH = "research/cell_system_review_20261229"
LANE = "scripts/hepta-lane-d-semantic-conformance.py"
SCOPE = "scripts/test_hepta_lane_d_scope.py"
DECLARED = "scripts/test_hepta_lane_d_truth_boundary.py"
CHECKOUT = "scripts/test_hepta_cognitive_migration_checkout.py"
BINDINGS = "docs/modules/CARGO_BINDINGS.json"
REGTEST = "scripts/test_hepta_module_registry.py"
PREFLIGHT = "tools/hcsn/qualification_20261229/renewal_inputs.py"
SQL = "codex-rs/hepta-memory/migrations/"
RUST = "codex-rs/hepta-memory/src/cognitive_store.rs"
FAILURES = (
    "test_unpinned_windows_checkout_reproduces_the_native_ci_failure",
    "test_descriptive_caller_wording_does_not_mint_execution_or_block_read_only_source",
    "test_repository_drift_is_machine_readable",
)


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def unique(pairs):
    need(len(dict(pairs)) == len(pairs), "duplicate key")
    return dict(pairs)


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def checked(raw, pin):
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "byte identity")
    key = pin.get("git_blob", pin.get("git_blob_sha"))
    if key:
        need(blob(raw) == key, "Git blob")
    return raw


def safe(name):
    path = PurePosixPath(name)
    need(path.parts and not path.is_absolute() and ".." not in path.parts
         and str(path) == name and "\\" not in name and ":" not in name, "relative name")
    return path


def read(root, name):
    path = root
    for part in safe(name).parts:
        path = path / part
        need(not path.is_symlink(), "symlink")
    need(path.is_file() and path.stat().st_size <= 4_000_000, "regular input")
    return path.read_bytes()


def archive(raw, size):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = z.infolist()
        need(len(rows) == len(set(z.namelist())) == size, "ZIP membership")
        need(sum(i.file_size for i in rows) < 4_000_000, "ZIP limit")
        out = {}
        for i in rows:
            need(not i.is_dir() and not stat.S_ISLNK(i.external_attr >> 16)
                 and not i.flag_bits & 1, "ZIP type")
            out[str(safe(i.filename))] = z.read(i)
    return out


def delta(root, pins):
    out = {}
    parents = {"ci": BATCH + "/ci_input_v2", "gov": BATCH + "/governance_classifier_v2",
               "migration": BATCH + "/migration_checkout_fix_v1",
               "validation": BATCH + "/validation", "scripts": "scripts"}
    grouped = {}
    for row in pins["delta"]:
        key = row["key"]
        group, leaf = key.split("/")
        base = parents[group]
        if group in ("ci", "gov"):
            if group not in grouped:
                here = root / base
                need(not here.is_symlink() and here.resolve().is_relative_to(root), "tree")
                choices = [p.relative_to(root).as_posix() for p in here.iterdir()
                           if p.is_dir() and not p.is_symlink()
                           and sha((p.relative_to(root).as_posix() + "/" + leaf).encode())
                           == row["path_sha256"]]
                need(len(choices) == 1, "group path")
                grouped[group] = choices[0]
            base = grouped[group]
        relative = base + "/" + leaf
        need(sha(relative.encode()) == row["path_sha256"] and key not in out, "delta path")
        out[key] = checked(read(root, relative), row)
    modified = {r["key"] for r in pins["delta"] if r["status"] == "modified"}
    need(len(out) == 75 and sum(map(len, out.values())) == 1_555_696, "delta coverage")
    need(modified == {LANE, CHECKOUT}
         and sum(r["status"] == "added" for r in pins["delta"]) == 73, "delta roles")
    need(pins["merge_base"] == pins["base"] and pins["commits"] == 10, "range")
    return out


def supplementary(head, base, gov, pins):
    extra = {name: checked(read(head, name), row)
             for name, row in pins["gov_and_head"].items()}
    extra[BINDINGS] = checked(read(head, BINDINGS), pins["head_registry"])
    extra[PREFLIGHT] = checked(read(head, PREFLIGHT), pins["ci_inputs_and_sources"][PREFLIGHT])
    for name, git in pins["gov_and_head_manifests"].items():
        data = read(head, name)
        need(blob(data) == git, "manifest Git blob")
        extra[name] = data
    old_lane = checked(read(base, LANE), pins["lane_before"])
    old_bindings = checked(read(gov, BINDINGS), pins["gov_registry"])
    return extra, old_lane, old_bindings


def checkout_sources(head, pins):
    for key in ("ci_inputs_and_sources", "gov_three"):
        for name, row in pins[key].items():
            checked(read(head, name), row)
    x = pins["ci_inventory_origin"]
    origin = parse(checked(read(head, x["path"]), x))
    return origin[x["field"]]


def execute(files, args, tests, failures=(), reasons=()):
    """Use a new private directory for each independent invocation."""
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as place:
        root = Path(place).resolve()
        for name, raw in files.items():
            dest = root / safe(name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(raw)
        templates = root / "empty"
        templates.mkdir()
        conf = root / "gitconfig"
        conf.write_bytes(b"")
        env = dict(PATH=os.defpath, HOME=str(root), XDG_CONFIG_HOME=str(root),
                   TMPDIR=str(root), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(conf),
                   GIT_TEMPLATE_DIR=str(templates), GIT_ALLOW_PROTOCOL="file",
                   GIT_TERMINAL_PROMPT="0", LC_ALL="C")
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", *args],
                              cwd=root, env=env, capture_output=True, timeout=120)
        log = proc.stderr.decode("utf8")
        names = re.findall(r"^FAIL: (\w+) ", log, re.M)
        need(proc.returncode == int(bool(failures)), "execution exit")
        need(re.search(rf"^Ran {tests} tests? in ", log, re.M), "execution count")
        need(tuple(names) == failures and all(token in log for token in reasons), "failure match")
        terminal = f"FAILED (failures={len(names)})" if names else "OK"
        need(log.rstrip().endswith(terminal), "execution summary")
        summary = {"tests": tests, "pass": tests - len(names), "fail": len(names),
                   "exit": proc.returncode}
        if proc.stdout:
            need(args == [LANE, "self-test"], "unexpected standard output")
            receipt = parse(proc.stdout)
            need(receipt["testsRun"] == tests and receipt["authorityGranted"] is False
                 and receipt["status"] == "PASS_HEPTA_LANE_D_SELF_TEST", "Lane D receipt")
        elif args == [LANE, "self-test"]:
            raise ValueError("missing Lane D receipt")
        return summary


def lane(files, extra, old_lane):
    support = {key: extra[key] for key in (
        SCOPE, "docs/modules/utility.ndu/IMPLEMENTATION_MAP.json",
        "codex-rs/hepta-agentd/src/intelligence_product.rs")}
    original = execute({**support, LANE: old_lane},
                       [SCOPE, "-v", "LaneDTruthBoundaryTests." + FAILURES[1]], 1,
                       (FAILURES[1],), ("SystemExit not raised",))
    current = {**support, LANE: files[LANE], DECLARED: files[DECLARED]}
    return {"baseline_exact_regression": original,
            "declared_callers": execute({LANE: files[LANE], DECLARED: files[DECLARED]},
                                        [DECLARED, "-v"], 8),
            "prior_scope_including_regression": execute(current, [SCOPE, "-v"], 20),
            "combined_discovery_same_tests": execute(current, [LANE, "self-test"], 28),
            "authority_granted": False}


def registry(extra, old_bindings):
    members = {p: raw for p, raw in extra.items() if p.endswith("/Cargo.toml")}
    crates = {str(PurePosixPath(p).parent): tomllib.loads(data.decode())["package"]["name"]
              for p, data in members.items()}
    need(len(crates) == 53 and all(n.startswith("codex-hepta-") for n in crates.values()),
         "manifest subset")
    files = {name: extra[name] for name in (REGTEST, "scripts/hepta_module_registry.py",
                                             "docs/modules/MODULES.json")}
    runner = ("import sys, unittest\nsys.path.insert(0, 'scripts')\n"
              "unittest.main(module=None)\n")
    selector = "test_hepta_module_registry.ModuleRegistryTests." + FAILURES[2]
    result = {"manifest_subset": len(crates), "full_tree_discovery": False}
    for key, payload, count in (("gov_baseline", old_bindings, 51),
                                ("head", extra[BINDINGS], 52)):
        owners = [x["packagePath"] for x in parse(payload)["bindings"]]
        missing = sorted(set(crates) - set(owners))
        need(len(owners) == len(set(owners)) == count and len(missing) == 53 - count,
             "registry ownership")
        need("codex-rs/hepta-compiled-use" in missing, "unbound crate")
        run = execute({**members, **files, BINDINGS: payload},
                      ["-c", runner, "-v", selector], 1, (FAILURES[2],),
                      (f"AssertionError: {count} != 53",))
        result[key] = {"bound": count, "unbound": missing, "test": run}
    return result


def oracle(sqls, objects):
    with sqlite3.connect(":memory:") as db:
        for content in sqls:
            db.executescript(content.decode())
        data = [b"hepta:cognitive:required-schema-oracle:v1", len(objects).to_bytes(8, "big")]
        for name, kind in sorted(objects):
            record = db.execute("SELECT type, sql FROM sqlite_schema WHERE name = ?", (name,)).fetchone()
            need(record and record[0] == kind, "schema object")
            data.extend([name.encode(), kind.encode(), record[1].encode()])
        return sha(b"".join(len(item).to_bytes(8, "big") + item for item in data))


def migration(files, pins):
    get = lambda name: files["migration/" + name]
    index = parse(get("INDEX.json"))
    for row in index["evidence_files"]:
        checked(get(row["path"]), row)
    need(len(index["evidence_files"]) == 22, "migration evidence")
    fixed = checked(files[CHECKOUT], index["production_source"])
    freeze = parse(get("SOURCE_FREEZE.json"))
    bundle = archive(checked(get("SOURCE_INPUTS.zip"), freeze["archive"]), 37)
    rows = freeze["files"]
    need(len(rows) == len(bundle) == len({(r["context"], r["path"]) for r in rows}),
         "migration membership")
    for row in rows:
        need(freeze["heads"][row["context"]] == row["source_commit"], "migration revision")
        checked(bundle[row["context"] + "/" + row["path"]], row)
    saved = parse(get("PROVENANCE.json"))["observed_oracles"]
    after = parse(get("AFTER.json"))
    need(after["candidate"]["sha256"] == index["tested_preformat_source"]["sha256"]
         and sha(fixed) != after["candidate"]["sha256"], "formatted identity")
    result = {"members": len(bundle), "heads": freeze["heads"],
              "replayed_script_sha256": sha(fixed), "prior_script_sha256": after["candidate"]["sha256"]}
    first = None
    for variant, count, size in (("historical", 15, 128), ("current", 16, 131)):
        local = {p.split("/", 1)[1]: data for p, data in bundle.items() if p.startswith(variant + "/")}
        checked(local[CHECKOUT], pins["checkout_before"])
        sqls = [local[name] for name in sorted(local) if name.startswith(SQL)]
        need(len(sqls) == count and all(b"\r" not in x for x in sqls), "migration bytes")
        src = local[RUST].decode()
        body = src.split("const REQUIRED_SCHEMA_OBJECTS:")[1].split("const REQUIRED_SCHEMA_ORACLE_SHA256:")[0]
        objects = re.findall(r'\(\s*"([^"]+)",\s*"([^"]+)"\s*,?\s*\)', body)
        need(len(objects) == len(set(objects)) == size, "schema set")
        lf = oracle(sqls, objects)
        converted = [raw.replace(b"\n", b"\r\n") for raw in sqls]
        crlf = oracle(converted, objects)
        need(lf == saved[variant]["observed_lf"] == saved[variant]["expected_lf"]
             and crlf == saved[variant]["observed_unpinned_crlf"] and lf != crlf, "oracle")
        if first is None:
            first = (sqls, objects, lf, crlf)
            original = execute(local, [CHECKOUT, "-v"], 2)
        else:
            need(sqls[:15] == first[0] and set(first[1]) < set(objects)
                 and oracle(sqls, first[1]) == first[2]
                 and oracle(converted, first[1]) == first[3], "object subset")
            original = execute(local, [CHECKOUT, "-v"], 2, (FAILURES[0],), (first[3], crlf))
        rerun = execute({**local, CHECKOUT: fixed}, [CHECKOUT, "-v"], 2)
        result[variant] = {"sql": count, "objects": size, "lf": lf, "crlf": crlf,
                           "original": original, "formatted": rerun}
    result["current_sql_with_old_objects_restores_both"] = True
    corrected = {**local, CHECKOUT: fixed}
    positive = "test_windows_checkout_preserves_the_exact_migration_schema"
    for trial in after["attempts"]:
        mutation = trial["mutation"]
        if not mutation:
            continue
        path = mutation["fixture_path"]
        variant = mutation["kind"]
        original = corrected[path]
        if variant == "remove_lf_pin":
            target = positive
            changed = original.replace((SQL + "*.sql text eol=lf\n").encode(), b"")
            required = (crlf, lf)
        else:
            need(variant == "alter_trigger_message" and mutation["replacement_count"] == 1,
                 "control mutation")
            target = FAILURES[0]
            changed = original.replace(mutation["old"].encode(), mutation["new"].encode(), 1)
            drift = oracle(sqls[:-1] + [changed], objects)
            need(drift != lf, "restored LF still differs")
            required = (drift, lf)
            result["mutated_sql_after_lf"] = drift
        need(sha(original) == mutation["before_sha256"]
             and sha(changed) == mutation["after_sha256"], "control bytes")
        result[variant] = execute({**corrected, path: changed},
                                  [CHECKOUT, "-v", "CognitiveMigrationCheckoutTests." + target],
                                  1, (target,), required)
    need("alter_trigger_message" in result and "remove_lf_pin" in result, "control pair")
    return result


def numerical(files, extra, pins, origin):
    idx = parse(files["ci/INDEX.json"])
    for row in idx["primary_objects"]:
        checked(files["ci/" + row["path"]], row)
    entries = archive(files["ci/hcsn-numerical-results.zip"], 24)
    need(idx["archive_member_count"] == len(idx["archive_members"]) == 24, "CI count")
    need({row["path"] for row in idx["archive_members"]} == set(entries), "CI list")
    for row in idx["archive_members"]:
        data = checked(entries[row["path"]], row)
        need(len(data.splitlines()) == row["lines"], "CI member lines")
    summary = parse(entries["SUMMARY.json"])
    pre = parse(entries["INPUT_PREFLIGHT.json"])
    need(summary["github_sha"] == idx["head_sha"] == pins["ci_head"], "CI revision")
    need(summary["selection"] == idx["selection"] == "all" and summary["all_sections_passed"]
         and idx["wrapper_elapsed_seconds"] == summary["elapsed_seconds"], "CI summary")
    declarations = {}
    for node in ast.parse(extra[PREFLIGHT]).body:
        if isinstance(node, ast.Assign):
            declarations[node.targets[0].id] = ast.literal_eval(node.value)
    paths = declarations["REQUIRED_PATHS"]
    observed = pre["observed_sha256"]
    sources = summary["source_sha256"]
    need(pre == summary["input_preflight"] and pre["passed"] is True and pre["errors"] == {}
         and pre["required_count"] == pre["observed_count"] == len(paths) == len(observed) == 39
         and set(observed) == set(paths), "preflight membership")
    need(pre["path_set_origin"] == declarations["PATH_SET_ORIGIN"]
         and all(pins["ci_inventory_origin"][k] == v for k, v in pre["path_set_origin"].items())
         and pre["preflight_sha256"] == sha(extra[PREFLIGHT]), "preflight source")
    if origin is not None:
        need(origin == observed, "historical inventory")
    risk = summary["sections"]["renewal_risk"]
    need(risk["required_input_binding_passed"] is True
         and observed == risk["result"]["frozen_before_sha256"]
         == risk["result"]["frozen_after_sha256"], "renewal input maps")
    need(len(sources) == 27 and not set(sources).intersection(observed), "source list")
    expected = {p: row["sha256"] for p, row in pins["ci_inputs_and_sources"].items()}
    need({**sources, **observed} == expected, "GitHub input identity")
    sections = summary["sections"]
    need(idx["section_count"] == len(sections) == len(idx["sections"]) == 8
         and {row["section"] for row in idx["sections"]} == set(sections), "sections")
    counts = {}
    for row in idx["sections"]:
        name = row["section"]
        part = sections[name]
        need(row["passed"] is part["passed"] is True, "section status")
        raw = entries[row["member"]]
        if name == "torch_long_duration":
            need(part == {"passed": True, "tests": 4, "failures": 0, "errors": 0}
                 and row["tests"] == 4 and row["errors"] == row["failures"] == 0
                 and len(re.findall(rb"^test_.*\.\.\. ok$", raw, re.M)) == 4
                 and b"Ran 4 tests in" in raw and raw.rstrip().endswith(b"OK"), "torch")
            counts[name] = {"tests": 4}
            continue
        result = parse(raw)
        need(row["member"] == name + ".json" and part["result"] == result
             and part["returncode"] == row["returncode"] == 0
             and entries[name + ".stderr"] == b"" and entries[name + ".stdout"], "section data")
        if "checks" in result:
            need(result["checked"] == result["passed"] == len(result["checks"])
                 == row["checked"] == row["passed_checks"]
                 and all(x["passed"] is True for x in result["checks"]), "checks")
            counts[name] = {"checks": result["checked"]}
        else:
            need(result["all_checks_passed"] is row["all_checks_passed"] is True, "status")
            counts[name] = {"all_checks_passed": True}
    log = files["ci/JOB.log"]
    need(len(re.findall(rb"test_\w+ .*\.\.\. ok\s*$", log, re.M)) == 8
         and re.search(rb"Ran 8 tests in .+?\n.*\n.*\bOK\b", log)
         and b'"all_sections_passed": true' in log, "job regressions")
    theta = sections["theta_memory"]["result"]["frozen_readout_edit"]
    hx = sections["hx_renewal"]["result"]["hx_reference"]
    readout = sections["hx_readout"]["result"]
    coord = readout["coordinate_replay"]
    fields = ("profiles_requested", "admitted", "outside_sufficient_domain_or_original_kernel")
    domain = {k: hx[k] for k in fields[:2]}
    domain[fields[2]] = len(hx[fields[2]])
    need(tuple(domain.values()) == (41, 28, 13), "domain limit")
    need(theta["candidate_admitted"] is theta["heldout_quality_gate_passed"] is False
         and theta["edited_heldout_sse"] > theta["baseline_heldout_sse"]
         and theta["edited_train_sse"] < theta["baseline_train_sse"], "holdout rejection")
    need(readout["changed_dynamics_replay"]["admitted"] is False
         and coord["stale_candidate"]["admitted"] is False
         and coord["corrected_columns"]["admitted"] is True, "readout boundary")
    return {"archived_ci_head": pins["ci_head"], "new_model_runs": 0, "members": len(entries),
            "sections": counts, "input_regression_passes": 8, "inputs_matched": len(observed),
            "source_entries_matched": len(sources), "before_after_equal": True,
            "hx_domain": domain,
            "theta": {k: theta[k] for k in ("candidate_admitted", "heldout_quality_gate_passed",
                      "baseline_train_sse", "edited_train_sse", "baseline_heldout_sse",
                      "edited_heldout_sse", "train_count", "heldout_count", "actual_retained_drift")},
            "changed_dynamics_admitted": False, "stale_columns_admitted": False,
            "corrected_columns_admitted": True}


def governance(files, pins):
    def data(name):
        return files["gov/" + name]
    index = parse(data("DELIVERY_INDEX.json"))
    need(index["artifact_file_count_excluding_index"] == len(index["artifact_files"]) == 43,
         "GOV index")
    for entry in index["artifact_files"]:
        checked(data(entry["name"]), entry)
    final = parse(data("FINAL_FREEZE_05.json"))
    sources = pins["gov_three"]
    need(len(sources) == len(final["sources"]) == 3 and final["source_identity_unchanged"],
         "classifier sources")
    for row in final["sources"]:
        expected = sources[row["path"]]
        need(row["git_blob_sha"] == expected["git_blob"] and row["bytes"] == expected["bytes"]
             and row["sha256"] == expected["sha256"], "GOV source identity")
    sums = {line[66:].split("/")[-1]: line[:64] for line in data("SHA256SUMS").decode().splitlines()}
    values = {k.split("/")[-1]: sha(v) for k, v in files.items() if k.startswith("gov/")
              and k not in ("gov/DELIVERY_INDEX.json", "gov/SHA256SUMS")}
    values.update({p.split("/")[-1]: r["sha256"] for p, r in sources.items()})
    need(sums == values and len(sums) == 45, "GOV checksums")
    pre = parse(data("PINS_BEFORE_04.json"))
    post = parse(data("PINS_AFTER_04.json"))
    need(pre["entries"] == post["entries"] == 372 and pre["errors"] == post["errors"] == []
         and pre["file_records"] == post["file_records"]
         and len({v["path"] for v in pre["file_records"]}) == 372
         and pre["manifest_records"] == post["manifest_records"]
         and pre["protected_sources"] == post["protected_sources"], "recorded GOV pins")
    verify = parse(files["validation/GOVERNANCE_REGRESSION_FORMAT_OBSERVATION.json"])
    need(verify["exit_code"] == 0 and verify["all_expected_conditions"] is True
         and verify["rust_paths_before"] == verify["rust_paths_after"] == 6663
         and verify["rust_set_before_sha256"] == verify["rust_set_after_sha256"]
         and {r["path"] for r in verify["sources"]} == {LANE, DECLARED, CHECKOUT}, "format")
    for record in verify["sources"]:
        checked(files[record["path"]], record)
        need(record["ast_equal"] is True, "recorded AST parity")
    logs = {}
    for label, tests, passed, skipped in (
        ("03_full_python_ci", 806, 799, 4), ("04_full_python_ci", 806, 799, 4),
        ("04_baseline_three_cases", 3, 0, 0),
    ):
        record = parse(data("VALIDATION_" + label[:2] + ".json"))
        command = next(x for x in record["commands"] if x["label"] == label)
        need(command["exit_code"] == 1 and command["tests"] == tests
             and command["skipped"] == (0 if label.startswith("03") else skipped)
             and record["base_commit"] == pins["gov_baseline"], "GOV receipt")
        raw = checked(data(label + ".stderr"), command["stderr"])
        text = raw.decode()
        logs[label] = text
        need(len(re.findall(r"^test_", text, re.M)) == tests
             and len(re.findall(r"^(?:test_.*\.\.\. )?ok$", text, re.M)) == passed
             and len(re.findall(r"^test_.*\.\.\. skipped", text, re.M)) == skipped
             and f"Ran {tests} tests in " in text, "GOV raw counts")
        terminal = "FAILED (failures=3, skipped=4)" if skipped else "FAILED (failures=3)"
        need(text.rstrip().endswith(terminal)
             and tuple(re.findall(r"^FAIL: (\w+) ", text, re.M)) == FAILURES
             and "AssertionError: SystemExit not raised" in text
             and "AssertionError: 51 != 53" in text, "GOV failures")
    baseline = logs["04_baseline_three_cases"]
    for k in ("03_full_python_ci", "04_full_python_ci"):
        need(re.findall(r"^(?:FAIL:|AssertionError:).*$", logs[k], re.M)
             == re.findall(r"^(?:FAIL:|AssertionError:).*$", baseline, re.M),
             "baseline causes")
    need(data("04_baseline_clean.stdout") == data("04_baseline_clean_after.stdout") == b"",
         "baseline cleanliness logs")
    correction = parse(data("PRE_FORMAT_RECEIPT_CORRECTION.json"))
    need(correction["original_value"] == 0 and correction["corrected_value"] == 4
         and correction["full_ci_green"] is False, "skip correction")
    new = parse(data("GOV_REGRESSIONS_FROM_FULL_CI.json"))
    lines = new["raw_result_lines"]
    need(new["source_sha256"] == sha(data("04_full_python_ci.stderr"))
         and len(set(lines)) == new["test_count"] == new["passed"] == 12
         and all(line in logs["04_full_python_ci"].splitlines() and line.endswith("... ok")
                 for line in lines), "GOV subset")
    self_test = parse(data("05_self_test.stdout"))
    need(len(self_test["cases"]) == 27 and self_test["authorityGranted"] is False
         and self_test["status"] == "PASS_HEPTA_DEVELOPMENT_DOCS_V8_SELF_TEST", "classifier")
    return {"archived_baseline": pins["gov_baseline"], "complete_suite_rerun": False,
            "archived_full_ci": {"total": 806, "passed": 799, "failed": 3, "skipped": 4},
            "preformat_skips": {"reported": 0, "raw_and_corrected": 4},
            "same_failure_names_and_assertions_in_three_logs": True,
            "classifier_regressions_passed": 12, "classifier_self_test_cases": 27,
            "pin_records_compared": 372, "checksums_matched": 45,
            "classifier_sources_matched": 3, "format_observation_sha_checks": 3}


def verify_checkout_lineage(head, base, gov, pins, files):
    for name, row in pins["gov_and_head"].items():
        checked(read(gov, name), row)
        checked(read(base, name), row)
    checked(read(gov, LANE), pins["lane_before"])
    checked(read(base, BINDINGS), pins["head_registry"])
    for key, git in pins["gov_and_head_manifests"].items():
        need(blob(read(gov, key)) == git, "GOV manifest")
    for row in parse(files["migration/SOURCE_FREEZE.json"])["files"]:
        if row["context"] == "current":
            checked(read(gov, row["path"]), row)
            checked(read(base, row["path"]), row)
            if row["path"] != CHECKOUT:
                checked(read(head, row["path"]), row)
    return checkout_sources(head, pins)


def check(head, base, gov, delta_root, path):
    raw = path.read_bytes()
    need(sha(raw) == PIN, "identity ledger")
    pins = parse(raw)
    files = delta((delta_root or head).resolve(), pins)
    extra, old_lane, old_bindings = supplementary(head, base, gov, pins)
    origin = None
    if delta_root is None:
        origin = verify_checkout_lineage(head, base, gov, pins, files)
    ci = numerical(files, extra, pins, origin)
    gov_ci = governance(files, pins)
    checkout = migration(files, pins)
    reference = files["gov/04_baseline_three_cases.stderr"].decode()
    need(all(checkout[k]["crlf"] in reference for k in ("historical", "current")),
         "GOV migration identity")
    return {
        "base": pins["base"], "head": pins["head"], "identity_sha256": PIN,
        "delta": {"commits": pins["commits"], "files": len(files),
                  "bytes": sum(map(len, files.values())), "added": 73, "modified": 2,
                  "additions": sum(r["plus"] for r in pins["delta"]),
                  "deletions": sum(r["minus"] for r in pins["delta"])},
        "ci": ci, "governance": gov_ci, "migration": checkout,
        "lane": lane(files, extra, old_lane), "registry": registry(extra, old_bindings),
        "full_ci_green_claimed": False, "release_or_activation": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--gov", type=Path, required=True)
    parser.add_argument("--delta", type=Path, help="Use the fixed changed files and supplementary "
                        "fixtures. Trust the ledger for the remaining source identities.")
    parser.add_argument("--identities", type=Path, required=True)
    args = parser.parse_args()
    result = check(args.head, args.base, args.gov, args.delta, args.identities)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
