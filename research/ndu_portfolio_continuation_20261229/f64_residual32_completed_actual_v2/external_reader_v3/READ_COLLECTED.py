"""Separate stdlib readback of four archives. No extraction, imports of science or recomputation."""
import argparse
import hashlib
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zipfile

HERE = Path(__file__).resolve(strict=True).parent
sys.path.insert(0, str(HERE))
from actions_io import Failure, bounded_read, identity, pin, put
from archive_io import grouping
from evidence_view import View, json_bytes
from result_checks import sealed, validate_completed
from transport_binding import require
from transport_limits import ACTIVE, ARCHIVE_NAMES, CAPS, DELIVERY_NAME, FREEZE_SHA, REQUEST


def inspect(args, checkpoint, open_resources):
    paths = {name: Path(getattr(args, name)) for name in
             ("delivery", "run", "lifecycle", "platform_stdout", "platform_stderr",
              "host_stdout", "host_stderr")}
    run_raw, delivery_raw, life_raw = [bounded_read(paths[n], cap) for n, cap in
                                      (("run", 262144), ("delivery", 524288), ("lifecycle", 65536))]
    for raw, wanted in ((run_raw, args.run_sha256), (delivery_raw, args.delivery_sha256),
                        (life_raw, args.lifecycle_sha256)):
        require(hashlib.sha256(raw).hexdigest() == wanted, "EXTERNAL_PIN")
    run, delivery, life = map(json_bytes, (run_raw, delivery_raw, life_raw))
    require(paths["delivery"].name == DELIVERY_NAME and run["schema"] == "hepta.f64-residual32.portable-run.v1"
            and run["request_id"] == REQUEST and run["caps"] == CAPS
            and run["execution_route"] == "hepta_rog_bounded"
            and run["science_freeze"]["sha256"] == FREEZE_SHA and len(run["source_originals"]) == 57
            and set(run["transport_files"]) == ACTIVE and run["automatic_retries"] == 0
            and run["maximum_scientific_executions"] == 1, "FROZEN_RUN")
    require(life["schema"] == "hepta.f64-residual32.rog-public-lifecycle.v1"
            and life["execution_route"] == "hepta_rog_bounded"
            and life["request_id"] == REQUEST and life["authoritative_status"] == "succeeded"
            and type(life["authoritative_exit_code"]) is int and life["authoritative_exit_code"] == 0
            and life["originals_collected"] is True and life["provider_allocated"] is False
            and life["lease_release_receipt"] is None and life["output_complete"] is True
            and life["output_durable"] is True and life["terminal_publication_confirmed"] is True
            and life["scientific_execution_count"] == 1 and life["automatic_retries"] == 0
            and life["run"] == pin(run_raw), "PUBLIC_LIFECYCLE_PROJECTION")
    require(set(life) == {"schema", "request_id", "authoritative_status", "authoritative_exit_code",
        "originals_collected", "provider_allocated", "lease_release_receipt",
        "execution_route", "output_complete", "output_durable", "terminal_publication_confirmed",
        "scientific_execution_count", "automatic_retries",
        "source_python", "run", "raw_status_identity", "projection_scope"}
        and life["projection_scope"] == "safe fields only; raw authority reviewed separately",
        "NO_PRIVATE_CONTROL_FIELDS")
    require(paths["platform_stdout"].resolve(strict=True) == paths["host_stdout"].resolve(strict=True)
            and paths["platform_stderr"].resolve(strict=True) == paths["host_stderr"].resolve(strict=True),
            "ROG_SINGLE_OUTER_PAIR_ALIASED_NOT_FABRICATED_PLATFORM_LOGS")
    origin = life["raw_status_identity"]
    require(set(origin) == {"bytes", "sha256"} and type(origin["bytes"]) is int
            and origin["bytes"] >= 0 and type(origin["sha256"]) is str and len(origin["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in origin["sha256"]), "RAW_STATUS_IDENTITY_ONLY")
    require(delivery["schema"] == "hepta.f64-residual32.delivery.v1"
            and delivery["complete_tree_quiescent"] is True and delivery["scientific_passed"] is True
            and delivery["passed_before_final_exit"] is True and delivery["primary"] is None
            and delivery["secondary"] == [] and delivery["secondary_unrecorded"] == 0
            and delivery["incomplete_archives"] == [] and len(delivery["archives"]) == 4,
            "COMPLETE_DELIVERY")
    index, expected, archive_pins, handles = {}, [], {}, {}
    for number, item in enumerate(delivery["archives"]):
        checkpoint()
        name = ARCHIVE_NAMES[number]
        require(item["name"] == name and item["archive_complete"] is True, "FOUR_FIXED_ARCHIVES")
        path = paths["delivery"].parent / name
        archive_pin = identity(path, CAPS["archive_file_bytes"])
        require(archive_pin == {k: item[k] for k in ("bytes", "sha256")}, "RAW_ARCHIVE_PIN")
        archive_pins[name] = archive_pin
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            stream = os.fdopen(fd, "rb")
        except BaseException as error:
            first = Failure()
            first.remember("archive.fdopen", error)
            first.attempt("archive.fd_close", lambda: os.close(fd))
            first.raise_first()
        open_resources.append(("archive_stream", stream))
        archive = zipfile.ZipFile(stream, "r")
        open_resources.append(("archive_reader", archive))
        require(archive.comment == b"", "ARCHIVE_COMMENT")
        infos = archive.infolist()
        require(len(infos) == len(item["members"]) <= 384
                and [i.filename for i in infos] == [r["path"] for r in item["members"]],
                "ARCHIVE_MEMBER_ORDER")
        for info, row in zip(infos, item["members"]):
            checkpoint()
            member = row["path"]
            require(member not in index and info.file_size == row["bytes"] <= 4194304
                    and info.compress_type == zipfile.ZIP_STORED and info.compress_size == info.file_size
                    and info.flag_bits == 0 and info.extra == info.comment == b""
                    and not info.is_dir() and stat.S_ISREG(info.external_attr >> 16),
                    "STRICT_STORED_MEMBER")
            reader = archive.open(info, "r")
            first = Failure()
            raw = None
            try:
                raw = reader.read(row["bytes"] + 1)
                require(pin(raw) == {k: row[k] for k in ("bytes", "sha256")}, "MEMBER_BYTES_CRC_SHA")
            except BaseException as error:
                first.remember("archive.member_read", error)
            finally:
                first.attempt("archive.member_close", reader.close)
            first.raise_first()
            index[member] = (archive, info)
            expected.append(row)
        require(item["member_bytes"] == sum(r["bytes"] for r in item["members"])
                and item["empty_group"] is (not item["members"]), "GROUP_CONTENT_COUNTS")
        handles[name] = path
    require(len(index) <= 384 and len(expected) == delivery["original_files"], "ALL_ORIGINAL_COUNT")

    def fetch(name, limit):
        checkpoint()
        archive, info = index[name]
        reader, first, raw = archive.open(info, "r"), Failure(), None
        try:
            raw = reader.read(limit + 1)
            require(len(raw) <= limit, "MEMBER_REREAD_CAP")
        except BaseException as error:
            first.remember("member.reread", error)
        finally:
            first.attempt("member.close", reader.close)
        first.raise_first()
        return raw

    view = View(fetch, expected)
    static = {"RUN_FREEZE_V1.json": pin(run_raw)}
    static.update({"science_source/" + n: p for n, p in run["source_originals"].items()})
    static.update({"prerequisites/" + n: p for n, p in run["prerequisites"].items()})
    static.update({"transport/" + n: p for n, p in
                  {**run["transport_files"], **run["transport_support_files"]}.items()})
    actual_names = {"actual/science/" + n for n in run["normal_science_paths"]}
    actual_names |= {"actual/" + n for n in ("CHILD_GATE.json", "science.stdout.log", "science.stderr.log",
                                            "RUN_RECEIPT.json", "ARTIFACT_MANIFEST.json")}
    require(set(index) == set(static) | actual_names | {"PACKET.json", "PUBLIC_SOURCE.py"}
            and len(actual_names) == 158 and len(static) + 2 <= 96, "EXACT_STATIC_AND_ACTUAL_SET")
    for name, wanted in static.items():
        require(view.identity(name) == wanted, "COLLECTED_STATIC_SOURCE_PIN")
    packet_raw = view.raw("PACKET.json", 1048576)
    packet = json_bytes(packet_raw)
    require(packet["schema"] == "hepta.f64-residual32.public-source-packet.v1", "PACKET_SCHEMA")
    require([r["path"] for r in packet["files"]] == sorted(static), "PACKET_EXACT_MEMBERS")
    for row in packet["files"]:
        require(pin(row["text"].encode("utf-8")) == static[row["path"]]
                == {k: row[k] for k in ("bytes", "sha256")}, "PACKET_ORIGINAL_TEXT")
    require(view.identity("PUBLIC_SOURCE.py") == life["source_python"]
            and view.identity("PUBLIC_SOURCE.py")["bytes"] <= 262144, "PUBLIC_SOURCE_PIN")
    actual = view.subset("actual/")
    receipt, child, manifest = [actual.json(n, 524288) for n in
                               ("RUN_RECEIPT.json", "CHILD_GATE.json", "ARTIFACT_MANIFEST.json")]
    supervision = receipt["supervision"]
    require(receipt["schema"] == "hepta.f64-residual32.run-receipt.v1"
            and receipt["request_id"] == REQUEST and receipt["admission"]["run"] == pin(run_raw)
            and receipt["scientific_launch_attempted"] is True and receipt["scientific_process_created"] is True
            and receipt["complete_tree_quiescent"] is True and receipt["scientific_passed"] is True
            and receipt["passed_before_final_exit"] is True and receipt["primary"] is None
            and receipt["secondary"] == [] and receipt["secondary_unrecorded"] == 0
            and receipt["source_before"] == receipt["source_after"] == run["source_originals"]
            and receipt["transport_before"] == receipt["transport_after"] ==
                {**run["transport_files"], **run["transport_support_files"]}, "RUN_ORIGINAL_BINDINGS")
    require(supervision["passed"] is True and supervision["scientific_exit_code"] == 0
            and supervision["complete_tree_quiescent"] is True
            and supervision["scientific_timeout"] is False and supervision["leader_left_descendants"] is False
            and supervision["adopted_descendants"] == [] and supervision["error"] is None
            and 0 <= supervision["scientific_seconds"] <= 240, "FULL_TREE_ECHILD")
    require(child["schema"] == "hepta.f64-residual32.child-gate.v1"
            and child["admission"]["run"] == pin(run_raw) and child["candidate_calls_before_exec"] == 0
            and child["reference_calls_before_exec"] == 0
            and child["resources"]["rlimit_as"] == [536870912] * 2
            and child["resources"]["rlimit_fsize"] == [4194304] * 2, "CHILD_BOOTSTRAP_GATE")
    result = validate_completed(view.subset("actual/science/"), run,
                                supervision["scientific_exit_code"], supervision["scientific_leader_pid"])
    require(receipt["science_checks"] == result, "WORKER_AND_COLLECTOR_METADATA_MATCH")
    sealed(actual, receipt["files_before_receipt"], set(actual.rows) -
           {"RUN_RECEIPT.json", "ARTIFACT_MANIFEST.json"}, path_parts=True)
    require(receipt["bytes_before_receipt"] == sum(p["bytes"] for n, p in actual.rows.items()
            if n not in {"RUN_RECEIPT.json", "ARTIFACT_MANIFEST.json"}), "PRE_RECEIPT_BYTES")
    sealed(actual, manifest["files_excluding_self"], set(actual.rows) -
           {"ARTIFACT_MANIFEST.json"}, path_parts=True)
    require(manifest["schema"] == "hepta.f64-residual32.artifact-manifest.v1"
            and manifest["files_including_self"] == 158
            and manifest["bytes_including_self"] == sum(p["bytes"] for p in actual.rows.values())
            and manifest["complete_tree_quiescent"] is True and manifest["passed_before_final_exit"] is True
            and manifest["primary"] is None, "ACTUAL_INCLUSIVE_MANIFEST")
    sorted_rows = sorted(expected, key=lambda r: Path(r["path"]).parts)
    groups = grouping(sorted_rows)
    require(all(members == item["members"] and bound == item["prewrite_archive_bound_bytes"]
                for (members, bound), item in zip(groups, delivery["archives"])), "ARCHIVE_PARTITION")
    require(delivery["archive_observations"] == [
        {"name": name, "exists": True, **archive_pins[name]} for name in ARCHIVE_NAMES],
        "ALL_ARCHIVE_OBSERVATIONS")
    archive_bytes = sum(p["bytes"] for p in archive_pins.values())
    original_bytes = sum(p["bytes"] for p in view.rows.values())
    actual_bytes = sum(p["bytes"] for p in actual.rows.values())
    require(actual_bytes <= CAPS["actual_bytes"] and original_bytes - actual_bytes <= CAPS["static_bytes"],
            "ORIGINAL_INCLUSIVE_CAPS")
    platform = {n: identity(paths[n], CAPS["platform_log_reserved_bytes"])
                for n in ("platform_stdout", "platform_stderr")}
    host = {n: identity(paths[n], CAPS["host_text_bytes"]) for n in ("host_stdout", "host_stderr")}
    require(sum(p["bytes"] for p in platform.values()) <= CAPS["platform_log_reserved_bytes"]
            and sum(p["bytes"] for p in host.values()) <= CAPS["host_text_bytes"], "ACTUAL_LOG_CAPS")
    require(delivery["delivery_bytes"] == len(delivery_raw) and delivery["original_bytes"] == original_bytes
            and delivery["archive_bytes_observed"] == delivery["archive_bytes_accounted_high_water"] == archive_bytes
            and delivery["worker_bytes_including_delivery_and_reserves"] ==
                original_bytes + archive_bytes + len(delivery_raw) + 262144 + CAPS["host_text_bytes"]
            <= CAPS["worker_with_archives_bytes"]
            and delivery["collect_bytes_including_platform_log_reserve"] ==
                archive_bytes + len(delivery_raw) + CAPS["platform_log_reserved_bytes"]
            <= CAPS["collect_with_platform_logs_bytes"], "FULL_CAPACITY_EQUATIONS")
    checkpoint()
    for name, path in handles.items():
        require(identity(path, CAPS["archive_file_bytes"]) == archive_pins[name], "ARCHIVE_AFTER_EXACT")
    require(identity(paths["run"], 262144) == pin(run_raw)
            and identity(paths["delivery"], 524288) == pin(delivery_raw)
            and identity(paths["lifecycle"], 65536) == pin(life_raw), "CONTROL_AFTER_EXACT")
    return {"schema": "hepta.f64-residual32.collected-readback.v1", "retention_verified": True,
            "scientific_metadata_verified": True, "result": result, "original_files": len(index),
            "original_bytes": original_bytes, "archives": archive_pins, "run": pin(run_raw),
            "delivery": pin(delivery_raw), "lifecycle_projection": pin(life_raw),
            "platform_logs": platform, "host_logs": host, "scientific_function_calls": 0,
            "candidate_or_reader_imports": 0, "binary_deserialization": False,
            "runtime_authority_independently_authenticated": False,
            "log_roles": "platform and host arguments alias the same two original H streams",
            "final_acceptance_requires_root_review_of_raw_runtime_authority": True}


def main():
    started, expired, opened, failure, result, args = time.monotonic(), [False], [], Failure(), None, None
    def checkpoint():
        if expired[0] or time.monotonic() - started >= 110:
            expired[0] = True
            raise TimeoutError("READBACK_110_SECONDS")
    def alarm(signum, frame):
        expired[0] = True
        raise TimeoutError("READBACK_110_SECONDS")
    try:
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, 110)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
        resource.setrlimit(resource.RLIMIT_FSIZE, (524288, 524288))
        ap = argparse.ArgumentParser()
        for name in ("delivery", "delivery-sha256", "run", "run-sha256", "lifecycle", "lifecycle-sha256",
                     "platform-stdout", "platform-stderr", "host-stdout", "host-stderr", "output"):
            ap.add_argument("--" + name, required=True)
        args = ap.parse_args()
        result = inspect(args, checkpoint, opened)
    except BaseException as error:
        failure.remember("collected_readback", error)
    for label, stream in reversed(opened):
        failure.attempt(label + ".close", stream.close)
    failure.attempt("readback.final_clock", checkpoint)
    if args is not None:
        def retain():
            output = Path(args.output)
            require(output.is_absolute(), "ABSOLUTE_OUTPUT")
            value = result if failure.primary is None else {
                "schema": "hepta.f64-residual32.collected-readback.v1", "retention_verified": False,
                "scientific_function_calls": 0, **failure.record()}
            put(output.parent, output.name, value, 524288)
        failure.attempt("readback.retention", retain)
    failure.attempt("readback.post_retention_clock", checkpoint)
    failure.attempt("readback.disarm", lambda: signal.setitimer(signal.ITIMER_REAL, 0))
    failure.attempt("readback.post_disarm_clock", checkpoint)
    failure.raise_first()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
