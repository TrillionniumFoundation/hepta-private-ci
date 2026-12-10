"""Check only AST-extracted argument handling; never enter the launcher or worker."""

import argparse
import ast
import contextlib
import difflib
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parent
source = (ROOT / "source.py").read_bytes()
syntax = ast.parse(source)
helper = next(node for node in syntax.body if isinstance(node, ast.FunctionDef) and node.name == "normalized_arguments")
entry = next(node for node in syntax.body if isinstance(node, ast.FunctionDef) and node.name == "main")
prefix = []
for node in entry.body:
    if isinstance(node, ast.Assign) and any(isinstance(target, ast.Tuple) for target in node.targets):
        names = [child.id for target in node.targets for child in ast.walk(target) if isinstance(child, ast.Name)]
        if "attempt" in names:
            break
    prefix.append(node)
if len(prefix) != 6 or not isinstance(prefix[-1], ast.Assign):
    raise ValueError("argument parser source shape changed")
program = compile(ast.Module(body=[helper, *prefix], type_ignores=[]), "extracted-argument-prefix-only", "exec")
self_path = "/content/hepta_jobs/fixed-entry-contract/code.py"
cases = [
    ("plain_defaults", [], None, 0, []),
    ("plain_explicit_options", ["--attempt", "custom-attempt", "--artifact", "custom.tar.gz"], None, 0,
     ["--attempt", "custom-attempt", "--artifact", "custom.tar.gz"]),
    ("runner_source_only", [self_path], None, 0, []),
    ("runner_source_and_options", [self_path, "--attempt", "custom-attempt", "--artifact", "custom.tar.gz"], None, 0,
     ["--attempt", "custom-attempt", "--artifact", "custom.tar.gz"]),
    ("equivalent_own_path", ["/content/hepta_jobs/fixed-entry-contract/./code.py"], None, 0, []),
    ("different_source_rejected", ["/content/hepta_jobs/other/code.py"], None, 2, ["/content/hepta_jobs/other/code.py"]),
    ("unknown_flag_rejected", ["--unknown"], None, 2, ["--unknown"]),
    ("own_path_does_not_hide_unknown", [self_path, "--unknown"], None, 2, ["--unknown"]),
    ("option_value_equal_to_source_preserved", ["--attempt", self_path], None, 0, ["--attempt", self_path]),
    ("trailing_self_path_not_removed", ["--artifact", "custom.tar.gz", self_path], None, 2,
     ["--artifact", "custom.tar.gz", self_path]),
    ("duplicate_source_rejected", [self_path, self_path], None, 2, [self_path]),
    ("explicit_main_argv_preserved", ["--bad-runtime-arg"], ["--attempt", "explicit"], 0, ["--attempt", "explicit"]),
    ("double_dash_does_not_hide_positionals", ["--", self_path], None, 2, ["--", self_path]),
    ("help_preserved", [self_path, "--help"], None, 0, ["--help"]),
]
observed = []
for name, received, explicit, expected_exit, expected_args in cases:
    namespace = dict(argparse=argparse, Path=Path, sys=SimpleNamespace(argv=["runtime-driver.py", *received]),
                     __file__=self_path, __doc__="argument contract", argv=explicit)
    stream, exit_code = io.StringIO(), 0
    with contextlib.redirect_stderr(stream), contextlib.redirect_stdout(stream):
        try:
            exec(program, namespace)
        except SystemExit as error:
            exit_code = error.code
    passed = exit_code == expected_exit and namespace.get("effective_arguments") == expected_args
    if passed and "args" in namespace:
        effective = namespace["effective_arguments"]
        expected_attempt = effective[effective.index("--attempt") + 1] if "--attempt" in effective else "head-symmetry-release-attempt"
        expected_artifact = effective[effective.index("--artifact") + 1] if "--artifact" in effective else "head-symmetry-release-results.tar.gz"
        passed = str(namespace["args"].attempt) == expected_attempt and str(namespace["args"].artifact) == expected_artifact
    observed.append(dict(name=name, passed=passed, expected_exit=expected_exit, observed_exit=exit_code,
                         received=received, explicit_argv=explicit,
                         effective=namespace.get("effective_arguments"),
                         removed=namespace.get("removed_source_argument")))
    if not passed:
        raise ValueError("argument contract failed: " + name + ": " + stream.getvalue())

previous = ast.parse((ROOT.parent / "structural_widening_research/source.py").read_bytes())
previous_helper = next(node for node in previous.body if isinstance(node, ast.FunctionDef) and node.name == "normalized_arguments")
helper_unchanged = ast.dump(helper, include_attributes=False) == ast.dump(previous_helper, include_attributes=False)
if not helper_unchanged:
    raise ValueError("previously validated v2 argument normalizer changed")
record = dict(schema="hepta.head-symmetry-entry-contract.v1", status="argument_contract_verified_not_worker_executed",
              source_sha256=hashlib.sha256(source).hexdigest(), pure_argument_contract_evaluations=len(observed),
              cases=observed, previous_widening_v2_normalizer_AST_unchanged=helper_unchanged,
              entry_failure_archive_wrapper="AST reviewed; not executed in this contract check",
              full_launcher_main_invocations=0, worker_invocations=0, model_imports=0, model_calls=0, optimizer_steps=0,
              ci_approval_authority=False, merge_authority=False, adoption_authority=False)
(ROOT / "ENTRY_CONTRACT.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
print(json.dumps({key:value for key,value in record.items() if key!="cases"},sort_keys=True))
