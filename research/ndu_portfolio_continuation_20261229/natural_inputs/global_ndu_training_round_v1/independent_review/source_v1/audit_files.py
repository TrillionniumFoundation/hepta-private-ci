"""Opaque byte/ZIP verification and exact source/input/public/private provenance."""
import hashlib
from pathlib import Path
import zipfile
from audit_support import (WORK, ACTUAL, SCIENCE, SCIENCE_PIN, RUN_FREEZE, RUN_PIN,
    INPUTS, INPUT_PIN, PUBLIC_NAMES, PRIVATE_NAMES, ARMS, KINDS, SPLITS,
    pin, safe_name, regular_identity)

def provenance(a, run, q, results):
    frozen = a.load(SCIENCE, SCIENCE_PIN)
    planned = a.load(RUN_FREEZE, RUN_PIN)
    inputs = a.load(INPUTS, INPUT_PIN)
    expected_sources = {r["relative_path"]:pin(r) for r in frozen["files"]}
    expected_inputs = {r["name"]:pin(r) for r in inputs["files"]}
    a.check("scientific-source-count", len(expected_sources), 33)
    a.check("transport-packet-source-count", len(planned["packet_members"]), 52)
    a.check("private-input-count", len(expected_inputs), 14)
    a.check("private-input-byte-total", sum(r["bytes"] for r in expected_inputs.values()), 3248049)
    a.check("frozen-execution-route", planned["execution_route"], "rog")
    a.check("frozen-actual-location", planned["proposed_execution_directory"], str(ACTUAL))
    a.check("transport-source-before", run["source_before"], planned["packet_members"])
    a.check("transport-source-after", run["source_after"], run["source_before"])
    for name, expected in planned["packet_members"].items():
        safe_name(name)
        a.track(WORK / name, expected, maximum=262144)
    for filename in ("SOURCE_BEFORE.json", "SOURCE_AFTER.json"):
        path = results / filename
        if path.exists():
            a.check("scientific-source-original:" + filename, a.load(path), expected_sources)
        elif q.get("execution_complete"):
            a.check("scientific-source-missing:" + filename, False)
    for key in ("input_before", "input_after", "provided_input_after"):
        a.check("transport-input-identity:" + key, run[key], expected_inputs)
    for row in inputs["files"]:
        a.track(row["path"], pin(row), maximum=4 * 1024 * 1024)
        a.track(WORK / "private_inputs" / row["name"], pin(row), maximum=4 * 1024 * 1024)
    for filename in ("INPUT_BEFORE.json", "INPUT_AFTER.json"):
        path = results / filename
        if path.exists():
            a.check("scientific-input-original:" + filename, a.load(path), expected_inputs)
        elif q.get("execution_complete"):
            a.check("scientific-input-missing:" + filename, False)
    environment = a.load(results / "ENVIRONMENT.json")
    a.check("actual-torch", environment["torch"], "2.9.1+cpu")
    a.check("actual-python", environment["python"].split()[0], "3.12.3")
    a.check("actual-cpu-torch", environment["torch_cuda"], None)
    a.check("actual-thread-counts", (environment["threads"], environment["interop_threads"]), (1, 1))
    a.check("actual-single-affinity", len(environment["affinity"]), 1)
    a.check("actual-AS", environment["address_space"], [16 * 1024 ** 3] * 2)
    resource = run["resources"]
    a.check("actual-route", resource["execution_route"], "rog")
    a.check("actual-H-request", resource["requested_H_memory_max_bytes"], 2 * 1024 ** 3)
    a.check("AS-is-not-aggregate", resource["aggregate_enforcement_not_inferred_from_request_or_AS"], True)
    a.check("actual-clock-contract", [resource[k] for k in
        ("internal_activity_seconds", "whole_scientific_tree_seconds", "external_task_seconds")], [450, 540, 600])
    a.check("original-child-entered-once", run["child_preflight"]["scientific_entry_attempts"], 1)
    a.check("scientific-exit-consistency", run["supervision"]["scientific_exit_code"], 0 if q.get("passed") else 1)
    a.check("whole-tree-quiet-before-io", run["whole_tree_quiescent_before_artifact_io"], True)
    a.check("original-no-retry", run["no_automatic_scientific_retry"], True)
    a.check("external-delivery-not-claimed", run["external_delivery_acknowledged"], False)
    a.summary.update(environment={k:environment[k] for k in
        ("python", "executable", "torch", "torch_cuda", "torch_git", "torch_build",
         "affinity", "address_space", "threads", "interop_threads", "cgroup_observation")},
        whole_tree_quiescent_before_artifact_io=run["whole_tree_quiescent_before_artifact_io"],
        resource_observation_does_not_by_itself_establish_aggregate_memory_history=True)
    return planned, expected_inputs

def scientific_files(a, q, results, kept):
    private = q.get("evidence", {}).get("private_files", {})
    for name, expected in private.items():
        if name not in PRIVATE_NAMES:
            raise ValueError("unrecognized evidence Tensor name")
        a.track(results / "private" / name, expected, maximum=4 * 1024 * 1024)
    for name, expected in kept.items():
        a.check("latest-retained-version:" + name, private.get(name), expected)
    if q.get("execution_complete"):
        a.check("complete-28-private-tensors", sorted(private), sorted(PRIVATE_NAMES))
        a.check("complete-29-public-documents", all((results / name).is_file() for name in PUBLIC_NAMES))
        raw_public = [p for p in results.iterdir() if p.is_file() and
                      (p.name in PUBLIC_NAMES + ("FAILURE.json",) or
                       (p.name.startswith("EVENTS.") and p.name.endswith(".jsonl")))]
        amount = sum(a.track(p)["bytes"] for p in raw_public if p.name != "RESULT.json")
        evidence = q["evidence"]
        a.check("evidence-public-pre-result-bytes", evidence["public_bytes"], amount)
        retained_bytes = sum(pin["bytes"] for pin in private.values())
        a.check("evidence-retained-private-bytes", evidence["retained_private_bytes"], retained_bytes)
        a.check("evidence-private-retention-cap", retained_bytes <= 64 * 1024 * 1024)
        a.check("evidence-public-retention-cap", amount <= 32 * 1024 * 1024)
        physical_private = 0
        for arm in q["arms"]:
            physical_private += arm["initial_checkpoint"]["bytes"]
            for update in arm["updates"]:
                physical_private += update["gradient_point"]["bytes"] + update["gradient"]["bytes"]
                if update["accepted"]:
                    physical_private += update["accepted_checkpoint"]["bytes"]
            for ev in arm["final"].values():
                physical_private += sum(item["bytes"] for item in ev["private_predictions"].values())
        a.check("evidence-all-actual-write-versions",
            evidence["physical_evidence_bytes_written"], amount + physical_private)
        a.summary["private_retention_semantics"] = dict(files=len(private), retained_bytes=retained_bytes,
            total_written_private_versions_bytes=physical_private,
            overwritten_versions_have_public_identities_but_are_not_retained_private_snapshots=True)
    a.summary["private_values_not_loaded"] = True

def member_original(name):
    relative = safe_name(name)
    if name.startswith("sources/"):
        return WORK / safe_name(name[8:])
    if name.startswith("bootstrap/"):
        return WORK / "scientific_cwd" / relative.name
    return WORK / relative

def check_archive(a, path, row, public, allowed_public):
    if not row["archive_complete"]:
        a.notes.append(dict(archive=str(path), archive_complete=False,
            original_bytes_retained_without_ZIP_validity_claim=True))
        return
    a.track(path, pin(row), maximum=128 * 1024 * 1024)
    metadata = row["members"]
    if len(metadata) > 512 or sum(r["bytes"] for r in metadata.values()) > 128 * 1024 * 1024:
        raise ValueError("bounded original archive membership")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        a.check("archive-unique-members:" + path.name, len(names), len(set(names)))
        a.check("archive-exact-members:" + path.name, sorted(names), sorted(metadata))
        for name in names:
            safe_name(name)
            if public:
                a.check("public-whitelist:" + name, name in allowed_public)
            elif not (name.startswith("results/") or name.startswith("inputs/")):
                raise ValueError("private archive only original result/input bytes")
            info = archive.getinfo(name)
            if info.is_dir() or info.flag_bits & 1 or info.file_size > 8 * 1024 * 1024:
                raise ValueError("regular unencrypted bounded ZIP member")
            h, size = hashlib.sha256(), 0
            with archive.open(name) as stream:
                for chunk in iter(lambda: stream.read(65536), b""):
                    h.update(chunk); size += len(chunk)
            observed = dict(bytes=size, sha256=h.hexdigest())
            a.check("archive-member-SHA:" + path.name + ":" + name, observed, metadata[name])
            original = (WORK / "private_inputs" / name[7:]) if name.startswith("inputs/") else member_original(name)
            a.track(original, metadata[name], maximum=8 * 1024 * 1024)
            public_copy = ACTUAL / "public_review" / name
            if public and public_copy.exists():
                a.track(public_copy, metadata[name], maximum=8 * 1024 * 1024)
    a.check("archive-CRC-and-all-members:" + path.name, True)

def archive_delivery(a, manifest, planned, q, run):
    a.check("artifact-manifest-schema", manifest["schema"], "hepta.global-ndu-training-artifact-manifest.v2")
    for key, expected in (("declared_user_regular_files", 29), ("reserved_provider_outputs", 2),
            ("fixed_public_volumes", 4), ("fixed_private_volumes", 24),
            ("single_file_cap_bytes", 4 * 1024 * 1024), ("user_total_cap_bytes", 88 * 1024 * 1024),
            ("reserved_provider_maximum_bytes", 8 * 1024 * 1024),
            ("inclusive_total_cap_bytes", 96 * 1024 * 1024),
            ("reserved_provider_actual_bytes", None), ("scientific_retry_performed", False)):
        a.check("artifact-contract:" + key, manifest[key], expected)
    artifacts = WORK / "artifacts"
    original_dir = WORK / "archive_originals"
    declared = {r["file"]:pin(r) for r in manifest["artifact_files"]}
    a.check("delivered-volume-count", len(declared), 28)
    expected_names = ["training_" + group + ".volume%02d.zip" % i
        for group, count in (("public", 4), ("private", 24)) for i in range(count)]
    a.check("declared-volume-names", sorted(declared), sorted(expected_names))
    total = 0
    for name, expected in declared.items():
        safe_name(name)
        a.track(artifacts / name, expected, maximum=4 * 1024 * 1024)
        total += expected["bytes"]
    manifest_path = artifacts / "training_artifact_manifest.json"
    manifest_size = a.track(manifest_path, maximum=4 * 1024 * 1024)["bytes"]
    a.check("artifact-payload-accounting", manifest["artifact_payload_bytes"], total)
    a.check("artifact-manifest-self-bytes", manifest["manifest_bytes"], manifest_size)
    a.check("artifact-inclusive-user-bytes", manifest["actual_user_delivery_bytes"], total + manifest_size)
    a.check("artifact-inclusive-reserved-upper-bound", manifest["total_with_reserved_upper_bound_bytes"],
            total + manifest_size + 8 * 1024 * 1024)
    a.check("artifact-directory-complete", sorted(p.name for p in artifacts.iterdir()),
            sorted(list(declared) + ["training_artifact_manifest.json"]))
    allowed_public = {"sources/" + name for name in planned["packet_members"]}
    allowed_public |= {"results/" + name for name in PUBLIC_NAMES + ("FAILURE.json",)}
    allowed_public |= {"results/EVENTS.%03d.jsonl" % i for i in range(16)}
    allowed_public |= {"RESOURCES.json", "CHILD_COMMAND.json", "CHILD_PREFLIGHT.json",
        "SUPERVISOR_COMMAND.json", "SUPERVISOR_RECEIPT.json", "RUN_RECEIPT.json",
        "bootstrap/TRAINING_BOOTSTRAP_FAILURE.json"}
    allowed_public |= {"logs/" + name for name in
        ("training.stdout.log", "training.stderr.log", "supervisor.stdout.log", "supervisor.stderr.log")}
    original_index = {r["file"]:pin(r) for r in manifest["original_archive_identities"]}
    for group, count in (("public", 4), ("private", 24)):
        row = manifest["archives"][group]
        path = original_dir / row["file"]
        delivery = row["delivery"]
        if delivery["original"] is not None:
            actual = a.track(path, delivery["original"], maximum=128 * 1024 * 1024)
            a.check("retained-original-index:" + group, actual, original_index[row["file"]])
        check_archive(a, path, row, group == "public", allowed_public)
        rebuilt, offset, empty_seen = hashlib.sha256(), 0, False
        a.check("fixed-volume-count:" + group, len(delivery["volumes"]), count)
        for i, volume in enumerate(delivery["volumes"]):
            name = "training_" + group + ".volume%02d.zip" % i
            a.check("fixed-volume-name:" + group + "." + str(i), volume["file"], name)
            a.check("fixed-volume-identity:" + name, pin(volume), declared[name])
            with zipfile.ZipFile(artifacts / name) as archive:
                a.check("volume-member-inventory:" + name, archive.namelist(),
                        ["fragment.bin"] if volume["used"] else [])
                if volume["used"]:
                    a.check("used-after-empty-forbidden:" + name, not empty_seen)
                    a.check("volume-original-offset:" + name, volume["original_offset"], offset)
                    h, size = hashlib.sha256(), 0
                    with archive.open("fragment.bin") as stream:
                        for chunk in iter(lambda: stream.read(65536), b""):
                            h.update(chunk); rebuilt.update(chunk); size += len(chunk)
                    a.check("volume-fragment-identity:" + name,
                            dict(bytes=size, sha256=h.hexdigest()), volume["original_fragment"])
                    offset += size
                else:
                    empty_seen = True
                    a.check("unused-volume-is-22-byte-valid-ZIP:" + name, volume["bytes"], 22)
                    a.check("unused-volume-not-science:" + name,
                            volume["empty_volume_is_transport_metadata_not_scientific_evidence"], True)
        if delivery["fits_fixed_volume_count"]:
            a.check("reconstructed-original-byte-identity:" + group,
                    dict(bytes=offset, sha256=rebuilt.hexdigest()), delivery["original"])
            a.check("producer-reassembly-verification:" + group, delivery["reassembly_verified"], True)
    cap = (manifest["archive_collection_complete"] and len(declared) == 28
           and manifest_size <= 4 * 1024 * 1024 and total + manifest_size <= 88 * 1024 * 1024)
    a.check("delivery-cap-derivation", manifest["delivery_caps_satisfied"], bool(cap))
    a.check("archive-scientific-flag", manifest["scientific_stage_passed"], q.get("passed", False))
    a.check("archive-overall-pass-definition", manifest["passed"], bool(q.get("passed", False)
        and run["transport_invariants_passed"] and cap))
    a.summary.update(transport_passed=run["transport_invariants_passed"],
        delivered_artifact_pass=manifest["passed"], actual_user_artifact_bytes=total + manifest_size,
        reserved_bytes_are_upper_bound_not_observed_usage=True,
        retained_original_archives=original_index, private_tensor_count=manifest["actual_private_tensor_files"],
        private_pending_names=manifest["private_pending_names"], private_unlisted_names=manifest["private_unlisted_names"])
