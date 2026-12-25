"""SOURCE ONLY: 18 fixed guard fixtures; no Torch, network, model, or provider files."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import stat
from types import SimpleNamespace
import traceback

PLAN = {"cases": 18, "accepted": 1, "rejected": 17, "model_calls": 0,
        "network_calls": 0, "provider_files_opened": 0, "candidate_imports": 0}
FIXED_PATH = "/usr/local/lib/python3.13/dist-packages/google/__init__.py"
FIXED_ROOT = "/usr/local/lib/python3.13/dist-packages"
FIXED_NAMESPACE = {"bytes": 774, "sha256":
    "c2ae5d4e8e9c6e95ab2b0ffaa19dbb5ebcaf85f78743452b4d0f8d215ce9be02"}
CASES = (
    ("exact_official_namespace", {}, None),
    ("child_module_not_admitted", {"module": "google.colab"}, "google_namespace_exact_module"),
    ("first_seen_after_network_close", {"fetch": False}, "google_namespace_first_observation_before_network_close"),
    ("wrong_requested_origin", {"filename": FIXED_ROOT + "/google/colab/__init__.py"}, "google_namespace_exact_regular_origin"),
    ("non_string_filename", {"filename_object": True}, "google_namespace_exact_regular_origin"),
    ("wrong_resolved_origin", {"path": "/tmp/google/__init__.py"}, "google_namespace_exact_regular_origin"),
    ("missing_owner", {"owners": "none"}, "google_namespace_single_distribution_owner"),
    ("multiple_owners", {"owners": "extra"}, "google_namespace_single_distribution_owner"),
    ("wrong_metadata_name", {"name": "google"}, "google_namespace_fixed_owner_version"),
    ("wrong_metadata_version", {"version": "1.0.1"}, "google_namespace_fixed_owner_version"),
    ("wrong_owner_root", {"base": "/tmp/site-packages"}, "google_namespace_exact_owner_root"),
    ("linked_owner_root", {"resolved_base": "/tmp/site-packages"}, "google_namespace_exact_owner_root"),
    ("symlink_file", {"link": True}, "google_namespace_ordinary_root_owned_extent"),
    ("directory_file", {"mode": stat.S_IFDIR | 0o755}, "google_namespace_ordinary_root_owned_extent"),
    ("writable_file", {"mode": stat.S_IFREG | 0o666}, "google_namespace_ordinary_root_owned_extent"),
    ("nonroot_file", {"uid": 1000}, "google_namespace_ordinary_root_owned_extent"),
    ("wrong_extent", {"extra_byte": True}, "google_namespace_ordinary_root_owned_extent"),
    ("changed_same_extent_bytes", {"change_byte": True}, "official_distribution_member_bytes:" + FIXED_PATH),
)


def need(ok, code):
    if not ok:
        raise ValueError(code)


def identity(path):
    need(path.is_file() and not path.is_symlink(), "ordinary_qualification_source")
    raw = path.read_bytes()
    need(len(raw) <= 65536, "qualification_source_bound")
    return raw, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def extracted_method(raw, expected, state):
    need(hashlib.sha256(raw).hexdigest() == expected, "candidate_sha256")
    tree = ast.parse(raw)
    constants = [n for n in tree.body if isinstance(n, ast.Assign) and
                 any(isinstance(t, ast.Name) and t.id == "GOOGLE_NAMESPACE_SOURCE" for t in n.targets)]
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "LoadedClosure"]
    need(len(constants) == len(classes) == 1, "single_frozen_guard_owner")
    methods = [n for n in classes[0].body if isinstance(n, ast.FunctionDef) and
               n.name == "_official_google_namespace"]
    need(len(methods) == 1, "single_frozen_guard_method")

    class FakePath:
        def __init__(self, value):
            self.value = str(value)
        def __str__(self):
            return self.value
        def __eq__(self, other):
            return isinstance(other, FakePath) and self.value == other.value
        def resolve(self, strict=True):
            need(strict is True, "fixture_strict_resolution")
            return FakePath(state.get("resolved_base", self.value))
        def is_symlink(self):
            return state.get("link", False)
        def lstat(self):
            return SimpleNamespace(st_mode=state.get("mode", stat.S_IFREG | 0o644),
                                   st_uid=state.get("uid", 0), st_size=len(state["raw"]))
    env = {"require": need, "normalized": lambda s: re.sub(r"[-_.]+", "-", s).lower(),
           "Path": FakePath, "stat": stat}
    code = ast.Module(body=[constants[0], methods[0]], type_ignores=[])
    exec(compile(ast.fix_missing_locations(code), "<frozen-guard-extraction>", "exec"), env)
    need(env["GOOGLE_NAMESPACE_SOURCE"]["identity"] == FIXED_NAMESPACE, "fixed_official_identity")
    return env["_official_google_namespace"], FakePath


def one_case(method, fake_path, state, namespace, name, change, expected):
    state.clear()
    state.update(change)
    state["raw"] = namespace
    if state.get("extra_byte"):
        state["raw"] += b"\n"
    if state.get("change_byte"):
        state["raw"] = bytes([namespace[0] ^ 1]) + namespace[1:]
    dist = SimpleNamespace(metadata={"Name": state.get("name", "google-colab")},
        version=state.get("version", "1.0.0"),
        locate_file=lambda _: state.get("base", FIXED_ROOT))
    owners = {"google-colab": dist}
    if state.get("owners") == "none":
        owners = {}
    if state.get("owners") == "extra":
        owners["another-package"] = dist
    receiver = SimpleNamespace(official_source_members={}, checked={}, distributions={})
    calls = []
    def remember(path, wanted, owner):
        actual = {"bytes": len(state["raw"]), "sha256": hashlib.sha256(state["raw"]).hexdigest()}
        need(actual == wanted, "official_distribution_member_bytes:" + str(path))
        need(owner == "official_source_member:google-colab", "member_owner_scope")
        calls.append({"path": str(path), "identity": actual, "owner": owner})
        return str(path)
    receiver._remember = remember
    filename = state.get("filename", FIXED_PATH)
    if state.get("filename_object"):
        filename = fake_path(FIXED_PATH)
    context = {"module_name": state.get("module", "google")}
    error = None
    try:
        method(receiver, filename, fake_path(state.get("path", FIXED_PATH)), owners,
               state.get("fetch", True), context)
    except ValueError as exc:
        error = str(exc)
    row = {"case": name, "expected_failure": expected, "observed_failure": error,
           "passed": error == expected, "remember_calls": calls, "context": context,
           "checked_files": receiver.checked, "source_members": receiver.official_source_members,
           "whole_distributions": receiver.distributions}
    if expected is None:
        row["passed"] = row["passed"] and len(calls) == 1 and set(receiver.checked) == {FIXED_PATH}
        row["passed"] = row["passed"] and receiver.official_source_members[FIXED_PATH]["whole_distribution_verified"] is False
    else:
        row["passed"] = row["passed"] and not calls and not receiver.checked
    row["passed"] = row["passed"] and not receiver.distributions
    return row


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--candidate-sha256", required=True)
    p.add_argument("--namespace", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    a.output.mkdir(exist_ok=False)
    result = {"schema": "hepta.omni.google-namespace.guard-fixtures.v1",
              "plan": PLAN, "passed": False, "scope": "AST-extracted new guard with filesystem/owner fixtures"}
    try:
        raw, before = identity(a.candidate)
        namespace, namespace_before = identity(a.namespace)
        need(namespace_before == FIXED_NAMESPACE, "official_namespace_fixture_identity")
        state = {}
        method, fake_path = extracted_method(raw, a.candidate_sha256, state)
        rows = []
        with (a.output / "CASES.jsonl").open("x", encoding="utf-8") as f:
            for name, change, expected in CASES:
                row = one_case(method, fake_path, state, namespace, name, change, expected)
                f.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
                f.flush()
                rows.append(row)
                need(row["passed"], "fixed_case_failed:" + name)
        _, after = identity(a.candidate)
        _, namespace_after = identity(a.namespace)
        need(before == after and namespace_before == namespace_after, "sources_unchanged")
        counts = {"cases": len(rows), "accepted": sum(r["expected_failure"] is None for r in rows),
                  "rejected": sum(r["expected_failure"] is not None for r in rows)}
        need(counts == {k: PLAN[k] for k in counts}, "fixed_case_counts")
        result.update(passed=True, counts=counts, candidate_before=before, candidate_after=after,
                      namespace_before=namespace_before, namespace_after=namespace_after)
    except BaseException as exc:
        result.update(failure_type=type(exc).__name__, failure=str(exc), traceback=traceback.format_exc())
    (a.output / "RESULT.json").write_text(json.dumps(result, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"passed": result["passed"], "cases": result.get("counts", {}).get("cases")}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
