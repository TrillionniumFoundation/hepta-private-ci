"""Read a Colab CAS using three externally anchored original receipts.

No provider calls, model execution, pickle/NPZ loading, release or lease edits.
The caller establishes the authenticity of the three expected SHA256 anchors.
"""
from contextlib import ExitStack
import hashlib
from pathlib import Path
import stat
import uuid
import zipfile

import priority_common as c

IDENTITY_FIELDS = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")


def retain_direct_core(metadata, declared, output, identity, report):
    """Retain provider-bound bytes before waiting for the larger index/ZIPs."""
    folder = output / "direct_core"
    folder.mkdir(mode=0o700)
    rows = []
    for name in c.ALIASES:
        if name not in metadata:
            continue
        raw = metadata[name]
        c.need({"bytes": len(raw), "sha256": c.digest(raw)} == declared[name], "direct-core hash binding")
        with (folder / name).open("xb") as stream:
            stream.write(raw)
        row = {"artifact": name, **declared[name], "saved_path": "direct_core/" + name,
               "provider_hash_verified": True, "classification": "unparsed_raw_bytes"}
        try:
            value = c.parse(raw)
            c.need(type(value) is dict, "core JSON must be an object")
            if value.get("schema") == "hepta-transport-missing-v1":
                c.need(value.get("artifact") == name and value.get("complete") is False
                       and all(value.get(k) == v for k, v in identity.fields().items()), "placeholder identity")
                row["classification"] = "transport_missing_placeholder"
            else:
                row["classification"] = "reported_science_json_without_source_admission"
        except (ValueError, TypeError) as exc:
            row["parse_failure"] = type(exc).__name__ + ": " + str(exc)[:256]
        rows.append(row)
    report["direct_core"] = {
        "files": rows, "expected_aliases": 4,
        "all_four_declared_alias_bytes_retained": len(rows) == 4,
        "all_four_reported_science_jsons_retained": len(rows) == 4 and all(
            v["classification"] == "reported_science_json_without_source_admission" for v in rows),
        "source_identity_verified": False, "original_manifest_crosslinks_verified": False,
    }


def provider_files(cache, anchors, identity, budget, report):
    cache = c.root_path(cache)
    evidence, retained = {}, {}
    c.need(set(anchors) == {"execute", "terminal", "manifest"}, "three raw anchors required")
    for role, (path, expected_sha) in anchors.items():
        pair, raw = c.file_bytes(path, 4 * 1024 * 1024, keep=True)
        c.need(pair["sha256"] == c.sha(expected_sha), "external evidence SHA mismatch")
        evidence[role], retained[role] = c.parse(raw), (path, pair)
    envelope, terminal, manifest = (evidence[k] for k in ("execute", "terminal", "manifest"))
    c.need(envelope.get("ok") is True and type(envelope.get("result")) is dict,
           "execute must retain original ok/result envelope")
    execute = envelope["result"]
    c.need(execute.get("schema") == "hepta-compute-job-v1"
           and execute.get("request_id") == identity.transport_request_id
           and execute.get("provider") == "colab", "wrong transport execution identity")
    intent, submitted = execute["intent"], execute["receipts"]["submit_local"]
    c.need(intent.get("source_sha256") == submitted.get("code_sha256") == identity.wrapper_sha256
           and intent.get("accelerator") == "T4" and type(intent.get("timeout")) is int
           and intent["timeout"] == 600 and sorted(intent.get("artifacts", [])) == sorted(c.NAMES),
           "frozen new transport contract mismatch")
    fixed = {key: submitted[key] for key in IDENTITY_FIELDS}
    c.need(all(type(v) is str and v for v in fixed.values()), "invalid provider identity")
    c.need(str(uuid.UUID(fixed["job_id"])) == fixed["job_id"], "noncanonical job UUID")
    c.sha(fixed["payload_sha256"])
    c.need(execute.get("adapter_job_id") == fixed["job_id"], "adapter job mismatch")
    c.need(set(manifest) == set(IDENTITY_FIELDS) | {"entries", "errors"}, "provider manifest schema")
    c.need(all(manifest.get(k) == v == terminal.get(k) for k, v in fixed.items()), "provider identity mismatch")
    c.need(terminal.get("artifact_manifest_sha256") == retained["manifest"][1]["sha256"]
           and type(terminal.get("artifact_manifest_size")) is int
           and terminal["artifact_manifest_size"] == retained["manifest"][1]["bytes"], "terminal manifest binding")
    c.need(terminal.get("state") in ("succeeded", "failed", "cancelled")
           and terminal.get("cloud_execution_stopped") is True
           and terminal.get("cloud_process_group_alive") is False
           and terminal.get("execution_started") is True and type(terminal.get("exit_code")) is int,
           "authoritative stopped terminal receipt required")
    entries = manifest["entries"]
    expected = set(c.NAMES) | {"stdout", "stderr"}
    c.need(type(entries) is dict and {"stdout", "stderr"} <= set(entries) <= expected
           and type(manifest["errors"]) is list, "provider file set")
    if terminal["state"] == "succeeded":
        c.need(terminal["exit_code"] == 0 and set(entries) == expected and not manifest["errors"],
               "provider success requires all declared artifacts")
    paths, declared, raw_metadata, total = {}, {}, {}, 0
    for name, row in entries.items():
        c.need(type(row) is dict and set(row) == {"remote_path", "sha256", "size"}, "provider entry schema")
        suffix = name + ".bin" if name in ("stdout", "stderr") else "work/" + name
        c.need(row["remote_path"] == "/content/hepta_jobs/" + fixed["job_id"] + "/" + suffix,
               "provider path binding")
        pair = {"bytes": c.integer(row["size"], budget.cap(name)), "sha256": c.sha(row["sha256"])}
        total += pair["bytes"]
        c.need(total <= budget.total, "all-provider aggregate cap")
        declared[name] = pair
        path = cache / pair["sha256"]
        c.need(not path.is_symlink(), "CAS input symlink")
        if not path.exists():
            continue
        if name in c.ALIASES or name in (c.INDEX, c.DELIVERY):
            actual, raw_metadata[name] = c.file_bytes(path, budget.cap(name), keep=True)
        else:
            actual = c.file_bytes(path, budget.cap(name))
        c.need(actual == pair, "provider CAS hash/size mismatch")
        paths[name] = path
    c.need(sum(declared[n]["bytes"] for n in c.ALIASES if n in declared) <= budget.aliases, "alias aggregate cap")
    report.update(anchors={k: v[1] for k, v in retained.items()}, adapter_job_id=fixed["job_id"],
                  provider_identity_bound=True, provider_terminal_state=terminal["state"],
                  provider_exit_code=terminal["exit_code"], expected_provider_bytes=total,
                  missing_provider_files=sorted(expected - set(paths)), provider_artifact_errors=manifest["errors"])
    return paths, declared, raw_metadata, retained


def reconstruct(paths, declared, metadata, output, science, identity, budget, report):
    if c.INDEX not in metadata or c.DELIVERY not in metadata:
        report["incomplete_reason"] = "index_or_delivery_not_retained"
        return
    index, delivery = (c.parse(metadata[n]) for n in (c.INDEX, c.DELIVERY))
    if index.get("schema") == "hepta-transport-missing-v1" or delivery.get("schema") == "hepta-transport-missing-v1":
        report["incomplete_reason"] = "producer_did_not_publish_transport_metadata"
        return
    c.need(index.get("schema") == "hepta-priority-multipart-v1"
           and delivery.get("schema") == "hepta-priority-delivery-v1", "new transport schema")
    for value in (index, delivery):
        c.need(all(value.get(k) == v for k, v in identity.fields().items()), "index/delivery identity")
    c.need(index.get("inventory_sha256") == c.INVENTORY_SHA and index.get("budget") == budget.__dict__, "inventory or budget mismatch")
    c.need(delivery.get("index") == declared[c.INDEX], "delivery index SHA binding")
    for value in (index, delivery):
        c.need(type(value.get("transport_complete")) is bool
               and (value.get("scientific_complete_reported") is None
                    or type(value.get("scientific_complete_reported")) is bool), "completion field types")
    c.need(delivery["transport_complete"] == index["transport_complete"]
           and delivery["scientific_complete_reported"] == index["scientific_complete_reported"],
           "completion metadata differs")
    c.need(type(delivery.get("complete")) is bool and type(delivery.get("required_exit_code")) is int
           and delivery["required_exit_code"] in (0, 1), "delivery exit contract")
    if delivery["complete"]:
        c.need(delivery["transport_complete"] and delivery["scientific_complete_reported"] is True
               and delivery["required_exit_code"] == 0 and not delivery.get("errors"), "false complete delivery")
    else:
        c.need(delivery["required_exit_code"] == 1, "partial must require nonzero wrapper exit")
        c.need(report["provider_exit_code"] != 0, "partial wrapper incorrectly exited zero")
    if report["provider_exit_code"] == 0 and report["provider_terminal_state"] == "succeeded":
        c.need(delivery["complete"], "provider succeeded on partial science/transport")
    artifacts = index["artifacts"]
    c.need(type(artifacts) is list and [v["path"] for v in artifacts] == list(c.PARTS), "fixed part sequence")
    part_rows = {v["path"]: v for v in artifacts}
    for name, row in part_rows.items():
        pair = {"bytes": c.integer(row["bytes"], budget.part - 1), "sha256": c.sha(row["sha256"])}
        c.integer(row["chunk_count"], 4096)
        if name in declared:
            c.need(pair == declared[name], "part anchor mismatch")
    files, needed, known, payload_total = index["files"], {n: {} for n in c.PARTS}, {}, 0
    c.need(type(files) is list and len(files) <= len(science.order), "file count bound")
    for number, row in enumerate(files):
        name = row["path"]
        c.need(name == science.order[number] and type(row["complete"]) is bool, "deterministic file prefix/order")
        chunks = row["chunks"]
        c.need(type(chunks) is list and len(chunks) <= 2049, "chunk list bound")
        if row["bytes"] is None:
            c.need(not chunks and not row["complete"] and row["sha256"] is None, "missing file must not claim bytes")
            continue
        size, offset = c.integer(row["bytes"], budget.total), 0
        for chunk in chunks:
            part, member = chunk["artifact"], chunk["member"]
            c.need(part in needed and member == f"chunks/{number:05d}/{offset:010d}.bin"
                   and member not in needed[part], "chunk path or reuse")
            length = c.integer(chunk["bytes"], c.CHUNK)
            c.need(type(chunk["offset"]) is int and chunk["offset"] == offset
                   and length == min(c.CHUNK, size - offset), "chunk length/offset")
            c.sha(chunk["sha256"])
            payload_total += length
            c.need(payload_total <= budget.total, "actual chunk payload aggregate cap")
            needed[part][member] = chunk
            offset += length
        if row["complete"]:
            c.need(offset == size and len(chunks) == max(1, (size + c.CHUNK - 1) // c.CHUNK), "complete file coverage")
            c.sha(row["sha256"])
        else:
            c.need(row["sha256"] is None and offset <= size, "partial file cannot claim full SHA")
        known[name] = row
    claimed = {r["path"] for r in files if r["complete"]}
    c.need(index.get("missing_files") == [v for v in science.order if v not in claimed], "missing-file accounting")
    if index["transport_complete"]:
        c.need(claimed == set(science.order) and not index.get("errors"), "false transport-complete claim")
    partials = output / ".partials"
    partials.mkdir(mode=0o700)
    available, reconstructed_total = {}, 0
    with ExitStack() as stack:
        zips = {}
        for name in c.PARTS:
            c.need(len(needed[name]) == part_rows[name]["chunk_count"], "index part chunk count")
            if name not in paths:
                continue
            bundle = stack.enter_context(zipfile.ZipFile(paths[name]))
            members = bundle.infolist()
            c.need(len(members) == len(needed[name]) and {v.filename for v in members} == set(needed[name]),
                   "ZIP member set/count mismatch")
            for v in members:
                c.need(not v.is_dir() and not v.flag_bits & 1 and v.compress_type == zipfile.ZIP_STORED
                       and v.file_size == v.compress_size == needed[name][v.filename]["bytes"]
                       and not stat.S_ISLNK(v.external_attr >> 16), "unsafe ZIP member")
                raw = bundle.read(v)
                c.need(c.digest(raw) == needed[name][v.filename]["sha256"], "chunk SHA mismatch")
            zips[name] = bundle
        for number, (name, row) in enumerate(known.items()):
            if not row["complete"] or any(v["artifact"] not in zips for v in row["chunks"]):
                continue
            reconstructed_total += row["bytes"]
            c.need(reconstructed_total <= budget.total, "complete reconstruction aggregate cap")
            temporary = partials / str(number)
            h, size = hashlib.sha256(), 0
            with temporary.open("xb") as stream:
                for chunk in row["chunks"]:
                    raw = zips[chunk["artifact"]].read(chunk["member"])
                    c.need(len(raw) == chunk["bytes"] and c.digest(raw) == chunk["sha256"], "changed chunk")
                    stream.write(raw)
                    h.update(raw)
                    size += len(raw)
            c.need(size == row["bytes"] and h.hexdigest() == row["sha256"], "reconstructed file SHA")
            target = output / name
            target.parent.mkdir(parents=True, exist_ok=True)
            c.need(not target.exists(), "duplicate reconstructed destination")
            temporary.rename(target)
            available[name] = {"bytes": size, "sha256": h.hexdigest()}
    partials.rmdir()
    aliases = index["aliases"]
    c.need(type(aliases) is dict and set(aliases) == set(c.ALIASES), "alias mapping set")
    verified_aliases = []
    for name, original in c.ALIASES.items():
        row = aliases[name]
        c.need(row.get("original") == original, "alias original path")
        if name not in metadata:
            continue
        if row.get("status") == "present":
            pair = {k: row[k] for k in ("bytes", "sha256")}
            c.need(pair == declared[name], "alias binding mismatch")
            if original in available:
                c.need(pair == available[original], "alias differs from reconstructed original")
            else:
                reconstructed_total += pair["bytes"]
                c.need(reconstructed_total <= budget.total, "alias reconstruction aggregate cap")
                target = output / original
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(metadata[name])
                available[original] = pair
            verified_aliases.append(name)
        else:
            placeholder = c.parse(metadata[name])
            c.need(row.get("status") == "missing_or_invalid" and placeholder.get("schema") == "hepta-transport-missing-v1"
                   and placeholder.get("complete") is False, "missing alias is not typed transport metadata")
    report["verified_direct_aliases"] = verified_aliases
    report["verified_files"] = [{"path": k, **v} for k, v in available.items()]
    try:
        def read(name):
            pair, raw = c.file_bytes(output / name, budget.aliases, keep=True)
            c.need(pair == available.get(name), "reconstructed metadata changed")
            return raw
        science_metadata = science.metadata(available, read, identity)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        report["science_metadata_failure"] = {"type": type(exc).__name__, "message": str(exc)[:1000]}
        return
    for name, pair in available.items():
        c.need(c.file_bytes(output / name, budget.total) == pair, "reconstructed file changed during audit")
    bound = science_metadata["original_manifest_bound_science_files"]
    unbound = (set(available) & set(science.tiers["full"])) - bound
    report["science_metadata_header_links_verified"] = True
    report["science_metadata_hash_links_verified"] = not unbound
    report["science_files_not_bound_by_original_manifest"] = sorted(unbound)
    report["scientific_complete_reported"] = science_metadata["scientific_complete_reported"]
    report["transport_tiers"] = {k: {"received": len(set(names) & set(available)), "expected": len(names),
                                      "bytes_complete": set(names) <= set(available)} for k, names in science.tiers.items()}
    report["tiers"] = {k: {"received": len(set(names) & bound), "expected": len(names),
                            "bytes_complete": set(names) <= bound,
                            "scope": "original-inner-manifest-bound; manifest itself outer-bound"}
                       for k, names in science.tiers.items()}
    report["full_scientific_evidence_received"] = report["tiers"]["full"]["bytes_complete"]
    report["all_expected_transport_files_received"] = set(available) == set(science.order)
    report["direct_core"]["source_identity_verified"] = True
    report["direct_core"]["original_manifest_crosslinks_verified"] = set(science.tiers["core"]) <= bound
    report["integrity_complete"] = (not report["missing_provider_files"] and report["all_expected_transport_files_received"]
                                    and index["transport_complete"] and delivery["transport_complete"])


def verify(cache, output, anchors, identity, science, budget=c.Budget()):
    identity.validate()
    budget.validate()
    output = c.root_path(output, exists=False)
    output.mkdir(mode=0o700)
    report = {"schema": "hepta-priority-provider-cache-integrity-v1", **identity.fields(),
              "integrity_complete": False, "full_scientific_evidence_received": False,
              "science_metadata_hash_links_verified": False, "verified_files": [],
              "independent_metrics_verified": False, "finite_diagnostics_verified": False,
              "router_collection_verified": False, "runtime_release_verified": False,
              "runtime_release_action_taken": False, "scientific_source_executed": False,
              "pickle_deserialization_performed": False, "release_ready": False}
    try:
        paths, declared, metadata, retained = provider_files(cache, anchors, identity, budget, report)
        report["provider_verified_aliases_available"] = [n for n in c.ALIASES if n in metadata]
        retain_direct_core(metadata, declared, output, identity, report)
        reconstruct(paths, declared, metadata, output, science, identity, budget, report)
        for name, path in paths.items():
            c.need(c.file_bytes(path, budget.cap(name)) == declared[name], "CAS changed during reconstruction")
        for path, pair in retained.values():
            c.need(c.file_bytes(path, 4 * 1024 * 1024) == pair, "external anchor changed during reconstruction")
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        report["integrity_complete"] = False
        report["full_scientific_evidence_received"] = False
        report["science_metadata_hash_links_verified"] = False
        report["science_metadata_header_links_verified"] = False
        for group in ("tiers", "transport_tiers"):
            for tier in report.get(group, {}).values():
                tier["bytes_complete"] = False
        if "direct_core" in report:
            report["direct_core"]["source_identity_verified"] = False
            report["direct_core"]["original_manifest_crosslinks_verified"] = False
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)[:1000]}
    (output / "priority_integrity.json").write_bytes(c.encode(report))
    return report
