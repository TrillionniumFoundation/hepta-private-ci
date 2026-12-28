"""One private Exec guard counterexample after the complete default owner.

The product fixture and profile stay unchanged. Only the original single case's
specified ReadResponse assertion admits a failure; timeout and other errors do not.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tomllib
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import qualification_custody as C
import qualification_transport as T

PACKAGE = "codex-exec-server"
CASE = "server::handler::tests::long_poll_read_fails_after_session_resume"
STAGE = "default-codex-exec-server-resume-guard-counterfactual"
SCHEMA = "codex.hia.exec-resume-guard-counterfactual.v1"
HANDLER = "codex-rs/exec-server/src/server/handler.rs"
FIXTURE = "codex-rs/exec-server/src/server/handler/tests.rs"
PROFILE = "codex-rs/.config/nextest.toml"
BEFORE = (b"        let response = session.process().exec_read(params).await?;\n"
          b"        self.require_session_attached()?;\n        Ok(response)")
AFTER = b"        let response = session.process().exec_read(params).await?;\n        Ok(response)"


def mutate(raw):
    C.require(raw.count(BEFORE) == 1, "expected exactly one post-await attachment guard")
    return raw.replace(BEFORE, AFTER, 1)


def commands(config, metadata):
    return {
        "metadata": ["cargo", "metadata", "--locked", "--no-deps", "--format-version=1"],
        "inventory": ["cargo", "nextest", "list", "--locked", "-p", PACKAGE, "--lib",
                      "--profile", "local", "--ignore-default-filter", "--run-ignored", "all",
                      "--message-format", "json", "--cargo-metadata", str(metadata),
                      "--config-file", str(config)],
        "test": ["just", "test", "--locked", "-p", PACKAGE, "--lib", "--profile", "local",
                 "--ignore-default-filter", "--no-tests", "fail", "--retries", "0",
                 "-E", "test(=" + CASE + ")", "--config-file", str(config)],
    }


def admit_failure(path, returncode, selected):
    C.require(returncode == 100 and selected == [PACKAGE, CASE],
              "counterexample requires the original case and nextest test-failure exit")
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    C.require(len(cases) == 1 and [cases[0].get("classname"), cases[0].get("name")] == selected,
              "counterexample JUnit has a missing, extra or different case")
    C.require(len(list(root.iter("failure"))) == 1 and not list(root.iter("error"))
              and not list(root.iter("skipped")), "counterexample did not fail exactly once")
    for element in root.iter():
        C.require(not any(word in element.tag.lower() for word in ("retry", "rerun", "flaky")),
                  "counterexample must not retry")
        if element.tag == "testsuite":
            C.require(int(element.get("tests", "-1")) == 1
                      and int(element.get("failures", "-1")) == 1
                      and all(int(element.get(k, "0")) == 0 for k in ("errors", "skipped")),
                      "counterexample aggregate differs")
    failure = cases[0].find("failure")
    C.require(failure is not None, "failure must belong to the selected case")
    detail = ET.tostring(failure, encoding="unicode")
    C.require("evicted long-poll read should fail" in detail and "ReadResponse" in detail
              and "an evicted read must finish" not in detail and "timed out" not in detail.lower()
              and "timeout" not in failure.get("type", "").lower(),
              "counterexample did not reach the original guard assertion")
    return {"test_id": selected, "subprocess_exit": 100, "specified_assertion": True,
            "timeout": False, "retry_count": 0}


def verify_seal(stream, entries):
    seen = set()
    with tarfile.open(fileobj=stream, mode="r|gz") as archive:
        for member in archive:
            C.require(member.isfile() and member.name in entries and member.name not in seen,
                      "unexpected counterexample archive member")
            row = entries[member.name]
            with archive.extractfile(member) as source:
                digest = hashlib.file_digest(source, "sha256").hexdigest()
            C.require(member.size == row["bytes"] and member.mode == row["mode"]
                      and digest == row["sha256"], "counterexample archive identity differs")
            seen.add(member.name)
    C.require(seen == set(entries), "counterexample archive is incomplete")


def seal(path, paths):
    C.require(len(paths) == len(set(paths)), "duplicate counterexample retention input")
    entries = {str(index) + "-" + p.name: C.identity(p) for index, p in enumerate(paths)}
    with path.open("xb") as output:
        with tarfile.open(fileobj=output, mode="w:gz", compresslevel=1) as archive:
            for name, row in entries.items():
                C.require(C.identity(row["path"]) == row, "retention input changed")
                info = tarfile.TarInfo(name)
                info.size, info.mode = row["bytes"], row["mode"]
                with open(row["path"], "rb") as source:
                    archive.addfile(info, source)
                C.require(C.identity(row["path"]) == row, "retention input changed while sealing")
        output.flush()
        os.fsync(output.fileno())
    C.syncdir(path.parent)
    with path.open("rb") as stream:
        verify_seal(stream, entries)
    return {"archive": C.identity(path), "entries": entries, "all_members_read_back": True}


def qualify(run, item, repo, config, environment, full, positive, retained):
    """Use fresh private paths; never mutate the positively qualified checkout."""
    report_path = run.output / "reports" / (STAGE + ".json")
    workspace = run.output.parent / (run.output.name + "-exec-resume-source")
    target = run.output.parent / (run.output.name + "-exec-resume-target")
    evidence = run.output / "exec-server-fixtures/default/resume-guard"
    evidence.mkdir(parents=True)
    value = {"schema": SCHEMA, "status": "running", "commands": [], "private_source": str(workspace),
             "private_target": str(target), "test_id": [PACKAGE, CASE], "seals": {},
             "whole_product_qualified": False, "original_test_changed": False}
    item["result"] = value
    env = {**environment, "CARGO_TARGET_DIR": str(target), "CODEX_REPO_ROOT": str(workspace)}
    C.require("CODEX_HIA_NATIVE_LIB_DIR" not in env, "counterexample must use the default owner")
    source_before = original = primary = bundle = None
    previous_globals = (C.TARGET, C.OUT)

    def execute(name, command, cwd):
        row = {"name": name, "command": list(map(str, command)), "cwd": str(cwd), "status": "running"}
        value["commands"].append(row)
        run.save()
        paths = [run.output / "logs" / (STAGE + "-" + name + "." + suffix)
                 for suffix in ("stdout", "stderr")]
        try:
            with paths[0].open("xb") as stdout, paths[1].open("xb") as stderr:
                try:
                    result = subprocess.run(row["command"], cwd=cwd, env=env, stdout=stdout, stderr=stderr)
                    row.update(returncode=result.returncode, status="finished")
                finally:
                    for stream in (stdout, stderr):
                        stream.flush()
                        os.fsync(stream.fileno())
        except BaseException as error:
            row.update(status="interrupted", error=repr(error))
            raise
        finally:
            for channel, path in zip(("stdout", "stderr"), paths):
                if path.exists():
                    row[channel] = C.identity(path)
            run.save()
        return row

    def private_mutant():
        C.require((workspace / HANDLER).read_bytes() == mutate(original)
                  and (workspace / FIXTURE).read_bytes() == (repo / FIXTURE).read_bytes()
                  and (workspace / PROFILE).read_bytes() == (repo / PROFILE).read_bytes(),
                  "private counterexample source changed")
        status = subprocess.check_output(["git", "-C", str(workspace), "status", "--porcelain=v1",
                                          "--untracked-files=all"], env=env)
        C.require(status == (" M " + HANDLER + "\n").encode(),
                  "private counterexample must change only the one guard file")

    try:
        C.require(not workspace.exists() and not target.exists(), "counterexample paths already exist")
        source_before = C.source_inventory(repo)
        source_record = run.summary["source_retention"]["inventory"]
        C.require(C.identity(source_record["path"]) == source_record
                  and json.loads(Path(source_record["path"]).read_bytes()) == source_before,
                  "counterexample requires this run's complete retained source")
        value["source"] = {"commit": source_before["commit"], "tree": source_before["tree"],
                           "inventory": source_record}
        _, ids = C.inventory_rows(Path(full["stdout"]), PACKAGE)
        positive_junit = positive["result"]["junit"]
        C.require(C.identity(positive_junit["path"]) == positive_junit
                  and ids == retained["result"]["compiled_test_ids"]
                  and [PACKAGE, CASE] in ids, "original positive Exec case is not admitted")
        positive_execution = C.exact_junit(Path(positive_junit["path"]), ids)
        C.verify_preserved(retained["result"]["preserved"], True)
        value["positive"] = {"inventory": C.identity(full["stdout"]), "junit": positive_junit,
                             "execution": positive_execution}
        for name, args, cwd in (
            ("clone", ["git", "clone", "--shared", "--no-checkout", str(repo), str(workspace)], repo),
            ("checkout", ["git", "checkout", "--detach", source_before["commit"]], workspace),
        ):
            C.require(execute(name, args, cwd)["returncode"] == 0, "private source preparation failed")
        C.require(C.source_inventory(workspace) == source_before, "private source differs before mutation")
        original = (workspace / HANDLER).read_bytes()
        mutated = mutate(original)
        value["mutation"] = {name: C.put(evidence / name, raw) for name, raw in
                             (("handler.before.rs", original), ("handler.mutant.rs", mutated),
                              ("original_test.rs", (workspace / FIXTURE).read_bytes()),
                              ("original_profile.toml", (workspace / PROFILE).read_bytes()))}
        profile = tomllib.loads((repo / PROFILE).read_text())
        supplied = tomllib.loads(config.read_text())
        C.require(isinstance(supplied.pop("store", None), dict) and supplied == profile,
                  "counterexample must preserve the original profile")
        new_config = evidence / "nextest.toml"
        store = evidence / "nextest"
        config_record = C.put(new_config, (repo / PROFILE).read_bytes() +
                              ("\n[store]\ndir = " + json.dumps(str(store)) + "\n").encode())
        run.summary["external_configuration_hashes"][str(new_config)] = config_record["sha256"]
        value["configuration"] = config_record
        (workspace / HANDLER).write_bytes(mutated)
        private_mutant()
        target.mkdir()
        argv = commands(new_config, run.output / "logs" / (STAGE + "-metadata.stdout"))
        metadata = execute("metadata", argv["metadata"], workspace / "codex-rs")
        C.require(metadata["returncode"] == 0, "counterexample Cargo metadata failed")
        inventory = execute("inventory", argv["inventory"], workspace / "codex-rs")
        C.require(inventory["returncode"] == 0, "counterexample compilation/inventory failed")
        data, negative_ids = C.inventory_rows(Path(inventory["stdout"]["path"]), PACKAGE)
        C.require([PACKAGE, CASE] in negative_ids and
                  data["rust-suites"][PACKAGE]["testcases"][CASE]["ignored"] is False,
                  "counterexample requires the unchanged ordinary library test")
        C.configure(SimpleNamespace(output=run.output, summary={}), target)
        bundle = C.preserve_binaries(Path(inventory["stdout"]["path"]), PACKAGE, STAGE)
        run.summary["preserved_bundles"].append(bundle)
        value["custody"] = {"inventory": inventory["stdout"], "configuration": config_record,
                            "compiled_test_ids": negative_ids, "preserved": bundle}
        before_paths = [Path(row["path"]) for row in value["mutation"].values()]
        before_paths += [new_config, Path(metadata["stdout"]["path"]), Path(inventory["stdout"]["path"])]
        before_paths += [Path(row["preserved"]["path"]) for row in
                         [*bundle["executables"], *bundle["non_test_binaries"]]]
        value["seals"]["pretest"] = seal(evidence / "pretest.tar.gz", before_paths)
        C.verify_preserved(bundle, True)
        private_mutant()
        junit = store / "local/junit.xml"
        C.require(not junit.exists(), "counterexample must not reuse a prior JUnit")
        tested = execute("test", argv["test"], workspace / "codex-rs")
        if junit.exists():
            value["junit"] = C.put(run.output / "reports" / (STAGE + ".xml"), junit.read_bytes())
        private_mutant()
        C.require("junit" in value, "counterexample did not produce JUnit")
        value["execution"] = admit_failure(Path(value["junit"]["path"]), tested["returncode"], [PACKAGE, CASE])
        value["custody"]["actual_ELFs_after_execution"] = C.verify_preserved(bundle, True)
    except BaseException as error:
        primary = error
        value["error"] = repr(error)
    finally:
        try:
            if original is not None:
                (workspace / HANDLER).write_bytes(original)
                C.require(C.source_inventory(workspace) == source_before, "private source was not restored")
                value["private_source_restored"] = True
            if source_before is not None:
                C.require(C.source_inventory(repo) == source_before, "positive source changed")
                value["positive_source_unchanged"] = True
            if bundle is not None:
                C.verify_preserved(bundle, True)
            for record in value["seals"].values():
                C.require(C.identity(record["archive"]["path"]) == record["archive"], "sealed evidence changed")
            C.verify_preserved(retained["result"]["preserved"], True)
        except BaseException as error:
            value["cleanup_error"] = repr(error)
            if primary is None:
                primary = error
        try:
            final_paths = [Path(row[channel]["path"]) for row in value["commands"]
                           for channel in ("stdout", "stderr") if channel in row]
            if "junit" in value:
                final_paths.append(Path(value["junit"]["path"]))
            if final_paths:
                value["seals"]["completion"] = seal(evidence / "completion.tar.gz", final_paths)
        except BaseException as error:
            value["sealing_error"] = repr(error)
            if primary is None:
                primary = error
        C.TARGET, C.OUT = previous_globals
        value["status"] = "passed" if primary is None else "failed"
        value["report"] = C.put(report_path, (json.dumps(value, indent=2) + "\n").encode())
        run.save()
    if primary is not None:
        raise primary
    return value


def run_stage(run, repo, config, environment, full, positive, posthash, retained):
    return run.stage(STAGE, depends=(full, positive, posthash, retained),
                     check=lambda item: qualify(run, item, repo, config, environment, full, positive, retained))


def replay(repo, root, summary, transported, stage):
    """Recheck this counterexample with the matrix's original positive evidence."""
    value = stage["result"]
    C.require(value.get("schema") == SCHEMA and value.get("status") == "passed"
              and value.get("original_test_changed") is False and value.get("whole_product_qualified") is False
              and value.get("private_source_restored") is True
              and value.get("positive_source_unchanged") is True and "error" not in value
              and "cleanup_error" not in value and "sealing_error" not in value,
              "counterexample did not complete cleanly")
    source = C.source_inventory(repo)
    C.require((value["source"]["commit"], value["source"]["tree"]) == (source["commit"], source["tree"])
              and value["source"]["inventory"] == summary["source_retention"]["inventory"],
              "counterexample source differs from the matrix")
    stages = {row["name"]: row for row in summary["stages"]}
    prefix = "default-" + PACKAGE
    C.require(value["positive"]["junit"] == stages[prefix]["result"]["junit"]
              and value["positive"]["inventory"] == stages[prefix + "-inventory"]["result"]["record"],
              "counterexample is not bound to this run's complete default owner")
    attempts = value["commands"]
    C.require([row["name"] for row in attempts] == ["clone", "checkout", "metadata", "inventory", "test"]
              and all(row["status"] == "finished" for row in attempts)
              and [row["returncode"] for row in attempts] == [0, 0, 0, 0, 100],
              "missing, unsuccessful or repeated counterexample attempt")
    origin = Path(summary["source_root"])
    output = Path(summary["output_root"])
    workspace = output.parent / (output.name + "-exec-resume-source")
    target = output.parent / (output.name + "-exec-resume-target")
    C.require(origin.is_absolute() and ".." not in origin.parts
              and str(origin) == summary["source_root"]
              and value["private_source"] == str(workspace)
              and value["private_target"] == str(target)
              and attempts[0]["command"] == ["git", "clone", "--shared", "--no-checkout",
                                             str(origin), str(workspace)]
              and attempts[0]["cwd"] == str(origin)
              and attempts[1]["command"] == ["git", "checkout", "--detach", source["commit"]]
              and attempts[1]["cwd"] == str(workspace)
              and all(row["cwd"] == str(workspace / "codex-rs") for row in attempts[2:]),
              "counterexample clone, checkout or private working directory differs")
    expected = commands(Path(value["configuration"]["path"]), Path(attempts[2]["stdout"]["path"]))
    C.require(all(row["command"] == expected[row["name"]] for row in attempts[2:]),
              "counterexample command or original profile differs")
    C.require(set(value["seals"]) == {"pretest", "completion"}, "counterexample sealing was incomplete")
    required_pretest = [*value["mutation"].values(), value["configuration"],
                       attempts[2]["stdout"], value["custody"]["inventory"]]
    required_pretest += [row["preserved"] for row in
                         [*value["custody"]["preserved"]["executables"],
                          *value["custody"]["preserved"]["non_test_binaries"]]]
    required_completion = [row[channel] for row in attempts for channel in ("stdout", "stderr")]
    required_completion.append(value["junit"])
    for label, expected_rows in (("pretest", required_pretest), ("completion", required_completion)):
        observed = list(value["seals"][label]["entries"].values())
        C.require(len(observed) == len(expected_rows)
                  and {row["path"]: row for row in observed} == {row["path"]: row for row in expected_rows},
                  "counterexample archive omitted or changed a required member")
    with tarfile.open(root / T.ARCHIVE, "r:gz") as archive:
        def read(row):
            name = T.relative(summary, row["path"])
            C.require(transported.get(name) == row, "counterexample evidence is absent from transport")
            return archive.extractfile(name).read()
        C.require(json.loads(read(value["report"])) == {k: v for k, v in value.items() if k != "report"},
                  "counterexample report differs from its stage")
        for row in (value["junit"], value["positive"]["junit"], value["positive"]["inventory"],
                    value["custody"]["inventory"]):
            local = root / T.relative(summary, row["path"])
            C.require(local.is_file() and not local.is_symlink() and local.read_bytes() == read(row),
                      "downloaded counterexample execution or inventory changed")
        mutation = value["mutation"]
        C.require(read(mutation["handler.before.rs"]) == (repo / HANDLER).read_bytes()
                  and read(mutation["handler.mutant.rs"]) == mutate((repo / HANDLER).read_bytes())
                  and read(mutation["original_test.rs"]) == (repo / FIXTURE).read_bytes()
                  and read(mutation["original_profile.toml"]) == (repo / PROFILE).read_bytes(),
                  "counterexample changed more than the one production guard")
        configured = tomllib.loads(read(value["configuration"]).decode())
        C.require(isinstance(configured.pop("store", None), dict)
                  and configured == tomllib.loads((repo / PROFILE).read_text()), "counterexample profile changed")
        for row in value["seals"].values():
            name = T.relative(summary, row["archive"]["path"])
            C.require(transported.get(name) == row["archive"] and row["all_members_read_back"] is True,
                      "counterexample archive was not retained")
            with archive.extractfile(name) as stream:
                verify_seal(stream, row["entries"])
    negative_data, negative_ids = T.replay_bundle(root, summary, transported, {"result": value["custody"]})
    meta = negative_data["rust-build-meta"]
    C.require(meta.get("target-directory") == str(target)
              and meta.get("build-directory", str(target)) == str(target),
              "counterexample inventory target/build directory differs from its private target")
    full = root / T.relative(summary, value["positive"]["inventory"]["path"])
    _, positive_ids = C.inventory_rows(full, PACKAGE)
    C.require([PACKAGE, CASE] in positive_ids and [PACKAGE, CASE] in negative_ids,
              "counterexample was not selected in both actual inventories")
    positive_junit = root / T.relative(summary, value["positive"]["junit"]["path"])
    C.exact_junit(positive_junit, positive_ids)
    junit = root / T.relative(summary, value["junit"]["path"])
    result = admit_failure(junit, attempts[-1]["returncode"], [PACKAGE, CASE])
    C.require(result == value["execution"], "counterexample failure admission changed")
    return result
