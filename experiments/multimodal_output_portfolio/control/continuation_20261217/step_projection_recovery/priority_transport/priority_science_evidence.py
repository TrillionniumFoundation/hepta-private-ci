"""Scoped evidence for the new priority transport; no model or pickle loading.

The caller authenticates the report SHA and the three original receipt SHAs.
The report must come from the pinned priority reader; this module does not repeat
ZIP reconstruction or claim router collection/runtime release.
"""
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import sys
import types
import uuid

CAP = 512 * 1024 * 1024
COMMON_SHA = "5d4a74a429bb453e4d863d6569c9cf762e70c3962c2e574e60fc08375ce01b4e"
METRICS_SHA = "306f8ce973ecc7013d1477b841acbdb7d9d87727f8daade64fee35129607d995"
READER_SHA = "bd35ae69e64de72150a107220ecdfde5302815e1a9041403acbaa1bb09a22f1a"
SCOPES = ("core", "primary", "finite", "full")
COUNTS = {"core": 4, "primary": 95, "finite": 131, "full": 167}
IDENTITY_FIELDS = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pinned_module(filename, expected_sha):
    """Execute only fixed audit-support code, never a reconstructed science file."""
    path = Path(__file__).resolve().with_name(filename)
    with path.open("rb") as stream:
        raw = stream.read(128 * 1024 + 1)
    need(len(raw) <= 128 * 1024 and identity(raw)["sha256"] == expected_sha,
         "audit-support source identity: " + filename)
    name = "_ndu_audit_" + path.stem + "_" + expected_sha[:16]
    need(name not in sys.modules, "audit-support module was already injected")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), "exec"), module.__dict__)
    except BaseException:
        del sys.modules[name]
        raise
    return module, {"path": str(path), **identity(raw)}


c, COMMON_SOURCE = pinned_module("priority_common.py", COMMON_SHA)


def parse(raw):
    value = c.parse(raw)
    def finite(v):
        if type(v) is float:
            need(math.isfinite(v), "nonfinite JSON number")
        elif isinstance(v, dict):
            for item in v.values():
                finite(item)
        elif isinstance(v, list):
            for item in v:
                finite(item)
    finite(value)
    return value


def path_name(name):
    need(type(name) is str, "file name must be a string")
    path = PurePosixPath(name)
    need(name == path.as_posix() and not path.is_absolute() and "\\" not in name
         and "\0" not in name and all(x not in ("", ".", "..") for x in path.parts),
         "unsafe evidence name")
    return name


class EvidenceTree:
    def __init__(self, root, report_path, report_sha, *, scope, transport_id,
                 wrapper_sha, anchors, inventory_path, base_manifest_path):
        need(scope in SCOPES, "explicit requested scope required")
        self.scope = scope
        self.root = c.root_path(root)
        self.used, self.external, self.metadata_only = {}, {}, {}
        self.identity = c.Identity(transport_id, wrapper_sha).validate()
        inventory = self.external_read("inventory", inventory_path, c.INVENTORY_SHA)
        base = self.external_read("base_manifest", base_manifest_path, c.BASE_MANIFEST_SHA)
        self.science = c.Science(inventory, base)
        need({k: len(v) for k, v in self.science.tiers.items()} == COUNTS, "frozen tier counts")
        raw = self.external_read("priority_report", report_path, report_sha)
        self.report = report = parse(raw)
        need(report.get("schema") == "hepta-priority-provider-cache-integrity-v1"
             and all(report.get(k) == v for k, v in self.identity.fields().items()),
             "new priority report identity")
        need(report.get("scientific_source_executed") is False
             and report.get("pickle_deserialization_performed") is False
             and report.get("provider_identity_bound") is True, "provider report scope")
        self.provider_entries = self.bind_anchors(anchors)
        self.provenance = {k: report.get(k) for k in
            ("schema", "transport_request_id", "wrapper_sha256", "adapter_job_id", "anchors",
             "provider_terminal_state", "provider_exit_code", "router_collection_verified",
             "runtime_release_verified", "integrity_complete", "missing_provider_files")}
        self.provenance["required_reader_source_sha256"] = READER_SHA
        self.provenance["zip_reconstruction_repeated_by_this_audit"] = False
        entries, total = {}, 0
        for row in report["verified_files"]:
            name = path_name(row["path"])
            need(name in self.science.order and name not in entries, "unexpected or repeated reconstructed file")
            pair = {"bytes": c.integer(row["bytes"], CAP), "sha256": c.sha(row["sha256"])}
            entries[name] = pair
            total += pair["bytes"]
        need(total <= CAP, "reconstructed aggregate cap")
        self.entries, self.manifest, self.bound = entries, {}, set()
        if scope != "core":
            need(not report.get("failure") and report.get("science_metadata_header_links_verified") is True
                 and report.get("science_metadata_hash_links_verified") is True,
                 "numeric scope requires original metadata hash links")
            tier = report.get("tiers", {}).get(scope, {})
            need(tier.get("expected") == tier.get("received") == COUNTS[scope]
                 and tier.get("bytes_complete") is True
                 and tier.get("scope") == "original-inner-manifest-bound; manifest itself outer-bound",
                 "requested original-manifest-bound tier is incomplete")
            need(set(self.science.tiers[scope]) <= set(entries), "requested tier files absent")
        self.source_observations = {
            "priority_common.py": COMMON_SOURCE,
            "priority_science_evidence.py": self.observe_source(Path(__file__)),
        }

    def observe_source(self, path):
        pair = c.file_bytes(Path(path), 128 * 1024)
        return {"path": str(Path(path).resolve()), **pair}

    def external_read(self, role, path, expected_sha):
        path = Path(path)
        pair, raw = c.file_bytes(path, 4 * 1024 * 1024, keep=True)
        need(pair["sha256"] == c.sha(expected_sha), "external SHA anchor mismatch: " + role)
        self.external[role] = (path, pair)
        return raw

    def bind_anchors(self, anchors):
        need(set(anchors) == {"execute", "terminal", "manifest"}, "three original raw anchors required")
        records = {role: parse(self.external_read(role, path, digest))
                   for role, (path, digest) in anchors.items()}
        expected = {role: self.external[role][1] for role in anchors}
        need(self.report.get("anchors") == expected, "reader and actual raw anchors differ")
        envelope, terminal, manifest = (records[k] for k in ("execute", "terminal", "manifest"))
        need(envelope.get("ok") is True and type(envelope.get("result")) is dict,
             "preserve the real execute ok/result envelope")
        execution = envelope["result"]
        need(execution.get("schema") == "hepta-compute-job-v1"
             and execution.get("request_id") == self.identity.transport_request_id
             and execution.get("provider") == "colab", "actual execute identity")
        intent, submitted = execution["intent"], execution["receipts"]["submit_local"]
        need(intent.get("source_sha256") == submitted.get("code_sha256") == self.identity.wrapper_sha256
             and intent.get("accelerator") == "T4" and type(intent.get("timeout")) is int
             and intent["timeout"] == 600 and sorted(intent.get("artifacts", [])) == sorted(c.NAMES),
             "new wrapper/source/artifact contract")
        fixed = {k: submitted[k] for k in IDENTITY_FIELDS}
        need(all(type(v) is str and v for v in fixed.values()), "provider identity fields")
        need(str(uuid.UUID(fixed["job_id"])) == fixed["job_id"], "provider UUID")
        c.sha(fixed["payload_sha256"])
        need(execution.get("adapter_job_id") == fixed["job_id"] == self.report.get("adapter_job_id"),
             "adapter job binding")
        need(set(manifest) == set(IDENTITY_FIELDS) | {"entries", "errors"}
             and all(manifest.get(k) == v == terminal.get(k) for k, v in fixed.items()),
             "provider identity chain")
        need(terminal.get("artifact_manifest_sha256") == expected["manifest"]["sha256"]
             and type(terminal.get("artifact_manifest_size")) is int
             and terminal["artifact_manifest_size"] == expected["manifest"]["bytes"], "terminal/manifest anchor")
        need(terminal.get("state") in ("succeeded", "failed", "cancelled")
             and terminal.get("cloud_execution_stopped") is True
             and terminal.get("cloud_process_group_alive") is False
             and terminal.get("execution_started") is True and type(terminal.get("exit_code")) is int,
             "authoritative stopped execution required")
        need(self.report.get("provider_terminal_state") == terminal["state"]
             and self.report.get("provider_exit_code") == terminal["exit_code"], "terminal/report state")
        entries, total = {}, 0
        rows = manifest["entries"]
        names = set(c.NAMES) | {"stdout", "stderr"}
        need(type(rows) is dict and {"stdout", "stderr"} <= set(rows) <= names
             and type(manifest["errors"]) is list, "provider entry set")
        if terminal["state"] == "succeeded":
            need(terminal["exit_code"] == 0 and set(rows) == names and not manifest["errors"],
                 "provider success cannot omit declared exports")
        for name, row in rows.items():
            need(type(row) is dict and set(row) == {"remote_path", "sha256", "size"}, "provider entry schema")
            suffix = name + ".bin" if name in ("stdout", "stderr") else "work/" + name
            need(row["remote_path"] == "/content/hepta_jobs/" + fixed["job_id"] + "/" + suffix,
                 "provider artifact path")
            pair = {"bytes": c.integer(row["size"], c.Budget().cap(name)), "sha256": c.sha(row["sha256"])}
            total += pair["bytes"]
            entries[name] = pair
        need(total <= CAP and sum(entries[n]["bytes"] for n in c.ALIASES if n in entries) <= c.Budget().aliases,
             "provider byte limits")
        return entries

    def read(self, name, cap=128 * 1024 * 1024):
        need(name in self.entries, "unanchored reconstructed file: " + name)
        pair, raw = c.file_bytes(self.root / name, cap, keep=True)
        need(pair == self.entries[name], "reconstructed byte identity: " + name)
        self.used[name] = pair
        return raw

    def js(self, name):
        return parse(self.read(name, 16 * 1024 * 1024))

    def bind_scientific_manifest(self, manifest):
        rows = {}
        for item in manifest["files"]:
            name = path_name(item["path"])
            need(PurePosixPath(name).name == name and c.OUT + name not in rows, "inner manifest basename/repetition")
            rows[c.OUT + name] = {"bytes": c.integer(item["bytes"], CAP), "sha256": c.sha(item["sha256"])}
        need(set(rows) == set(self.science.tiers["full"]) - {c.OUT + "artifact-manifest.json"},
             "complete original manifest must declare all 166 original files")
        for name, pair in rows.items():
            if name in self.entries:
                need(self.entries[name] == pair, "original manifest/transport mismatch: " + name)
        evidence = self.science.metadata(self.entries, self.read, self.identity)
        self.bound = evidence["original_manifest_bound_science_files"]
        need(set(self.science.tiers[self.scope]) <= self.bound, "requested tier not bound by original manifest")
        for scope, names in self.science.tiers.items():
            expected = {"received": len(set(names) & self.bound), "expected": len(names),
                        "bytes_complete": set(names) <= self.bound,
                        "scope": "original-inner-manifest-bound; manifest itself outer-bound"}
            need(self.report.get("tiers", {}).get(scope) == expected, "reader tier count does not match actual bound names")
        self.manifest = rows

    def reference(self, record, required=True):
        name = record["file"]
        need(type(name) is str and PurePosixPath(name).name == name and name not in ("", ".", ".."),
             "result reference must be basename")
        full = c.OUT + name
        pair = {"bytes": c.integer(record["bytes"], CAP), "sha256": c.sha(record["sha256"])}
        need(self.manifest.get(full) == pair, "result reference differs from original inner manifest")
        if full in self.entries:
            need(self.entries[full] == pair, "result reference differs from reconstructed identity")
        if required:
            need(full in self.bound, "required result reference was not recovered")
        else:
            self.metadata_only[full] = {
                **pair, "present_in_transport_report": full in self.entries,
                "independently_rehashed_by_this_scope": False,
                "scope": "original inner manifest metadata only; no parameter/array bytes inspected",
            }
        return full

    def hash_reference(self, record):
        name = self.reference(record)
        pair = c.file_bytes(self.root / name, CAP)
        need(pair == self.entries[name], "binary reference SHA mismatch")
        self.used[name] = pair
        return {"path": name, **pair, "deserialized": False}

    def npz(self, record):
        name = self.reference(record)
        need(name.endswith(".npz"), "only NPZ enters the array reader")
        return self.metrics.safe_npz(self.read(name))

    def core_report(self):
        rows = self.report.get("direct_core", {}).get("files", [])
        need(len(rows) == 4 and {r.get("artifact") for r in rows} == set(c.ALIASES),
             "all four provider-bound direct JSON aliases required")
        summaries = []
        for row in rows:
            artifact = row["artifact"]
            name = "direct_core/" + artifact
            pair = self.provider_entries.get(artifact)
            need(row.get("saved_path") == name and row.get("provider_hash_verified") is True
                 and {k: row[k] for k in ("bytes", "sha256")} == pair, "direct JSON provider binding")
            actual, raw = c.file_bytes(self.root / name, c.Budget().aliases, keep=True)
            need(actual == pair, "direct JSON retained bytes changed")
            self.used[name] = actual
            value = parse(raw)
            need(type(value) is dict and value.get("schema") != "hepta-transport-missing-v1",
                 "direct alias contains a placeholder or nonobject")
            summaries.append({"artifact": artifact, **actual,
                "reported_fields": {k: value[k] for k in
                    ("schema", "protocol", "request_id", "complete", "all_training_complete", "test_or_ood_generated")
                    if k in value}})
        return {"files": summaries, "quality_metrics_computed": False, "arrays_opened": 0,
                "scientific_source_identity_verified_by_this_core_scope": False,
                "original_scientific_hash_links_verified_by_this_core_scope": False,
                "scope": "Provider-bound raw JSON metadata only; completion fields are reported, not validated science."}

    def finish(self):
        if self.scope != "core":
            need(set(self.science.tiers[self.scope]) <= set(self.used), "not every requested scientific file was hashed")
        for name, pair in self.used.items():
            need(c.file_bytes(self.root / name, CAP) == pair, "audited file changed")
        for path, pair in self.external.values():
            need(c.file_bytes(path, 4 * 1024 * 1024) == pair, "external anchor changed")
        for row in self.source_observations.values():
            need(c.file_bytes(Path(row["path"]), 128 * 1024) == {k: row[k] for k in ("bytes", "sha256")},
                 "audit-support source changed")
