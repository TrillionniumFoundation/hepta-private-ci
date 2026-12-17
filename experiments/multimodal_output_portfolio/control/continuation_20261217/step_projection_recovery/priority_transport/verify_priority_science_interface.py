#!/usr/bin/env python3
"""Fixed synthetic evidence-interface cases; no real science or numerical gate."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import traceback

HERE = Path(__file__).resolve().parent
SOURCE_PINS = {
    "audit_priority_step_projection.py": "c73df1c2adce01e8d894fe2417c1d1f3e6bd6b82c2aaf9ce88e2b4a5f9c6805d",
    "priority_science_evidence.py": "f25e391d67efa627309bdac2535d6493c0eb7a7fc69b82cb6e1781349609c8ac",
    "priority_common.py": "5d4a74a429bb453e4d863d6569c9cf762e70c3962c2e574e60fc08375ce01b4e",
    "science_metrics.py": "306f8ce973ecc7013d1477b841acbdb7d9d87727f8daade64fee35129607d995",
}
REFERENCE_BLOBS = {
    "references/frozen_inventory.json": "daaae20f9e1340eec60b664b7e5addedf7de6a50",
    "references/original_base_manifest.json": "fdeee5dca08ed32289772b54c0746501ae096de3",
    "references/contract_derivation.json": "cc428dd7532f44b7751cdf5ea1e3644eb1a791d8",
    "references/sources/source_manifest.json": "748f3f661c36263132bfc49b665820759b04ae54",
    "references/sources/PROTOCOL.md": "a5a71fe604d19680fdabeb1573f50e167a059ec0",
    "references/sources/run_generator_step_projection.py": "9002f5e822f51b359392649a680084c98b699365",
    "references/sources/run_neural_portfolio.py": "c40eaff83cd2b9a83f28fa1ddec386145819872c",
    "references/sources/projection_contract.py": "8345fc1ca53f24d7ab82bef4c4d2b79130e7dfc1",
    "references/sources/legacy_generator_repair.py": "aed1e8c4103917bb2fa70508e1c74ba8096cd305",
    "references/sources/step_projection.py": "70023b431c4d5c8ccddbb625d43ee47c0a805041",
    "references/sources/train_projection.py": "9ace4ae38b3af878c8a728b0f091cae82ac38d41",
    "references/sources/preflight_projection.py": "6a6c86da37b3489988a3a447ce2fca14527254ea",
}
REJECTIONS = {
    5: "requested tier files absent",
    6: "requested original-manifest-bound tier is incomplete",
    7: "requested original-manifest-bound tier is incomplete",
    8: "requested original-manifest-bound tier is incomplete",
    10: "external SHA anchor mismatch: priority_report",
    11: "external SHA anchor mismatch: manifest",
    12: "provider identity chain",
    13: "direct alias contains a placeholder or nonobject",
    14: "audited file changed",
    15: "external anchor changed",
    16: "result reference differs from original inner manifest",
    17: "new transport cannot reuse original wrapper identity",
    18: "audit-support source identity: science_metrics.py",
    19: "duplicate JSON key",
}
NAMES = (
    "core_four_aliases_no_arrays", "primary95", "finite131", "full167_bytes_only",
    "primary_does_not_hash_optional_weights", "missing_primary_member",
    "no_primary_to_finite_upgrade", "no_finite_to_full_upgrade",
    "transport_tier_is_not_scientific_tier", "incomplete_science_rejected_by_entry",
    "wrong_report_anchor", "wrong_manifest_anchor", "provider_job_mismatch",
    "core_placeholder_refused", "late_science_file_change", "late_report_change",
    "wrong_optional_metadata_hash", "old_wrapper_refused", "support_source_pin_mismatch",
    "duplicate_key_in_actual_execute",
)


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def source_snapshot():
    rows = {}
    for name, digest in SOURCE_PINS.items():
        raw = (HERE / name).read_bytes()
        need(pin(raw)["sha256"] == digest, "source pin: " + name)
        rows[name] = pin(raw)
    for name, expected_blob in REFERENCE_BLOBS.items():
        raw = (HERE / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        need(blob == expected_blob, "reference Git pin: " + name)
        rows[name] = {**pin(raw), "git_blob": blob}
    return rows


class Fixture:
    """Counterfactual provider receipts are test data, never actual execution receipts."""
    def __init__(self, folder, scope, auditor):
        self.folder, self.a = folder, auditor
        self.c = c = auditor.support.c
        self.view = folder / "reconstructed"
        self.view.mkdir(parents=True)
        self.inventory = HERE / "references/frozen_inventory.json"
        self.base = HERE / "references/original_base_manifest.json"
        self.science = c.Science(self.inventory.read_bytes(), self.base.read_bytes())
        self.scope, self.transport_id = scope, "synthetic-scope-interface-only"
        self.wrapper = b"# Synthetic transport fixture. No executable scientific content.\n"
        self.wrapper_sha = pin(self.wrapper)["sha256"]
        self.identity = c.Identity(self.transport_id, self.wrapper_sha)
        raw = {}
        for name, expected in self.science.pins.items():
            source = HERE / "references" / name
            raw[name] = source.read_bytes()
            need(pin(raw[name]) == expected, "frozen reference source pin")
        source_manifest = json.loads(raw["sources/source_manifest.json"])
        derivation = json.loads((HERE / "references/contract_derivation.json").read_bytes())
        contract_raw = derivation["canonical_json"].encode()
        need(pin(contract_raw)["sha256"] == self.science.inventory["frozen_contract"]["sha256"],
             "contract derivation pin")
        self.result = {
            "protocol": "generator-step-projection-v1", "request_id": c.SCIENCE,
            "complete": True, "sources": source_manifest,
            "source_manifest_sha256": c.digest(raw["sources/source_manifest.json"]),
            "contract": json.loads(contract_raw), "contract_sha256": c.digest(contract_raw),
        }
        for name in self.science.tiers["full"]:
            raw[name] = ("SYNTHETIC BYTES ONLY; NOT SCIENCE ARRAY OR TORCH PICKLE: " + name + "\n").encode()
        raw[c.OUT + "result.json"] = encoded(self.result)
        raw[c.OUT + "selection_freeze.json"] = encoded({"all_training_complete": True, "test_or_ood_generated": False})
        raw[c.OUT + "engineering_preflight.json"] = encoded({"complete": True, "scope": "synthetic bytes"})
        self.manifest = {"request_id": c.SCIENCE, "complete": True, "files": [
            {"path": name.removeprefix(c.OUT), **pin(value)} for name, value in raw.items()
            if name in self.science.tiers["full"] and name != c.OUT + "artifact-manifest.json"]}
        raw[c.OUT + "artifact-manifest.json"] = encoded(self.manifest)
        raw["cloud_step_projection_bundle.py"] = self.wrapper
        raw["input_provenance.json"] = encoded({
            "schema": "hepta-public-pinned-inputs-v1", "commit": c.COMMIT,
            "files": [{"path": name, **pair} for name, pair in self.science.inputs.items()]})
        raw["execution.json"] = encoded({"synthetic": True})
        raw["logs/step_projection.stdout.txt"] = raw["logs/step_projection.stderr.txt"] = b""
        need(set(raw) == set(self.science.order), "synthetic full-name inventory")
        self.raw = raw
        present = set() if scope == "core" else set(self.science.provenance) | set(self.science.tiers[scope])
        self.entries = {name: pin(raw[name]) for name in present}
        for name in present:
            write(self.view / name, raw[name])
        self.provider = {name: pin(raw[original]) for name, original in c.ALIASES.items()}
        for name, original in c.ALIASES.items():
            write(self.view / "direct_core" / name, raw[original])
        fixed = {"job_id": "00000000-0000-4000-8000-000000000001",
                 "payload_sha256": "1" * 64, "endpoint": "synthetic.invalid",
                 "kernel_id": "synthetic-kernel", "session_id": "synthetic-session"}
        self.execute = {"ok": True, "result": {
            "schema": "hepta-compute-job-v1", "request_id": self.transport_id, "provider": "colab",
            "adapter_job_id": fixed["job_id"],
            "intent": {"source_sha256": self.wrapper_sha, "accelerator": "T4", "timeout": 600,
                       "artifacts": list(c.NAMES)},
            "receipts": {"submit_local": {**fixed, "code_sha256": self.wrapper_sha}}}}
        provider_rows = {}
        for name in (*c.NAMES, "stdout", "stderr"):
            pair = self.provider.get(name, pin(b"synthetic export"))
            suffix = name + ".bin" if name in ("stdout", "stderr") else "work/" + name
            provider_rows[name] = {"remote_path": "/content/hepta_jobs/" + fixed["job_id"] + "/" + suffix,
                                   "size": pair["bytes"], "sha256": pair["sha256"]}
        self.provider_manifest = {**fixed, "entries": provider_rows, "errors": []}
        self.terminal = {**fixed, "state": "succeeded", "exit_code": 0, "execution_started": True,
                         "cloud_execution_stopped": True, "cloud_process_group_alive": False}
        self.report = {
            "schema": "hepta-priority-provider-cache-integrity-v1", **self.identity.fields(),
            "adapter_job_id": fixed["job_id"], "scientific_source_executed": False,
            "pickle_deserialization_performed": False, "provider_identity_bound": True,
            "provider_terminal_state": "succeeded", "provider_exit_code": 0,
            "verified_files": [{"path": name, **pair} for name, pair in self.entries.items()],
            "science_metadata_header_links_verified": scope != "core",
            "science_metadata_hash_links_verified": scope != "core",
            "tiers": {kind: {"expected": len(names), "received": len(set(names) & present),
                             "bytes_complete": set(names) <= present,
                             "scope": "original-inner-manifest-bound; manifest itself outer-bound"}
                      for kind, names in self.science.tiers.items()},
            "transport_tiers": {kind: {"expected": len(names), "received": len(set(names) & present),
                                      "bytes_complete": set(names) <= present}
                                for kind, names in self.science.tiers.items()},
            "direct_core": {"files": [
                {"artifact": name, **self.provider[name], "saved_path": "direct_core/" + name,
                 "provider_hash_verified": True} for name in self.c.ALIASES]},
        }
        self.publish()

    def publish(self, execute_raw=None):
        blobs = {"execute": encoded(self.execute) if execute_raw is None else execute_raw,
                 "manifest": encoded(self.provider_manifest)}
        pair = pin(blobs["manifest"])
        self.terminal.update(artifact_manifest_sha256=pair["sha256"], artifact_manifest_size=pair["bytes"])
        blobs["terminal"] = encoded(self.terminal)
        self.anchors = {}
        for role, raw in blobs.items():
            path = self.folder / (role + ".json")
            path.write_bytes(raw)  # Deliberate fixture mutations only inside this case's owned directory.
            self.anchors[role] = (path, pin(raw)["sha256"])
        self.report["anchors"] = {role: pin(raw) for role, raw in blobs.items()}
        self.report_path = self.folder / "priority_integrity.json"
        self.report_path.write_bytes(encoded(self.report))
        self.report_sha = pin(self.report_path.read_bytes())["sha256"]

    def tree(self, scope=None, report_sha=None, anchors=None, wrapper_sha=None):
        return self.a.EvidenceTree(self.view, self.report_path, report_sha or self.report_sha,
            scope=scope or self.scope, transport_id=self.transport_id,
            wrapper_sha=wrapper_sha or self.wrapper_sha, anchors=anchors or self.anchors,
            inventory_path=self.inventory, base_manifest_path=self.base)

    def check_bytes(self, tree):
        tree.bind_scientific_manifest(tree.js(self.c.OUT + "artifact-manifest.json"))
        for name in self.science.tiers[tree.scope]:
            tree.read(name)
        tree.finish()
        return tree


def run(output):
    need(sys.flags.optimize == 0, "optimization must be disabled")
    before = source_snapshot()
    main_name = "audit_priority_step_projection.py"
    raw = (HERE / main_name).read_bytes()
    need(pin(raw) == before[main_name] and pin(raw)["sha256"] == SOURCE_PINS[main_name],
         "loaded main differs from admitted source bytes")
    spec = importlib.util.spec_from_file_location("scoped_auditor_under_test", HERE / main_name)
    auditor = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(HERE / main_name), "exec"), auditor.__dict__)
    report = {"schema": "hepta.priority-science-interface-fixtures.v1", "complete": False, "cases": [],
              "source_before": before, "source_after": None, "cohort": list(NAMES),
              "real_provider_receipts_used": False, "real_science_arrays_examined": False,
              "scope": "Synthetic evidence bytes and metadata interface only; no numerical science acceptance.",
              "scientific_source_executions": 0, "model_calls": 0, "provider_calls": 0,
              "python_version": sys.version, "numpy_version": auditor.np.__version__,
              "isolated": sys.flags.isolated, "optimize": sys.flags.optimize}
    for number, name in enumerate(NAMES):
        row = {"name": name, "expected_outcome": "success" if number < 5 else "reject", "passed": False}
        report["cases"].append(row)
        try:
            scope = ("core", "primary", "finite", "full")[number] if number < 4 else "primary"
            if number == 4:
                scope = "full"
            elif number == 7:
                scope = "finite"
            elif number == 13:
                scope = "core"
            f = Fixture(output / ("%02d_" % (number + 1) + name), scope, auditor)
            expected_error = None
            if number < 4:
                tree = f.tree()
                if scope == "core":
                    value = tree.core_report()
                    need(value["arrays_opened"] == 0 and not value["quality_metrics_computed"], "core scope")
                    tree.finish()
                    result = auditor.audit(f.view, f.report_path, f.report_sha, scope="core",
                        transport_id=f.transport_id, wrapper_sha=f.wrapper_sha, anchors=f.anchors,
                        inventory_path=f.inventory, base_manifest_path=f.base)
                    need(result["scope_audit_complete"] and not result["independent_metrics_verified"]
                         and not result["old_protocol_evidence_complete"] and not result["science_array_read_attempted"],
                         "core entry falsely claimed science")
                else:
                    f.check_bytes(tree)
                    need(len(set(f.science.tiers[scope]) & tree.used.keys()) == auditor.support.COUNTS[scope], "tier size")
            elif number == 4:
                tree = f.tree(scope="primary")
                tree.bind_scientific_manifest(tree.js(f.c.OUT + "artifact-manifest.json"))
                name_pt = f.c.OUT + "weights_11_hepta_native.pt"
                tree.reference({"file": Path(name_pt).name, **tree.manifest[name_pt]}, required=False)
                (f.view / name_pt).unlink()
                f.check_bytes(tree)
                need(name_pt not in tree.used and tree.metadata_only[name_pt]["independently_rehashed_by_this_scope"] is False,
                     "optional weight was promoted to verified")
            else:
                def operation():
                    if number == 5:
                        f.report["verified_files"] = [v for v in f.report["verified_files"]
                            if v["path"] != f.c.OUT + "data_train.npz"]
                        f.publish()
                        return f.tree()
                    if number in (6, 7):
                        return f.tree(scope="finite" if number == 6 else "full")
                    if number == 8:
                        f.report["tiers"]["primary"]["bytes_complete"] = False
                        f.publish()
                        return f.tree()
                    if number == 9:
                        result = json.loads(f.raw[f.c.OUT + "result.json"])
                        result["complete"] = False
                        path = f.view / (f.c.OUT + "result.json")
                        path.write_bytes(encoded(result))
                        f.report["verified_files"] = [{"path": n, **(pin(path.read_bytes()) if n == f.c.OUT + "result.json" else p)}
                                                     for n, p in f.entries.items()]
                        f.publish()
                        value = auditor.audit(f.view, f.report_path, f.report_sha, scope="primary",
                            transport_id=f.transport_id, wrapper_sha=f.wrapper_sha, anchors=f.anchors,
                            inventory_path=f.inventory, base_manifest_path=f.base)
                        need(not value["scope_audit_complete"] and value["failure"]["message"] == "original science is incomplete"
                             and not value["independent_metrics_verified"] and not value["science_array_read_attempted"],
                             "incomplete science promoted or arrays touched")
                        return {"type": "StructuredFailure", "message": value["failure"]["message"]}
                    if number == 10:
                        return f.tree(report_sha="0" * 64)
                    if number == 11:
                        anchors = dict(f.anchors)
                        anchors["manifest"] = (anchors["manifest"][0], "0" * 64)
                        return f.tree(anchors=anchors)
                    if number == 12:
                        f.terminal["job_id"] = "00000000-0000-4000-8000-000000000002"
                        f.publish()
                        return f.tree()
                    if number == 13:
                        artifact = next(iter(f.c.ALIASES))
                        raw = encoded({"schema": "hepta-transport-missing-v1", "complete": False})
                        (f.view / "direct_core" / artifact).write_bytes(raw)
                        f.provider_manifest["entries"][artifact].update(size=len(raw), sha256=pin(raw)["sha256"])
                        f.report["direct_core"]["files"][0].update(pin(raw))
                        f.publish()
                        return f.tree().core_report()
                    tree = f.tree()
                    if number in (14, 15):
                        f.check_bytes(tree)
                        path = f.view / (f.c.OUT + "data_train.npz") if number == 14 else f.report_path
                        path.write_bytes(path.read_bytes() + b"\n")
                        return tree.finish()
                    if number == 16:
                        tree.bind_scientific_manifest(tree.js(f.c.OUT + "artifact-manifest.json"))
                        return tree.reference({"file": "weights_11_hepta_native.pt", "bytes": 1, "sha256": "0" * 64}, required=False)
                    if number == 17:
                        return f.tree(wrapper_sha=f.c.OLD_WRAPPER)
                    if number == 18:
                        return auditor.support.pinned_module("science_metrics.py", "0" * 64)
                    if number == 19:
                        raw = encoded(f.execute)
                        raw = b'{"ok":true,' + raw[1:]
                        f.publish(execute_raw=raw)
                        return f.tree()
                    raise RuntimeError("unhandled fixed case")
                if number == 9:
                    expected_error = operation()
                else:
                    try:
                        operation()
                    except (ValueError, OSError, KeyError, TypeError) as exc:
                        expected_error = {"type": type(exc).__name__, "message": str(exc)}
                    need(expected_error is not None, "invalid evidence accepted")
                    need(REJECTIONS[number] in expected_error["message"], "negative case failed for an unrelated reason")
            row.update(passed=True, expected_rejection=expected_error)
        except Exception:
            row["failure"] = traceback.format_exc()
        (output / "verification.json").write_bytes(encoded(report))
    need("torch" not in sys.modules, "Torch import is outside the interface fixture")
    report["torch_imported"] = False
    report["source_after"] = source_snapshot()
    need(report["source_before"] == report["source_after"], "source changed")
    report["complete"] = len(report["cases"]) == 20 and all(v["passed"] for v in report["cases"])
    (output / "verification.json").write_bytes(encoded(report))
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    output = Path(args.output).absolute()
    need(output == output.resolve() and not output.exists(), "fresh exclusive output required")
    output.mkdir(mode=0o700)
    value = run(output)
    print(json.dumps({"complete": value["complete"], "cases": len(value["cases"]), "science": False}))
    return 0 if value["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
