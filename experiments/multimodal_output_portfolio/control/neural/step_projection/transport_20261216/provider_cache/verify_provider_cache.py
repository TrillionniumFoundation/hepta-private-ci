#!/usr/bin/env python3
"""Reconstruct provider CAS artifacts using externally anchored raw evidence."""
import argparse
import json
from pathlib import Path
import uuid

import multipart_core as core

IDENTITY = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")
PROVIDER_NAMES = core.NAMES + ["stdout", "stderr"]
REPORT = "provider_cache_integrity.json"


def anchored_json(path, expected_sha, cap):
    size, digest, raw = core.file_hash(Path(path), cap, keep=True)
    core.need(digest == core.sha(expected_sha), "external evidence anchor mismatch")
    value = core.json_bytes(raw)
    core.need(type(value) is dict, "evidence must be a JSON object")
    return value, (size, digest)


def verify(cache, output, manifest_path, manifest_sha, terminal_path, terminal_sha,
           execute_path, execute_sha, transport_id):
    cache, output = Path(cache), Path(output)
    core.need(cache.absolute() == cache.resolve() and cache.is_dir(), "unsafe CAS directory")
    core.need(output.absolute() == output.resolve() and not output.exists(), "output must be new without symlink")
    output.mkdir(parents=True, mode=0o700)
    report = {"schema": "hepta-step-projection-provider-cache-integrity-v1",
              "evidence_mode": "provider_cache", "scientific_request_id": core.SCIENCE_ID,
              "transport_request_id": transport_id, "integrity_complete": False,
              "router_collection_verified": False, "runtime_release_verified": False,
              "runtime_release_action_taken": False, "scientific_source_reexecuted": False,
              "available_provider_files": [], "missing_provider_files": [], "verified_files": []}
    try:
        specs = (("manifest", manifest_path, manifest_sha, 1024*1024),
                 ("terminal", terminal_path, terminal_sha, 4*1024*1024),
                 ("execute", execute_path, execute_sha, 4*1024*1024))
        evidence, anchors = {}, {}
        for role, path, digest, cap in specs:
            evidence[role], anchors[role] = anchored_json(path, digest, cap)
        report["anchors"] = {role: {"bytes": pair[0], "sha256": pair[1]} for role, pair in anchors.items()}
        manifest, terminal, envelope = (evidence[key] for key in ("manifest", "terminal", "execute"))
        core.need(envelope.get("ok") is True and type(envelope.get("result")) is dict,
                  "execute evidence requires explicit ok/result envelope")
        execute = envelope["result"]
        core.need(execute.get("schema") == "hepta-compute-job-v1"
                  and execute.get("request_id") == transport_id and execute.get("provider") == "colab",
                  "execute request identity mismatch")
        intent, submitted = execute["intent"], execute["receipts"]["submit_local"]
        core.need(intent.get("source_sha256") == core.SOURCE_SHA
                  and intent.get("accelerator") == "T4" and type(intent.get("timeout")) is int
                  and intent["timeout"] == 600 and sorted(intent.get("artifacts", [])) == sorted(core.NAMES),
                  "frozen source contract mismatch")
        core.need(submitted.get("code_sha256") == core.SOURCE_SHA, "submitted source mismatch")
        identity = {key: submitted[key] for key in IDENTITY}
        core.need(all(type(v) is str and v for v in identity.values()), "invalid identity field")
        core.need(str(uuid.UUID(identity["job_id"])) == identity["job_id"], "job must be canonical UUID")
        core.sha(identity["payload_sha256"])
        core.need(execute.get("adapter_job_id") == identity["job_id"], "adapter binding mismatch")
        core.need(set(manifest) == set(IDENTITY) | {"entries", "errors"}, "provider manifest schema")
        core.need(all(manifest.get(key) == value == terminal.get(key) for key, value in identity.items()),
                  "provider identity mismatch")
        core.need(manifest["errors"] == [] and type(manifest["errors"]) is list, "provider artifact errors")
        core.need(terminal.get("artifact_manifest_sha256") == anchors["manifest"][1]
                  and type(terminal.get("artifact_manifest_size")) is int
                  and terminal["artifact_manifest_size"] == anchors["manifest"][0], "terminal manifest binding")
        core.need(terminal.get("state") in ("succeeded", "failed", "cancelled")
                  and terminal.get("cloud_execution_stopped") is True
                  and terminal.get("cloud_process_group_alive") is False
                  and terminal.get("execution_started") is True, "cloud terminality not certified")
        core.need(type(terminal.get("exit_code")) is int, "missing terminal exit code")
        entries = manifest["entries"]
        core.need(type(entries) is dict and set(entries) == set(PROVIDER_NAMES), "provider file set")
        report.update(adapter_job_id=identity["job_id"], payload_sha256=identity["payload_sha256"],
                      source_sha256=core.SOURCE_SHA, provider_terminal_state=terminal["state"],
                      provider_exit_code=terminal["exit_code"], cloud_execution_stopped_reported=True)
        paths, declared, metadata_raw, total, available = {}, {}, {}, 0, 0
        for name in PROVIDER_NAMES:
            row = entries[name]
            core.need(type(row) is dict and set(row) == {"remote_path", "sha256", "size"}, "provider entry schema")
            suffix = name + ".bin" if name in ("stdout", "stderr") else "work/" + name
            core.need(row["remote_path"] == "/content/hepta_jobs/" + identity["job_id"] + "/" + suffix,
                      "provider remote path mismatch")
            cap = 30*1024*1024-1 if name in core.PARTS else 1024*1024
            expected = core.integer(row["size"], cap), core.sha(row["sha256"])
            total += expected[0]
            core.need(total <= core.CAP, "aggregate provider byte limit")
            path = cache / expected[1]
            paths[name] = path
            declared[name] = {"bytes": expected[0], "sha256": expected[1]}
            core.need(not path.is_symlink(), "CAS input symlink")
            if not path.exists():
                report["missing_provider_files"].append(name)
                continue
            if name in (core.INDEX, core.DELIVERY):
                size, digest, metadata_raw[name] = core.file_hash(path, cap, keep=True)
                actual = size, digest
            else:
                actual = core.file_hash(path, cap)
            core.need(actual == expected, "provider CAS file hash or size mismatch")
            available += actual[0]
            report["available_provider_files"].append({"name": name, "bytes": actual[0], "sha256": actual[1]})
        report.update(provider_file_count=len(entries), expected_provider_bytes=total, available_provider_bytes=available)
        core.need(not report["missing_provider_files"], "provider cache incomplete")
        stats = core.reconstruct(paths, declared, metadata_raw, output, report)
        for name, row in declared.items():
            cap = 30*1024*1024-1 if name in core.PARTS else 1024*1024
            core.need(core.file_hash(paths[name], cap) == (row["bytes"], row["sha256"]),
                      "retained CAS input changed during reconstruction")
        for role, path, digest, cap in specs:
            core.need(core.file_hash(Path(path), cap) == anchors[role], "retained anchor changed during reconstruction")
        report.update(stats, integrity_complete=True)
        return report
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        (output / REPORT).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("cache", "output", "manifest", "manifest-sha256", "terminal", "terminal-sha256",
                 "execute", "execute-sha256", "transport-request-id"):
        parser.add_argument("--" + flag, required=True)
    args = parser.parse_args()
    try:
        result = verify(args.cache, args.output, args.manifest, args.manifest_sha256, args.terminal,
                        args.terminal_sha256, args.execute, args.execute_sha256, args.transport_request_id)
    except Exception as exc:
        print(json.dumps({"integrity_complete": False, "failure": type(exc).__name__ + ": " + str(exc)}))
        return 1
    print(json.dumps({k: v for k, v in result.items() if k not in ("verified_files", "available_provider_files")},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

