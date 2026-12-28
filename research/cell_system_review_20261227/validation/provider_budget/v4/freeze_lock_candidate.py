"""Freeze the separate source candidate; no Rust command or experiment runs."""

import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile


ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / "provider-budget-v4-lock"
CORE = ROOT / "provider-budget-v4"
LOCK_BASE = "11ee48eaa840e478623284d590e7509a4be01c16"
CORE_COMMIT = "c9003bf8023219e5afff07b74dde888c3bce00ac"
PREDECESSOR_COMMIT = "66ed3335cbbbdad91267a7cb9654ace5141fb99e"
EXPECTED = {
    "codex-rs/hepta-agentd/src/intelligence_product.rs",
    "codex-rs/hepta-agentd/src/intelligence_product_tests.rs",
    "codex-rs/hepta-agentd/src/intelligence_published_fixture_tests.rs",
    "codex-rs/hepta-agentd/src/objective_admission_deadline_tests.rs",
    "codex-rs/hepta-agentd/src/objective_admission_policy_test_support.rs",
    "codex-rs/hepta-agentd/src/objective_canonical_input_tests.rs",
    "codex-rs/hepta-agentd/src/state.rs",
    "codex-rs/hepta-agentd/src/state_canonical_admission.rs",
    "codex-rs/hepta-agentd/src/state_canonical_admission_test_support.rs",
}
REQUIRED_TEST = (
    "authbus_dispatch::tests::objective_input_tests::canonical_input::"
    "admission_deadline::real_ready_admission_waiting_for_runs_lock_"
    "rejects_expiry_and_retains_policy_receipt"
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def describe(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": sha(data)}


def put(path, data):
    with path.open("xb") as output:
        output.write(data)


def json_bytes(data):
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def git(*args, env=None):
    return subprocess.check_output(["git", "-C", str(SOURCE), *args], env=env)


def archive(path, files):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.PAX_FORMAT) as output:
        for name in sorted(files):
            data = (SOURCE / name).read_bytes()
            member = tarfile.TarInfo(name)
            member.size = len(data)
            member.mode = 0o644
            member.mtime = 0
            output.addfile(member, io.BytesIO(data))
    put(path, gzip.compress(stream.getvalue(), mtime=0))


core_identity_path = OUT / "SOURCE_IDENTITY_V4_CORE.json"
core_identity = json.loads(core_identity_path.read_text())
assert sha(core_identity_path.read_bytes()) == "f22f5079fa2901fb78b6e9587cf1175d3f0ce4b1a9f048dde50332e33ef2c31d"
assert sha((OUT / "provider-budget-v4-core.patch").read_bytes()) == "7f05b5fa6a9837eff34b074c3b45e82033fc7b633e908c788ae1df5cdd1b5a45"
for name, expected in core_identity["files"].items():
    data = (CORE / name).read_bytes()
    assert len(data) == expected["bytes"] and sha(data) == expected["sha256"], name
    assert git("show", f"{LOCK_BASE}:{name}") == data, name
assert sha((OUT / "ROOT_SOURCE_REVIEW.json").read_bytes()) == "9f14836487ad36db51e3c2e3939c64f1352c8c678b3652a1e45452a33461a09c"
v3_identity = ROOT / "provider-budget-recovery/SOURCE_IDENTITY_V3.json"
assert describe(v3_identity)["sha256"] == "ea86d590c9f58708394df4f7ed094b32552ecccf038e433b4ce34418332c59c7"
assert git("rev-parse", "HEAD").decode().strip() == LOCK_BASE
assert not git("ls-files", "--others", "--exclude-standard").strip()
changed = set(git("diff", "--name-only", "HEAD").decode().splitlines())
assert changed == EXPECTED, changed.symmetric_difference(EXPECTED)
git("diff", "--check")

# Check the production extraction again from the original frozen bytes.
start = "        let policy_now = self.require_current_run_start(record)?;\n"
end = "\n    }\n\n    /// Revalidate a durable run-start record"
before_state = (CORE / "codex-rs/hepta-agentd/src/state.rs").read_text()
before = before_state[before_state.index(start):before_state.index(end, before_state.index(start))]
after_module = (SOURCE / "codex-rs/hepta-agentd/src/state_canonical_admission.rs").read_text()
after = after_module[after_module.index(start):after_module.index("\n    }\n}", after_module.index(start))]
observer = (
    "                #[cfg(test)]\n"
    "                test_support::observe_wait(self, &prepared, authenticated_intuition.as_ref());\n"
)
assert after.count(observer) == 1
assert after.replace(observer, "", 1) == before
assert before.encode() == (OUT / "ADMISSION_BODY_BEFORE.txt").read_bytes()
assert len(before.encode()) == 5517
assert sha(before.encode()) == "b91b76815c6efd8e837b9f4b27caa97508ab8bafeb201ce593d6fe7bfe702e35"
extraction = json.loads((OUT / "ADMISSION_EXTRACTION.json").read_text())
assert extraction["after_state_sha256"] == sha((SOURCE / "codex-rs/hepta-agentd/src/state.rs").read_bytes())
assert extraction["new_module_sha256"] == sha(after_module.encode())
fixture = json.loads((OUT / "FIXTURE_REFACTOR.json").read_text())
assert fixture["after_sha256"] == sha((SOURCE / "codex-rs/hepta-agentd/src/intelligence_product_tests.rs").read_bytes())
assert REQUIRED_TEST.rsplit("::", 1)[-1] in (SOURCE / "codex-rs/hepta-agentd/src/objective_admission_deadline_tests.rs").read_text()

lock_patch = OUT / "provider-budget-v4-lock-regression.patch"
put(lock_patch, git("diff", "--full-index", "--binary", "--no-ext-diff", "HEAD"))
lock_index = OUT / "lock-apply-check.index"
assert not lock_index.exists()
check_env = dict(os.environ, GIT_INDEX_FILE=str(lock_index))
git("read-tree", LOCK_BASE, env=check_env)
git("apply", "--cached", "--check", str(lock_patch), env=check_env)
git("apply", "--cached", str(lock_patch), env=check_env)
git("apply", "--cached", "--reverse", "--check", str(lock_patch), env=check_env)
lock_tree = git("write-tree", env=check_env).decode().strip()

# Only this independent source copy gains the local source's Git objects.
git("fetch", "--no-tags", str(CORE), CORE_COMMIT)
combined_patch = OUT / "provider-budget-v4-combined-from-3bb.patch"
put(combined_patch, git("diff", "--full-index", "--binary", "--no-ext-diff", PREDECESSOR_COMMIT))
combined_files = sorted(git("diff", "--name-only", PREDECESSOR_COMMIT).decode().splitlines())
assert set(combined_files) == EXPECTED.union(core_identity["files"])
combined_index = OUT / "combined-apply-check.index"
assert not combined_index.exists()
combined_env = dict(os.environ, GIT_INDEX_FILE=str(combined_index))
git("read-tree", PREDECESSOR_COMMIT, env=combined_env)
git("apply", "--cached", "--check", str(combined_patch), env=combined_env)
git("apply", "--cached", str(combined_patch), env=combined_env)
git("apply", "--cached", "--reverse", "--check", str(combined_patch), env=combined_env)
combined_tree = git("write-tree", env=combined_env).decode().strip()
assert combined_tree == lock_tree
for name in combined_files:
    assert git("show", f":{name}", env=combined_env) == (SOURCE / name).read_bytes(), name

lock_archive = OUT / "provider-budget-v4-lock-source.tar.gz"
combined_archive = OUT / "provider-budget-v4-combined-source.tar.gz"
archive(lock_archive, EXPECTED)
archive(combined_archive, combined_files)
put(OUT / "NUMSTAT_LOCK.txt", git("diff", "--numstat", "HEAD"))
put(OUT / "NUMSTAT_COMBINED.txt", git("diff", "--numstat", PREDECESSOR_COMMIT))

def file_map(names):
    return {name: {key: value for key, value in describe(SOURCE / name).items() if key != "path"} for name in sorted(names)}

identity = {
    "schema": "hepta.provider-budget.v4-lock-regression-candidate.v1",
    "source": str(SOURCE),
    "repository_base": "9f1ae4287ce04762858634d5551618aa94c6cfb4",
    "predecessor_patch_sha256": core_identity["baseline"]["predecessor_patch_sha256"],
    "frozen_core_patch": describe(OUT / "provider-budget-v4-core.patch"),
    "frozen_core_identity": describe(core_identity_path),
    "root_core_source_review": describe(OUT / "ROOT_SOURCE_REVIEW.json"),
    "lock_source_baseline": LOCK_BASE,
    "synthetic_selected_source_final_tree": lock_tree,
    "complete_workspace": False,
    "patch": describe(lock_patch),
    "files": file_map(EXPECTED),
    "source_archive": describe(lock_archive),
    "required_new_test": REQUIRED_TEST,
    "mechanical_extraction": extraction,
    "fixture_refactor": fixture,
    "validation": {
        "git_diff_check_exit": 0,
        "cached_patch_forward_check_exit": 0,
        "cached_patch_reverse_check_exit": 0,
        "cached_combined_forward_check_exit": 0,
        "cached_combined_reverse_check_exit": 0,
        "increment_and_combined_trees_equal": True,
        "combined_index_matches_each_actual_source_file": True,
        "original_core_files_unchanged": True,
        "root_core_source_review_unchanged": True,
        "rust_compile_executed": False,
        "rust_tests_executed": False,
        "just_fmt_executed": False,
        "clippy_executed": False,
        "mutation_executed": False,
        "independent_lock_source_review": "pending",
    },
    "scope": [
        "Actual signed Objective publication and real seven-owner preparation feed the same production post-preparation admission method.",
        "The observer records real runs.try_lock WouldBlock, the unchanged prepared deadline and a clone of an already committed real policy receipt.",
        "The real guard is held across the original deadline and released on normal completion or unwind.",
        "The exact post-lock TimedOut error, original complete receipt, absent run, and unchanged committed learning snapshot are asserted.",
        "Synthetic test owner inputs and keys are not production readiness or evaluation evidence.",
        "No default production provider, clock override, relaxed authentication, hard realtime or atomic rollback claim.",
    ],
    "historical_v3": {
        "original_identity": describe(v3_identity),
        "original_patch_bytes": 45881,
        "original_patch_sha256": "bf964a4cc337dc61d50f8adaf1ca2e4993473e174489ea29562614045c3b8a27",
        "identity_exactly_recovered": True,
        "patch_or_whole_source_recovered": False,
        "remote_current_availability_rechecked": False,
    },
}
identity_path = OUT / "SOURCE_IDENTITY_V4_LOCK.json"
put(identity_path, json_bytes(identity))
combined_identity = {
    "schema": "hepta.provider-budget.v4-combined-candidate.v1",
    "source": str(SOURCE),
    "repository_base": identity["repository_base"],
    "apply_after_predecessor_sha256": identity["predecessor_patch_sha256"],
    "patch": describe(combined_patch),
    "source_archive": describe(combined_archive),
    "files": file_map(combined_files),
    "frozen_core_identity": describe(core_identity_path),
    "lock_increment_identity": describe(identity_path),
    "root_core_source_review": describe(OUT / "ROOT_SOURCE_REVIEW.json"),
    "required_tests": core_identity["required_new_tests"] + core_identity["required_enhanced_tests"] + [REQUIRED_TEST],
    "validation": identity["validation"],
}
combined_identity_path = OUT / "SOURCE_IDENTITY_V4_COMBINED.json"
put(combined_identity_path, json_bytes(combined_identity))
print(json.dumps({
    "lock_patch": describe(lock_patch),
    "lock_identity": describe(identity_path),
    "combined_patch": describe(combined_patch),
    "combined_identity": describe(combined_identity_path),
    "lock_files": len(EXPECTED),
    "combined_files": len(combined_files),
    "synthetic_tree": lock_tree,
    "rust_gate_executed": False,
}, indent=2))
