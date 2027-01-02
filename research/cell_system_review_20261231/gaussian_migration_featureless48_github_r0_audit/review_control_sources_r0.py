"""Independent source/data review only. Never imports or executes candidate controls."""
import ast
import hashlib
import json
from pathlib import Path
import re
import sys


CHECKS = []


def need(value, label):
    CHECKS.append(label)
    if not value:
        raise AssertionError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def strict(raw):
    def pairs(items):
        answer = {}
        for key, value in items:
            need(key not in answer, "unique JSON key: " + key)
            answer[key] = value
        return answer
    return json.loads(raw, object_pairs_hook=pairs)


def identity(data):
    return {"bytes": len(data), "sha256": sha(data), "git_blob": blob(data)}


def functions(text):
    return {node.name: (ast.get_source_segment(text, node), ast.dump(node, include_attributes=False))
            for node in ast.parse(text).body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}


def main():
    current, original, output = map(Path, sys.argv[1:])
    files = {p.name: p.read_bytes() for p in current.iterdir() if p.is_file()}
    plan = strict(files["PROTOCOL.json"])
    prior = strict((original / "PROTOCOL.json").read_bytes())
    capsule = strict(files["SOURCE_CAPSULE.json"])
    manifest = strict(files["DELIVERY_MANIFEST.json"])
    expected = strict(files["EXPECTED_TESTS.json"])
    capacity = strict(files["FIXED_TREE_CAPACITY_R0.json"])
    need(plan["fixed_source_commit"] == "dcf5832b31b24b0d8463a5d5b29901f5515d0f44", "fixed reviewed production commit")
    need(plan["fixed_codex_tree"] == "ba2c908a3895ad835326007b50756eba099f0f2f", "fixed reviewed Codex tree")
    need(plan["source_capsule_sha256"] == sha(files["SOURCE_CAPSULE.json"]), "complete capsule digest")
    need(capsule["base_revision"] == plan["fixed_source_commit"], "capsule parent commit")
    need(capsule["fixed_codex_tree"] == plan["fixed_codex_tree"], "capsule Codex tree")
    for item in manifest["files"]:
        need(item["name"] in files, "manifest member: " + item["name"])
        for key, value in identity(files[item["name"]]).items():
            need(item[key] == value, "manifest " + key + ": " + item["name"])
    need(len(manifest["files"]) == 12, "twelve declared control payloads")
    need(manifest["candidate_compiled_or_executed"] is False and manifest["workflow_published"] is False,
         "pre-execution declarations retained")
    candidate, before = {}, {}
    for label, rows, table, count in (("candidate", capsule["files"], candidate, 48),
                                      ("before", capsule["before_files"], before, 26)):
        need(len(rows) == count, label + " exact count")
        need([r["path"] for r in rows] == sorted({r["path"] for r in rows}), label + " sorted unique namespace")
        for row in rows:
            path = row["path"]
            need(path.startswith("codex-rs/hepta-neuron/src/") and path.endswith(".rs"), label + " source-only path: " + path)
            need(row["mode"] == "100644" and ".." not in Path(path).parts, label + " exact regular mode: " + path)
            data = row["content"].encode("utf-8")
            for key, value in identity(data).items():
                need(row[key] == value, label + " " + key + ": " + path)
            table[path] = row
    mutable, immutable = set(plan["source_mutations"]["allowed"]), set(plan["immutable_context_paths"])
    need(len(mutable) == 37 and len(immutable) == 11 and mutable.isdisjoint(immutable), "37 mutable / 11 immutable disjoint")
    need(mutable | immutable == set(candidate), "complete 48-path partition")
    need(capsule["increment_paths"] == sorted(mutable), "capsule increment exactly protocol mutable set")
    need(capsule["unchanged_context_paths"] == sorted(immutable), "capsule immutable context exactly protocol")
    need(plan["allowed_overlay_paths"] == sorted(candidate), "protocol sorted 48 paths")
    need(immutable <= set(before), "immutable paths all have complete production parent")
    need(len(set(candidate) - set(before)) == 22, "twenty-two exact absent additions")
    need(len(mutable & set(before)) == 15, "fifteen modified existing paths")
    for path in immutable:
        need(candidate[path]["content"] == before[path]["content"], "immutable complete bytes: " + path)
    for path in mutable & set(before):
        need(candidate[path]["content"] != before[path]["content"], "declared increment really changes parent: " + path)
    need(all(Path(path).name not in ("Cargo.toml", "Cargo.lock", "MODULE.bazel.lock", "toolchain.json") for path in candidate),
         "no dependency, feature, lock or HIA registration overlay")
    need(plan["resources"] == prior["resources"], "all original resource limits unchanged")
    need(plan["tools"] == prior["tools"], "all original tool versions unchanged")
    commands = plan["commands"]
    need(set(commands) == set(prior["commands"]) and len(commands) == 13, "thirteen original command labels")
    for label in commands:
        if label not in ("list_selected", "selected_tests"):
            need(commands[label] == prior["commands"][label], "complete original command and limit: " + label)
        else:
            left, right = commands[label], prior["commands"][label]
            a, b = list(left["argv"]), list(right["argv"])
            need(a.count("-E") == b.count("-E") == 1, "one exact test filter: " + label)
            a[a.index("-E") + 1] = "EXACT_TEST_FILTER"
            b[b.index("-E") + 1] = "EXACT_TEST_FILTER"
            need(a == b and left["timeout_seconds"] == right["timeout_seconds"], "only test filter changes: " + label)
    need(expected == plan["required_tests"], "all 52 case descriptors exact in protocol and separate inventory")
    selected = {(r["binary_id"], r["name"]) for r in expected}
    need(len(expected) == len(selected) == 52, "52 unique exact test identities")
    need({r["binary_id"] for r in expected} == {"codex-hepta-neuron"}, "one selected Neuron library binary")
    retained = [r for r in expected if r["group"] == "retained_compatibility"]
    new = [r for r in expected if r["group"] == "new_structural"]
    need(len(retained) == 25 and len(new) == 27, "25 retained and 27 new")
    need({(r["binary_id"], r["name"]) for r in retained} ==
         {(r["binary_id"], r["name"]) for r in prior["required_tests"]}, "all original 25 identities retained exactly")
    expression = " | ".join("test(=" + r["name"] + ")" for r in expected)
    for label in ("list_selected", "selected_tests"):
        argv = commands[label]["argv"]
        need(argv[argv.index("-E") + 1] == expression, "same exact 52 filter in " + label)
        need("--no-default-features" in argv and "--locked" in argv and "--offline" in argv and "--lib" in argv,
             "bounded featureless library selection: " + label)
    test_sources = set()
    for row in new:
        path = row["source_path"]
        need(path in candidate and path in mutable, "new authored test source is in increment: " + path)
        name = row["name"].rsplit("::", 1)[1]
        text = candidate[path]["content"]
        need(len(re.findall(r"\bfn\s+" + re.escape(name) + r"\s*\(", text)) == 1, "one source function: " + name)
        need(re.search(r"#\[test\]\s*(?:pub(?:\([^)]*\))?\s+)?fn\s+" + re.escape(name) + r"\s*\(", text) is not None,
             "new case has actual unignored test attribute: " + name)
        test_sources.add(path)
    comparisons = {}
    intended = {"qualify_ci.py": {"capture_source_mutation", "selected_listing", "main"},
                "source_guard.py": {"prepare"}, "launch_ci.py": set(), "prepare_ci.py": set()}
    source_pins = {"qualify_ci.py": "25e56a73712410864036f4e6e0a0d2ce2bb8ab31",
                   "source_guard.py": "4607ce0c70876bb5268d85325740a39ec1964cf5",
                   "launch_ci.py": "b319c45a923d4ca68a65ef97e2e105db58148d58",
                   "prepare_ci.py": "0856d31c04ce90ba828493c25749c74fe467b2c4",
                   "PROTOCOL.json": "c26fa68299a27bb563b53f6fd0e0b767c5bb3e6e",
                   "workflow.yml": "aac585fca9fb08331aafbcdba25af411a68f7cda"}
    for name, pin in source_pins.items():
        need(blob((original / name).read_bytes()) == pin, "complete original Git object: " + name)
    for name, changed in intended.items():
        a = functions((original / name).read_text())
        b = functions(files[name].decode())
        need(set(a) == set(b), "same top-level function namespace: " + name)
        observed = {key for key in a if a[key][0] != b[key][0]}
        need(observed == changed, "only reviewed functions changed: " + name)
        unchanged = sorted(set(a) - changed)
        for key in unchanged:
            need(a[key][1] == b[key][1], "same source and AST: " + name + "::" + key)
        comparisons[name] = {"unchanged": unchanged, "changed": sorted(observed)}
    q = files["qualify_ci.py"].decode()
    qmain = functions(q)["main"][0]
    # ast.walk is not source-order; sort by the parsed line positions instead.
    calls = sorted((node.lineno, node.args[0].value) for node in ast.walk(ast.parse(qmain))
                   if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                   and node.func.id in ("execute", "run_mutation") and node.args
                   and isinstance(node.args[0], ast.Constant))
    suffix = [label for _, label in calls]
    need(suffix == ["fmt_initial", "metadata", "scoped_fix", "fmt_final", "fmt_check", "scoped_clippy",
                    "build_library", "list_selected", "selected_tests"], "nine post-version stages in exact source order")
    need("for label, expected in (('rustc_version', 'rustc 1.96.0'), ('cargo_version', 'cargo 1.96.0')," in qmain,
         "four original release checks precede remaining stages")
    need("('just_version', 'just 1.58.0'), ('nextest_version', 'cargo-nextest 0.9.143')" in qmain,
         "all four exact original tool identities")
    need(qmain.index("run_mutation('fmt_final')") < qmain.index("execute('build_library')"),
         "actual final source capture precedes build and tests")
    need("'original_twenty_six_before_files': capsule['before_files']" in functions(q)["capture_source_mutation"][0],
         "all 26 full parents are retained beside final full48 actual bytes")
    need("'content': raw.decode()" in functions(q)["capture_source_mutation"][0], "post-fmt capsule uses actual source readback")
    workflow_name = "gaussian-migration-featureless48-gate-r0.yml"
    workflow = files[workflow_name].decode()
    need("QUALIFICATION_KEY: " + plan["qualification_key"] in workflow, "exact workflow and protocol qualification key")
    need("ref: " + plan["fixed_source_commit"] in workflow, "workflow exact source checkout")
    need("github.run_attempt == 1" in workflow and "[GAUSSIAN-MIGRATION48-R0-ONCE]" in workflow, "single-attempt marked push")
    need(workflow.count("uses: actions/upload-artifact@") == 1 and "if: always()" in workflow,
         "one always-run original evidence upload")
    need("include-hidden-files: true" in workflow and "if-no-files-found: error" in workflow,
         "complete evidence upload fails closed when absent")
    need(capacity == plan["fixed_tree_capacity"], "capacity record exactly bound in protocol")
    need(capacity["mode_counts"] == {"100644": 58527, "100755": 104, "120000": 1}, "fixed metadata includes exactly one symlink")
    need(capacity["gitlinks"] == [] and len(capacity["symlinks"]) == 1, "no gitlink and no second declared symlink")
    link = capacity["symlinks"][0]
    need(link["path"] == "codex-rs/vendor/bubblewrap/LICENSE" and link["bytes"] == 7 and
         link["git_oid"] == blob(b"COPYING") and capacity["symlink_blob_content"] == "COPYING", "exact symlink target bytes identity")
    s = files["source_guard.py"].decode()
    row_function = functions(s)["file_row"][0]
    row_constants = {node.value for node in ast.walk(ast.parse(row_function))
                     if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    need("os.readlink(path).encode()" in row_function and "120000" in row_constants,
         "symlink hashes its link text rather than target file")
    need(capacity["overlay_file_count"] == capacity["complete_file_count"] + 22, "whole-tree overlay adds exact22")
    delta = sum(r["bytes"] for r in candidate.values()) - sum(r["bytes"] for r in before.values())
    need(capacity["overlay_total_blob_bytes"] == capacity["total_blob_bytes"] + delta, "whole-tree complete source capacity arithmetic")
    need(capacity["overlay_total_blob_bytes"] < 3 * 1024**3 and capacity["max_blob"]["bytes"] < 64 * 1024**2,
         "frozen full-tree bytes under original limits")
    need("'partial_fix_preserved_even_when_command_fails'" not in q, "preservation is implemented via source capture, not a result flag")
    source_rows = [{"name": name, **identity(data)} for name, data in sorted(files.items())]
    result = {
        "schema": "hepta.gaussian.migration48.independent-control-static-result.r0",
        "status": "passed_source_data_checks",
        "checks": len(CHECKS),
        "checker": identity(Path(__file__).read_bytes()),
        "reviewed_inputs": source_rows,
        "fixed_source_commit": plan["fixed_source_commit"],
        "candidate_count": len(candidate), "parent_count": len(before),
        "mutable_increment": len(mutable), "immutable_context": len(immutable),
        "new_paths": len(set(candidate) - set(before)),
        "candidate_bytes": sum(r["bytes"] for r in candidate.values()),
        "parent_bytes": sum(r["bytes"] for r in before.values()),
        "selected_tests": len(selected), "new_authored": len(new), "retained_tests": len(retained),
        "new_test_source_files": sorted(test_sources),
        "command_order": ["rustc_version", "cargo_version", "just_version", "nextest_version"] + suffix,
        "function_comparison": comparisons,
        "original_resources_and_tools_unchanged": True,
        "scope": "Independent source/AST/data comparison only; no candidate imports, Cargo/Rust, HIA, native, worker or reference execution.",
        "not_claimed": ["Actual complete checkout verification", "Rust compilation or case discovery", "Successful cleanup or fixture execution", "Any numeric migration or writable-owner qualification"],
    }
    output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "checks": result["checks"], "result": identity(output.read_bytes())}, sort_keys=True))


if __name__ == "__main__":
    main()
