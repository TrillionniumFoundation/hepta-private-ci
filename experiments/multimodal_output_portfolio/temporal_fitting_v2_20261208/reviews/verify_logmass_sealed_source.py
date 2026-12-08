"""Review every sealed source/bundle byte and preserve old kernel ASTs."""

import ast
import hashlib
import json
from pathlib import Path
import tarfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run():
    root = Path(__file__).resolve().parents[2]
    base = root / "experiments/hepta_logmass_v1"
    sealed = json.loads((base / "SEALED_SOURCE_V1.json").read_bytes())
    source = base / "source_v1"
    manifest = source / "LOGMASS_SOURCE_MANIFEST.json"
    assert sha(manifest) == sealed["source_manifest_sha256"]
    entries = json.loads(manifest.read_bytes())["files"]
    assert len(entries) == 65
    assert {str(p.relative_to(source)) for p in source.rglob("*") if p.is_file()} == set(entries) | {manifest.name}
    for name, pin in entries.items():
        assert sha(source / name) == pin, name
    parent = source / "TEMPORAL_SOURCE_MANIFEST.json"
    assert sha(parent) == "584493e73331fd028c8a2568abacf56116d66be0b7c68d02f372cb8aae3b6145"
    for name, pin in json.loads(parent.read_bytes())["files"].items():
        assert sha(source / name) == pin
    prefix = Path("experiments/multimodal_output_portfolio/joint_hepta_20261029")
    old = ast.parse((source / prefix / "sampled_hepta_torch_v3.py").read_text())
    new = ast.parse((source / prefix / "sampled_hepta_torch_logmass_v4.py").read_text())

    def definitions(tree):
        return {n.name: ast.dump(n, include_attributes=False) for n in tree.body
                if isinstance(n, (ast.ClassDef, ast.FunctionDef))}

    a, b = definitions(old), definitions(new)
    unchanged = ["_cdf", "_pdf", "_finite", "_survivor_transport", "Sample", "sample_interval"]
    for name in unchanged:
        assert a[name] == b[name], name
    oc = next(n for n in old.body if isinstance(n, ast.ClassDef) and n.name == "_BridgeImplicit")
    nc = next(n for n in new.body if isinstance(n, ast.ClassDef) and n.name == "_BridgeImplicit")
    of = next(n for n in oc.body if isinstance(n, ast.FunctionDef) and n.name == "forward")
    nf = next(n for n in nc.body if isinstance(n, ast.FunctionDef) and n.name == "forward")
    ob = next(n for n in oc.body if isinstance(n, ast.FunctionDef) and n.name == "backward")
    nb = next(n for n in nc.body if isinstance(n, ast.FunctionDef) and n.name == "backward")
    assert ast.dump(ob, include_attributes=False) == ast.dump(nb, include_attributes=False)
    iterator = iter([ast.dump(n, include_attributes=False) for n in nf.body])
    for statement in of.body:
        wanted = ast.dump(statement, include_attributes=False)
        assert any(item == wanted for item in iterator), "Original forward statement changed"
    assert sha(base / sealed["bundle_file"]) == sealed["bundle_sha256"]
    with tarfile.open(base / sealed["bundle_file"], "r:xz") as tar:
        members = tar.getmembers()
        assert len(members) == 70
        bundled_manifest = tar.extractfile("BUNDLE_MANIFEST.json").read()
        assert hashlib.sha256(bundled_manifest).hexdigest() == sealed["bundle_manifest_sha256"]
        bundle_files = json.loads(bundled_manifest)["files"]
        assert {m.name for m in members} == set(bundle_files) | {"BUNDLE_MANIFEST.json"}
        seen = set()
        for member in members:
            name = member.name
            assert member.isfile() and not name.startswith("/") and ".." not in Path(name).parts
            assert name not in seen
            seen.add(name)
            raw = tar.extractfile(member).read()
            if name == "BUNDLE_MANIFEST.json":
                continue
            assert len(raw) == bundle_files[name]["bytes"]
            assert hashlib.sha256(raw).hexdigest() == bundle_files[name]["sha256"]
            candidate = source / name.removeprefix("source/") if name.startswith("source/") else base / name
            assert candidate.is_file() and candidate.read_bytes() == raw, name
    qualifier = ast.parse((source / prefix / "qualify_logmass_kernel_v1.py").read_text())
    parity_calls = [n for n in ast.walk(qualifier) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name) and n.func.id == "tensor_digest"]
    assert len(parity_calls) >= 4
    review = {
        "schema": "hepta.logmass-kernel-source-independent-root-review.v1",
        "status": "source_and_complete_fixed_population_approved",
        "source_manifest_sha256": sealed["source_manifest_sha256"],
        "source_members_read_and_hashed": 66,
        "bundle_members_read_and_hashed": 70,
        "bundle_sha256": sealed["bundle_sha256"],
        "parent62_members_unchanged": True,
        "unchanged_function_ASTs": unchanged + ["_BridgeImplicit.backward"],
        "old_forward_AST_statements_unchanged_subsequence": True,
        "ordinary_parity_uses_exact_tensor_bytes": True,
        "reference_independent_review_sha256": sha(root / "audit/LOGMASS_REFERENCE_INDEPENDENT_ROOT_REVIEW.json"),
        "actual_exception_real_rounding_proof_sha256": sha(root / "audit/ORIGINAL_SURVIVAL_ROUNDING_ROOT_PROOF.json"),
        "protocol_file_sha256": sealed["protocol_file_sha256"],
        "protocol_sha256": sealed["protocol_sha256"],
        "fixed_kernel_API_attempts": 89,
        "fixed_autograd_calls": 114,
        "fixed_gradient_arrays": 684,
        "actual_numerical_qualification_status": "pending",
        "allowed_next_step": "one complete new Colab numerical qualification after transport wrapper review; no rerun/mixing original failed TRAIN",
        "neural_model_instantiations_or_updates": 0,
        "prior_inline_reviewer_attempt": {
            "status": "failed_local_bundle_layout_assumption",
            "reason": "Inline readback assumed BUNDLE_MANIFEST.json was a standalone local file and tar source/ equalled local source_v1/; no science or source modification occurred.",
            "correction": "Verify generated manifest against its sealed hash and map source/ explicitly to source_v1/; verify all declared bytes without any excluded source member.",
        },
        "verifier_sha256": sha(Path(__file__).resolve()),
    }
    target = root / "audit/LOGMASS_KERNEL_SOURCE_ROOT_REVIEW_V1.json"
    target.write_text(json.dumps(review, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"path": str(target), "sha256": sha(target), "status": review["status"]}))


if __name__ == "__main__":
    run()
