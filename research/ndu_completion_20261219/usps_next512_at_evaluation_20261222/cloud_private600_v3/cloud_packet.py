"""Lossless fixed private-input envelopes. No provider call, model or filesystem write."""
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import struct
import time
import zipfile
import zlib
from cloud_bytes import need, pin, canonical, unique, PART_BYTES, ARTIFACTS

PREFIX_MAGIC = b"USPSPFX1"
PREFIX_CAP = 64 << 20
PRIVATE_CAP = 8 << 20
FILE_CAP = 4 << 20
PREFIX_NAMES = ("PREFIX_00.zlib", "PREFIX_01.zlib")
INPUT_NAMES = ("SCIENCE_SOURCES.json", "DATA_INPUTS.zip",
               "CLOUD_AUTH.json", "NUMERIC_QUALIFICATION.json", *PREFIX_NAMES)
COHORT = dict(bytes=795526, sha256="926a700383e676fe0f00cc9d0d34758de531a33a2c173d85723db813353db939")
PREP_RECEIPT = dict(bytes=1075, sha256="d067a2ad1eaca1f63dc9c66d41101b2e2f86b764bc58870ca8e4c625172ac567")
PREP_RESULT = dict(bytes=412903, sha256="1bb7e7837934319725fc8073acc065d9d6673abb388d2308952e340c07a90da1")
PREP_MANIFEST = dict(bytes=451, sha256="38de7077e4fa2cb47090eeef0474965672a38506894ae58e9e0f474060e34016")
ORIGINAL_PLAN = dict(bytes=41390, sha256="3146c313943dfc775374695a1c74560b6716a196a4b96d489f52ba300d2f6f7f")


def prefix_names(group, fold):
    need(type(group) is int and type(fold) is bool and
         ((0 <= group < 64 and not fold) or (group == 64 and fold)), "fixed_prefix_group")
    if group == 0:
        return ()
    return ("FACTOR.json",) + tuple("COMMIT_%04d.json" % i for i in range(8*group)) + (
        tuple("SCORE_%04d.json" % i for i in range(512)) if fold else ())


def prefix_limit(name):
    return 32768 if name.startswith("SCORE_") else 65536


def pack_prefix(records, group, fold=False):
    """Pure packaging of original bytes; never replaces COMMIT validation."""
    names = prefix_names(group, fold)
    need(type(records) is dict and set(records) == set(names), "whole_original_prefix_set")
    raw = bytearray(PREFIX_MAGIC + struct.pack(">HBH", group, int(fold), len(names)))
    for name in names:
        value = records[name]
        need(type(value) is bytes and 0 < len(value) <= prefix_limit(name), "prefix_record_byte_cap")
        raw.extend(struct.pack(">I", len(value)))
        raw.extend(value)
        need(len(raw) <= PREFIX_CAP, "prefix_plain_cap")
    compressed = zlib.compress(bytes(raw), 6)
    need(0 < len(compressed) < 2*PART_BYTES, "actual_prefix_private_capacity")
    chunks = {PREFIX_NAMES[0]: compressed[:PART_BYTES]}
    if len(compressed) > PART_BYTES:
        chunks[PREFIX_NAMES[1]] = compressed[PART_BYTES:]
    return chunks, dict(group=group, fold=fold, compressed=pin(compressed),
        plain=pin(raw), records={name: pin(records[name]) for name in names},
        pieces={name: pin(value) for name, value in chunks.items()})


def unpack_prefix(chunks, expected, group, fold, deadline, work):
    need(type(work) is dict and not work, "fresh_prefix_decode_work")
    work.update(compressed_bytes=0, decompressed_bytes=0, pieces=0, records=0, complete=False)
    names = prefix_names(group, fold)
    need(type(chunks) is dict and tuple(chunks) in ((PREFIX_NAMES[0],), PREFIX_NAMES)
         and set(expected) == {"group", "fold", "compressed", "plain", "records", "pieces"}
         and expected["group"] == group and expected["fold"] is fold
         and set(expected["records"]) == set(names), "exact_prefix_declaration")
    need({k: pin(v) for k, v in chunks.items()} == expected["pieces"]
         and all(type(v) is bytes and 0 < len(v) < FILE_CAP for v in chunks.values()),
         "prefix_physical_input_pins")
    compressed = b"".join(chunks.values())
    work["compressed_bytes"] = len(compressed)
    need(len(compressed) <= PRIVATE_CAP and pin(compressed) == expected["compressed"]
         and 13 <= expected["plain"]["bytes"] <= PREFIX_CAP, "compressed_prefix_pin")
    decoder, plain = zlib.decompressobj(), bytearray()
    for at in range(0, len(compressed), 65536):
        need(time.monotonic() < deadline, "prefix_decode_deadline")
        part = decoder.decompress(compressed[at:at+65536], PREFIX_CAP+1-len(plain))
        plain.extend(part)
        work["pieces"] += 1
        work["decompressed_bytes"] += len(part)
        need(len(plain) <= PREFIX_CAP and not decoder.unconsumed_tail, "prefix_expansion_cap")
    tail = decoder.flush(PREFIX_CAP+1-len(plain))
    plain.extend(tail)
    work["decompressed_bytes"] += len(tail)
    need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
         and len(plain) <= PREFIX_CAP and pin(plain) == expected["plain"], "whole_prefix_decode")
    need(plain[:8] == PREFIX_MAGIC and struct.unpack(">HBH", plain[8:13]) ==
         (group, int(fold), len(names)), "prefix_fixed_header")
    position, records = 13, {}
    for name in names:
        need(position + 4 <= len(plain), "prefix_record_header")
        n = struct.unpack(">I", plain[position:position+4])[0]
        position += 4
        need(0 < n <= prefix_limit(name) and position+n <= len(plain), "prefix_record_range")
        body = bytes(plain[position:position+n])
        position += n
        need(pin(body) == expected["records"][name], "original_prefix_record_pin")
        records[name] = body
        work["records"] += 1
    need(position == len(plain), "no_prefix_trailing_data")
    work["complete"] = True
    return records


def data_members(raw, expected, deadline):
    """A single stored ZIP, exact 13-member inventory before any model import."""
    need(type(raw) is bytes and len(raw) < FILE_CAP and type(expected) is dict
         and len(expected) == 13, "fixed_data_packet_bounds")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        items = archive.infolist()
        need(len(items) == 13 and not archive.comment
             and len({i.filename for i in items}) == 13
             and {i.filename for i in items} == set(expected), "exact_data_member_set")
        total, result = 0, {}
        for item in items:
            need(time.monotonic() < deadline and Path(item.filename).name == item.filename
                 and not item.is_dir() and item.compress_type == zipfile.ZIP_STORED
                 and not item.flag_bits & 1 and stat.S_ISREG(item.external_attr >> 16)
                 and not item.extra and 0 < item.file_size < FILE_CAP,
                 "ordinary_stored_data_member")
            need(item.file_size == expected[item.filename]["bytes"], "data_member_size")
            total += item.file_size
            need(total < FILE_CAP, "data_total_plain_cap")
            body = archive.read(item)
            need(pin(body) == expected[item.filename], "whole_data_member_pin")
            result[item.filename] = body
    need(pin(result["COHORT.npz"]) == COHORT
         and pin(result["COHORT_RECEIPT.json"]) == PREP_RECEIPT
         and pin(result["PREP_RESULT.json"]) == PREP_RESULT
         and pin(result["PREP_MANIFEST.json"]) == PREP_MANIFEST
         and pin(result["INPUT_PLAN.json"]) == ORIGINAL_PLAN, "actual_preparation_and_original_plan")
    old = unique(result["PREP_RESULT.json"])
    need(old["schema"] == "hepta.usps-next512.prepare-owner-result.v1"
         and old["passed"] is True and old["first_error"] is None and not old["final_errors"]
         and old["checks"]["passed"] is True and old["checks"]["completed"] is True
         and len(old["checks"]["cases"]) == 8 and all(x["verified"] is True for x in old["checks"]["cases"])
         and old["source_before"] == old["source_after"] and old["input_before"] == old["input_after"]
         and old["model_calls"] == old["training_updates"] == old["reverse_calls"] == 0,
         "accepted_actual_preparation_fields")
    manifest = unique(result["PREP_MANIFEST.json"])
    need(manifest["COHORT.npz"] == COHORT and manifest["COHORT_RECEIPT.json"] == PREP_RECEIPT
         and manifest["RESULT.json"] == PREP_RESULT, "preparation_output_manifest_join")
    plan = unique(result["INPUT_PLAN.json"])
    for role, item in plan["weight_inputs"].items():
        name = role + ".npz"
        need(name in result and pin(result[name]) ==
             {"bytes": item["bytes"], "sha256": item["sha256"]}, "original_weight_input:" + role)
    return result, plan


def private_manifest(files, paths, owning_task, license_name):
    """Return a declaration only; the original router supplies the private context."""
    need(type(files) is dict and 1 <= len(files) <= 16 and set(files) == set(paths)
         and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", owning_task)
         and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", license_name), "fixed_private_manifest_arguments")
    rows = []
    for name, raw in sorted(files.items()):
        need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", name)
             and type(raw) is bytes and 0 < len(raw) < FILE_CAP
             and Path(paths[name]).is_absolute(), "private_manifest_member")
        rows.append(dict(name=name, path=paths[name], **pin(raw)))
    total = sum(row["bytes"] for row in rows)
    need(total <= PRIVATE_CAP, "actual_complete_private_input_capacity")
    return canonical(dict(schema="hepta-private-input-manifest-v1", owning_task=owning_task,
        is_private=True, license_name=license_name, total_bytes=total, files=rows), 128 << 10)


def provider_key(task):
    need(type(task) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", task),
         "fixed_original_router_task_id")
    return "hc-" + hashlib.sha256(task.encode("utf-8")).hexdigest()[:40]


def _approved_route(auth_raw, source_freeze_raw):
    from cloud_admission import routing_identity, valid_pin
    auth, freeze = unique(auth_raw), unique(source_freeze_raw)
    identity = routing_identity(auth)
    need(pin(source_freeze_raw)["sha256"] == auth["source_freeze_sha256"]
         and freeze["schema"] == "hepta.usps-cloud.complete-source-freeze.v1",
         "approved_complete_source_freeze")
    entry = valid_pin(freeze["entry"])
    wanted = dict(auth["input_pins"], **{"CLOUD_AUTH.json": pin(auth_raw)})
    need(0 < entry["bytes"] <= 262144 and 1 <= len(wanted) <= 16
         and all(0 < valid_pin(value)["bytes"] < FILE_CAP for value in wanted.values())
         and sum(value["bytes"] for value in wanted.values()) <= PRIVATE_CAP,
         "actual_source_and_whole_private_capacity")
    return auth, identity, entry, wanted


def original_plan_command(auth_raw, account, paths, source_freeze_raw):
    """Build argv only; the original installed router owns planning and every effect."""
    auth, identity, _entry, _wanted = _approved_route(auth_raw, source_freeze_raw)
    need(type(account) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", account)
         and set(paths) == {"code", "manifest"}
         and all(Path(v).is_absolute() and ".." not in Path(v).parts for v in paths.values()),
         "fixed_original_plan_arguments")
    args = ["plan", "--request-id", identity["owning_task"], "--provider", "colab",
            "--account", account, "--accelerator", "cpu", "--timeout", "600",
            "--source", paths["code"], "--private-input-manifest", paths["manifest"],
            "--colab-resource-profile", "private-ml-cpu600-as16g-art96m-v1",
            "--colab-private-inputs-cpu600-v1"]
    for name in ARTIFACTS[:-2]:
        args += ["--artifact", name]
    return dict(executable="/home/qian-qi/.local/bin/hepta-compute", args=args,
                expected_identity=identity, expected_account_identity=auth["account_identity_sha256"],
                performs_cloud_allocation=False, automatic_retry=False)


def original_commands(record, auth_raw, account, source_freeze_raw, manifest_raw, job_id=None):
    """Validate an actual original plan. No direct allocate/submit/run alternative."""
    auth, identity, entry, wanted = _approved_route(auth_raw, source_freeze_raw)
    task, key = identity["owning_task"], identity["provider_request_id"]
    need(type(record) is dict and record.get("provider") == "colab"
         and record.get("account") == account and record.get("request_id") == task
         and record.get("provider_request_id") == record.get("provision_key") == key
         and record.get("account_identity_sha256") == auth["account_identity_sha256"]
         and type(record.get("intent")) is dict, "actual_original_router_identity")
    intent = record["intent"]
    raw_intent = json.dumps(intent, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"), allow_nan=False).encode("utf-8")
    need(pin(raw_intent)["sha256"] == record["digest"]
         and intent["source_sha256"] == entry["sha256"]
         and intent["requested_provider"] == "colab" and intent["requested_account"] == account
         and intent["accelerator"] == "cpu" and intent["timeout"] == 600
         and intent["artifacts"] == sorted(ARTIFACTS)
         and intent["private_input_manifest_sha256"] == pin(manifest_raw)["sha256"]
         and intent["private_input_files"] ==
             [dict(name=name, **wanted[name]) for name in sorted(wanted)]
         and intent["private_input_total_bytes"] == sum(v["bytes"] for v in wanted.values()),
         "original_router_full_intent_and_private_input_binding")
    original_root = Path("/home/qian-qi/.local/state/hepta-compute/jobs") / hashlib.sha256(task.encode()).hexdigest()
    need(record["source"] == str(original_root/"source.py")
         and record["private_input_manifest"] == str(original_root/"private-input-manifest.json"),
         "original_router_frozen_paths")
    context_from_router(record)
    prefix = [account, "--provision-key", key, "run"]
    result = dict(executable="/home/qian-qi/.local/bin/hepta-compute",
        execute=["execute", "--request-id", task], inspect=["inspect", "--request-id", task],
        collect=["collect", "--request-id", task, "--max-bytes", "100663296"],
        provider_executable="/home/qian-qi/.local/bin/hepta-colab-account",
        inspect_key=prefix+["inspect-key", "--key", key],
        original_context_path=str(original_root/"colab-private-context.json"),
        identity=identity, automatic_retry=False, direct_submit=None, direct_run=None,
        status=None, fetch=None, effect_owner="original hepta-compute Router.execute")
    if job_id is not None:
        need(type(job_id) is str and re.fullmatch(r"[A-Za-z0-9-]{1,128}", job_id)
             and record.get("adapter_job_id") == job_id, "actual_original_job_id")
        result.update(status=prefix+["status", "--job-id", job_id],
            fetch=[prefix+["fetch", "--job-id", job_id, "--artifact", name,
                           "--destination", "<Root-create-only-path>"]
                   for name in ("stdout", "stderr", *ARTIFACTS)])
    return result


def pack_data(original_raw, cohort_raw, receipt_raw, result_raw, manifest_raw, plan_raw, deadline):
    """Pure fixed ZIP construction; use only original raw bytes, not reconstructed arrays."""
    plan = unique(plan_raw)
    need(type(original_raw) is dict and set(original_raw) == set(plan["weight_inputs"])
         and len(original_raw) == 8, "all_eight_original_private_inputs")
    members = {role + ".npz": raw for role, raw in original_raw.items()}
    members.update({"COHORT.npz": cohort_raw, "COHORT_RECEIPT.json": receipt_raw,
                    "PREP_RESULT.json": result_raw, "PREP_MANIFEST.json": manifest_raw,
                    "INPUT_PLAN.json": plan_raw})
    expected = {name: pin(raw) for name, raw in members.items()}
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name in sorted(members):
            need(time.monotonic() < deadline, "data_packet_deadline")
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(item, members[name])
    raw = target.getvalue()
    decoded, _ = data_members(raw, expected, deadline)
    need(decoded == members, "data_packet_complete_roundtrip")
    return raw, expected


def context_from_router(record):
    """Validation projection only; Router.execute alone writes the original context."""
    intent = record["intent"]
    value = dict(intent["colab_private_input_protocol"])
    value.update(router_binding={"task_id":record["request_id"], "intent_sha256":record["digest"],
        "account_identity_sha256":record["account_identity_sha256"]},
        manifest_sha256=intent["private_input_manifest_sha256"],
        files=intent["private_input_files"], total_bytes=intent["private_input_total_bytes"])
    need(set(value) == {"schema", "router_binding", "manifest_sha256", "files", "total_bytes",
                        "archive", "process_profile", "protocol_sha256"}
         and value["schema"] == "hepta-colab-private-inputs-cpu600-v1"
         and value["protocol_sha256"] == "1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9"
         and intent["colab_resource_profile"] == "private-ml-cpu600-as16g-art96m-v1",
         "exact_existing_private600_context")
    return canonical(value, 32768)[:-1]  # Original protocol canonical JSON has no terminal LF.
