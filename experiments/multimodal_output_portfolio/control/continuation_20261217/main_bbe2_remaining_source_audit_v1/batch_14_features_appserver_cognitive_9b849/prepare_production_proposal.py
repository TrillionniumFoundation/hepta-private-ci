"""Create a static, reviewable linkage patch. No patch is applied to the fixed snapshot.
Only JSON/hash/difflib metadata and immutable source bytes are handled here.
"""
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1/batch_14_features_appserver_cognitive_9b849")
OUT = ROOT / "production_facade_proposal"
OUT.mkdir(exist_ok=True)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def old(path, git_blob, folder):
    raw = (ROOT / folder / path).read_bytes()
    if pin(raw)["git_blob"] != git_blob:
        raise AssertionError("preimage identity " + path)
    return raw.decode("utf-8")

def once(text, before, after):
    if text.count(before) != 1:
        raise AssertionError("non-unique exact context")
    return text.replace(before, after, 1)

cases = []
path = "codex-rs/hepta-cognitive-store/src/lib.rs"
a = old(path, "d0f24956787fc1759c87966a68cfc697d4aa0ed2", "sources")
b = once(a, "mod durable;\nmod v2;\n", "mod durable;\nmod production;\nmod v2;\n")
b = once(b, "pub use durable::StableMemoryId;\n\npub use v2::AdmittedCognitiveStoreV2;",
         "pub use durable::StableMemoryId;\n\npub use production::ProductionCognitiveStore;\npub use production::ProductionCognitiveStoreError;\n\npub use v2::AdmittedCognitiveStoreV2;")
cases.append((path, a, b))
path = "codex-rs/hepta-cognitive-store/Cargo.toml"
a = old(path, "34598e61d6aaff043e048907b48967086d6ecc83", "patch_prerequisites")
b = once(a, "codex-hepta-memory = { workspace = true }\n",
         "codex-hepta-memory = { workspace = true }\ncodex-hepta-paths = { workspace = true }\n\n[dev-dependencies]\ncodex-hepta-contracts = { workspace = true }\ntempfile = { workspace = true }\ntokio = { workspace = true, features = [\"macros\", \"rt-multi-thread\"] }\n")
cases.append((path, a, b))
path = "codex-rs/Cargo.lock"
a = old(path, "f6e76802cbc4c30923a7324a28086d9860588155", "patch_prerequisites")
before = '[[package]]\nname = "codex-hepta-cognitive-store"\nversion = "0.0.0"\ndependencies = [\n "codex-hepta-cognitive-types",\n "codex-hepta-memory",\n "codex-hepta-types",\n]\n'
after = '[[package]]\nname = "codex-hepta-cognitive-store"\nversion = "0.0.0"\ndependencies = [\n "codex-hepta-cognitive-types",\n "codex-hepta-contracts",\n "codex-hepta-memory",\n "codex-hepta-paths",\n "codex-hepta-types",\n "tempfile",\n "tokio",\n]\n'
b = once(a, before, after)
for name in ["codex-hepta-contracts", "codex-hepta-paths", "tempfile", "tokio"]:
    if a.count('name = "' + name + '"\n') != 1:
        raise AssertionError("ambiguous or missing existing lock package " + name)
cases.append((path, a, b))
path = "codex-rs/hepta-cognitive-store/src/production_tests.rs"
a = old(path, "405c430c7fddd8b0f1fc9f42989079bda635d6e2", "sources")
b = once(a, "use super::ProductionCognitiveStore;", "use crate::ProductionCognitiveStore;")
cases.append((path, a, b))
records = []
patch = []
for path, a, b in cases:
    target = OUT / "proposed" / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b.encode("utf-8"))
    rows = list(difflib.unified_diff(a.splitlines(keepends=True), b.splitlines(keepends=True),
                                   fromfile="a/" + path, tofile="b/" + path, n=3))
    patch.append("diff --git a/" + path + " b/" + path + "\n" + "".join(rows))
    records.append({"repo_path": path, "preimage": pin(a.encode("utf-8")),
                    "proposed_postimage": pin(b.encode("utf-8")),
                    "local_proposed_path": str(target),
                    "original_unchanged": True})
patch_text = "".join(patch)
(OUT / "PROPOSED.patch").write_text(patch_text)
manifest = {"schema": "hepta-static-production-facade-linkage-proposal-v1",
    "base_commit": "9b849ab60cb26677831b3fcac409317093e9585e",
    "base_tree": "87bc796d1993c52fb13ebd1a45edd7b0cc446af2",
    "status": "STATIC_PROPOSAL_NOT_APPLIED_NOT_COMPILED_NOT_TESTED",
    "changed_paths": records, "patch": pin(patch_text.encode("utf-8")),
    "retained_unchanged": ["production.rs implementation", "durable.rs reexports",
                           "memory backend schema and recovery semantics", "default features",
                           "owner authentication/current-cut/final-use gates", "NDU scientific sources"],
    "new_package_versions": [], "lock_update_scope": "only exact cognitive-store dependencies array",
    "root_integration_and_validation_pending": True, "project_code_executed": False,
    "tests_executed": False, "h_called": False, "git_ref_updated": False}
(OUT / "PROPOSAL_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"status": manifest["status"], "paths": len(records),
                  "patch": manifest["patch"], "new_package_versions": []}))
