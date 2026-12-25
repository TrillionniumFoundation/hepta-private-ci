"""Bounded byte-only assembly of the reviewed successor; no scientific import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import types

SOURCE = Path("/home/qian-qi/.cache/ndu-usps-train-external-candidate-source-282018167c22-v1/assembly_review_v1")
RUNTIME = Path("/home/qian-qi/.cache/ndu-usps-train-external-evaluation-runtime-282018167c22-v1")
OLD = Path("/home/qian-qi/.cache/ndu-e96-robust-first-feasible-runtime-282018167c22-v2/frozen_v1")
HELPER = OLD / "source/e96_qual_owner_io.py"
HELPER_PIN = dict(bytes=5778, sha256="656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3")


def need(value, name):
    if not value:
        raise ValueError(name)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--map-sha256", required=True)
    a = parser.parse_args()
    wall, cpu = time.monotonic(), time.process_time_ns()
    output, frozen, plan_path = RUNTIME/"assembly_v1", RUNTIME/"frozen_v1", RUNTIME/"SOURCE_PLAN.json"
    record = dict(schema="ndu.external-fixed-three.byte-assembly.v1", passed=False,
        first_error=None, cleanup_failures=[], source_AST_calls=0, scientific_imports=0,
        model_calls=0, old_artifacts_modified=False, source_freeze_created_here=False)
    book = helper = None
    writes, total_written, made, source_files = [], 0, False, {}

    def checkpoint(final=False):
        if time.monotonic()-wall >= (55 if final else 45):
            raise TimeoutError("fixed_byte_assembly_deadline")

    def write(path, raw, final=False):
        nonlocal total_written
        checkpoint(final)
        need(type(raw) is bytes and len(raw) <= 4 << 20
             and total_written+len(raw) <= 8 << 20, "bounded_assembly_write_reservation")
        need(path.is_absolute() and path.parent.resolve(strict=True) == path.parent,
             "ordinary_assembly_write_parent")
        row = dict(path=str(path), requested_bytes=len(raw), written_bytes=0,
                   complete=False, close_attempted=False, close_returned=False)
        writes.append(row)
        fd = primary = None
        try:
            fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC, 0o600)
            while row["written_bytes"] < len(raw):
                checkpoint(final)
                count = os.write(fd, raw[row["written_bytes"]:row["written_bytes"]+(1 << 20)])
                row["written_bytes"] += count
                total_written += count
                need(count > 0, "whole_assembly_write")
            os.fsync(fd)
            row["complete"] = True
        except BaseException as error:
            primary = error
            row["failure"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            if fd is not None:
                closing, fd = fd, None
                row["close_attempted"] = True
                try:
                    os.close(closing)
                    row["close_returned"] = True
                except BaseException as error:
                    row["complete"] = False
                    record["cleanup_failures"].append(dict(path=str(path),
                        type=type(error).__name__, message=str(error)))
                    if primary is None:
                        raise
        return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1, "isolated_byte_assembly")
        need(not output.exists() and not output.is_symlink()
             and not frozen.exists() and not frozen.is_symlink()
             and not plan_path.exists() and not plan_path.is_symlink(), "create_only_assembly_locations")
        output.mkdir(parents=True, exist_ok=False)
        made = True
        need(output.resolve(strict=True) == output and RUNTIME.resolve(strict=True) == RUNTIME,
             "canonical_new_owned_assembly")
        with HELPER.open("rb") as stream:
            raw = stream.read(HELPER_PIN["bytes"]+1)
        need(len(raw) == HELPER_PIN["bytes"] and hashlib.sha256(raw).hexdigest() == HELPER_PIN["sha256"],
             "fixed_byte_helper_before_import")
        helper = types.ModuleType("fixed_successor_byte_io")
        helper.__file__ = str(HELPER)
        exec(compile(raw, str(HELPER), "exec"), helper.__dict__)
        book = helper.Book(checkpoint)
        book.byte_cap, book.call_cap = 32 << 20, 768
        spec, map_pin = book.json(SOURCE/"MATERIALIZATION_MAP.json", None, 1 << 20)
        need(map_pin["sha256"] == a.map_sha256
             and spec["schema"] == "ndu.external-fixed-three.materialization.v1"
             and spec["runtime_root"] == str(RUNTIME)
             and spec["pre_metadata_files"] == len(spec["files"]) == 153
             and spec["post_metadata_files"] == 155, "fixed_complete_successor_materialization")
        need(spec["actual_external_input_binding_complete"] is True
             and type(spec["files"]["EVALUATION_INPUTS.actual.json"]["bytes"]) is int
             and 0 < spec["files"]["EVALUATION_INPUTS.actual.json"]["bytes"] <= 65536,
             "actual_closed_external_index_and_cohort_binding_before_assembly")
        record["map"] = map_pin
        need(set(spec["control_files"]) == {"assemble_external.py"}
             and Path(__file__).resolve(strict=True) == SOURCE/"assemble_external.py",
             "this_exact_byte_entry")
        for name, pin in spec["control_files"].items():
            book.read(SOURCE/name, pin)
        old, old_pin = book.json(OLD/"SOURCE_FREEZE.json", spec["old_freeze"])
        need(old["schema"] == "hepta.root-law-bias.freeze.v1"
             and old["locations"]["frozen_root"] == str(OLD), "original_complete_freeze_identity")
        frozen.mkdir(exist_ok=False)
        bodies = {}
        for name, pin in sorted(spec["files"].items()):
            checkpoint()
            relative = Path(name)
            need(not relative.is_absolute() and ".." not in relative.parts
                 and str(relative) == name and name not in ("SOURCE_FREEZE.json", "execution/RUNTIME_EXTRA.json"),
                 "ordinary_pre_metadata_member")
            path = Path(pin["path"])
            if path.is_relative_to(OLD):
                need(path == OLD/relative and old["files"][name] == {k:pin[k] for k in ("bytes","sha256")},
                     "unchanged_retained_source_member")
            raw, identity = book.read(path, pin, 1 << 20, True)
            target = frozen/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            need(write(target, raw) == identity, "byte_exact_materialization")
            source_files[name] = identity
            if name in ("WORK_PLAN.proposed.json", "LOCATIONS.proposed.json"):
                bodies[name] = helper.strict(raw)
        for name, pin in sorted(spec["files"].items()):
            book.read(Path(pin["path"]), pin)
            book.read(frozen/name, source_files[name])
        book.read(OLD/"SOURCE_FREEZE.json", old_pin)
        book.read(HELPER, HELPER_PIN)
        book.read(SOURCE/"MATERIALIZATION_MAP.json", map_pin)
        for name, pin in spec["control_files"].items():
            book.read(SOURCE/name, pin)
        actual = helper.inventory(frozen, checkpoint, 8 << 20, 153)
        need(actual["file_count"] == 153 and actual["files"] == {n:p["bytes"] for n,p in source_files.items()},
             "whole_153_member_tree_after_readback")
        science, locations = bodies["WORK_PLAN.proposed.json"], bodies["LOCATIONS.proposed.json"]
        limits = dict(science["limits_proposed"], leader_wait_seconds=5,
                      adopted_wait_seconds=5, prelaunch_seconds=30)
        need(locations["frozen_root"] == str(frozen) and limits == spec["science_limits"],
             "same_owned_locations_and_unchanged_science_caps")
        source_plan = dict(schema="hepta.root-law-bias.source-plan.v1", files=source_files,
            locations=locations, plan=dict(science=science), limits=dict(science=limits),
            expected_post_metadata_files=155, byte_assembly_origin=dict(map=map_pin,
                entry=spec["control_files"]["assemble_external.py"]))
        raw = encoded(source_plan)
        need(len(raw) <= 1 << 20, "bounded_complete_source_plan")
        plan_pin = write(plan_path, raw)
        book.read(plan_path, plan_pin)
        checkpoint()
        need("torch" not in sys.modules and "numpy" not in sys.modules,
             "byte_only_no_scientific_import")
        record.update(passed=True, source_files=source_files, source_plan=plan_pin,
            complete_source_readback=True, before_after_source_equal=True,
            pre_metadata_inventory=actual, old_freeze=old_pin)
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error),
                                    traceback=traceback.format_exc())
    finally:
        record.update(read_IO=None if book is None else book.report(),
            source_write_IO=[dict(v) for v in writes],
            written_bytes_before_result=total_written,
            wall_before_result_seconds=time.monotonic()-wall,
            cpu_before_result_ns=time.process_time_ns()-cpu,
            evidence_scope="Read/write ledger snapshot before RESULT and MANIFEST; final stdout reports all writes.")
        if made:
            try:
                result_pin = write(output/"RESULT.json", encoded(record), True)
                manifest_pin = write(output/"MANIFEST.json", encoded({"RESULT.json":result_pin}), True)
                for name, pin in (("RESULT.json", result_pin), ("MANIFEST.json", manifest_pin)):
                    with (output/name).open("rb") as stream:
                        raw = stream.read(pin["bytes"]+1)
                    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
                         "complete_assembly_artifact_readback")
                need(set(p.name for p in output.iterdir()) == {"RESULT.json","MANIFEST.json"}
                     and result_pin["bytes"]+manifest_pin["bytes"] <= 4 << 20,
                     "complete_final_assembly_inventory")
                checkpoint(True)
            except BaseException as error:
                record["passed"] = False
                record["cleanup_failures"].append(dict(type=type(error).__name__, message=str(error)))
        print(json.dumps(dict(passed=record["passed"], files=len(source_files),
            source_plan=record.get("source_plan"), actual_written_bytes=total_written,
            write_attempts=len(writes), first_error=record["first_error"],
            cleanup_failures=record["cleanup_failures"]), sort_keys=True), flush=True)
        checkpoint(True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
