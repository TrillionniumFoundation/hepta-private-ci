"""One fresh fixed qualification; execution requires a separately reviewed RUN."""
import argparse
import sys
from pathlib import Path

from .q_admission import modules, require_resources, resources, source_readback
from .q_clock import Clock
from .q_contract import CASE_IDS, NORMAL_FILES, TOTAL_BYTES
from .q_failure import Failure
from .q_io import Originals, identity

def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args()

def main():
    args = arguments()
    failure, clock = Failure(), Clock()
    originals = source_before = resource_before = result = None
    source_after = resource_after = loaded_after = None
    try:
        clock.install()
        root = Path(args.source_root).resolve(strict=True)
        manifest = Path(args.source_manifest).resolve(strict=True)
        output = Path(args.output).resolve(strict=False)
        if (manifest != root / "SOURCE_FREEZE_V1.json" or output.is_relative_to(root)
                or not str(root).isascii() or len(str(root)) > 256
                or not str(output).isascii() or len(str(output)) > 256
                or len(args.source_sha256) != 64
                or any(ch not in "0123456789abcdef" for ch in args.source_sha256)):
            raise ValueError("fixed source/output path admission")
        originals = Originals(output, failure, clock)
        resource_before = resources()
        originals.write("RESOURCE_BEFORE.json", resource_before)
        require_resources(resource_before)
        source_before = source_readback(root, manifest, args.source_sha256, failure, clock)
        originals.write("SOURCE_BEFORE.json", source_before)
        initial_modules = modules(root, source_before, failure, clock)
        originals.write("ADMISSION.json", {
            "schema": "floor35.admission.v1", "passed": True,
            "source_manifest": source_before["manifest"], "modules": initial_modules,
            "candidate_count": 35, "science_execution_authorized_by_this_artifact": False,
        })
        from .q_run import collect
        result = collect(root, source_before, originals, failure, clock)
        clock.check()
    except BaseException as error:
        failure.remember("qualification", error)
    finally:
        failure.attempt("start-final-retention", clock.start_cleanup)

    def retain_source_after():
        nonlocal source_after, loaded_after
        if originals is None:
            return
        source_after = source_readback(root, manifest, args.source_sha256, failure, clock)
        if "SOURCE_AFTER.json" not in originals.sizes:
            originals.write("SOURCE_AFTER.json", source_after)
        if source_before != source_after:
            raise AssertionError("source before/after differs")
        loaded_after = modules(root, source_after, failure, clock)

    def retain_resource_after():
        nonlocal resource_after
        if originals is None:
            return
        resource_after = resources()
        if "RESOURCE_AFTER.json" not in originals.sizes:
            originals.write("RESOURCE_AFTER.json", resource_after)
        require_resources(resource_after)
        if resource_after != resource_before:
            raise AssertionError("resource contract changed")

    failure.attempt("source-after", retain_source_after)
    failure.attempt("resource-after", retain_resource_after)

    def complete_qualification():
        if result is None or failure.primary is not None:
            raise AssertionError("qualification has no complete accepted result")
        if result["independent"]["passed"] is not True:
            raise AssertionError("independent result not passed")
        records = originals.inventory()
        expected = tuple(name for name in NORMAL_FILES if name not in
                         ("QUALIFICATION.json", "ENTRY_RECEIPT.json"))
        if tuple(row["path"] for row in records) != expected or len(records) != 242:
            raise AssertionError("complete pre-receipt originals")
        clock.final_check()
        originals.write("QUALIFICATION.json", {
            "schema": "floor35.qualification.v1", "passed": True,
            "case_ids": CASE_IDS, "candidate_count": 35, "direct": 28, "adapter": 7,
            "returned": 12, "refused": 23, "independent_records": 35,
            "observed_entries": result["observed_entries"],
            "candidate_work": result["independent"]["candidate_work"],
            "candidate_seal": result["candidate_seal"],
            "checker_summary": identity(originals.read("CHECKER_SUMMARY.json")),
            "source_before": identity(originals.read("SOURCE_BEFORE.json")),
            "source_after": identity(originals.read("SOURCE_AFTER.json")),
            "resource_before": identity(originals.read("RESOURCE_BEFORE.json")),
            "resource_after": identity(originals.read("RESOURCE_AFTER.json")),
            "normal_files": 244, "maximum_files": 246, "maximum_original_bytes": TOTAL_BYTES,
            "phase": clock.record(), "physical_calibration": None, "full_host_cost": None,
            "execution_authority": "DENY_ALL",
            "acceptance_requires_authoritative_exit_zero_and_complete_retention": True,
        })

    if failure.primary is None:
        failure.attempt("qualification-completion", complete_qualification)

    def entry_receipt():
        if originals is None or "ENTRY_RECEIPT.json" in originals.sizes:
            return
        originals.write("ENTRY_RECEIPT.json", {
            "schema": "floor35.entry-receipt.v1", "passed": failure.primary is None,
            "failure": failure.record(), "phase": clock.record(),
            "source_bound_modules": loaded_after, "candidate_retried": False,
            "observed_entries": None if result is None else result["observed_entries"],
            "source_manifest": None if source_before is None else source_before["manifest"],
            "aggregate_cgroup_verified": False, "execution_authority": "DENY_ALL",
            "receipt_is_not_authoritative_process_exit": True,
        })

    failure.attempt("entry-receipt", entry_receipt)

    def final_inventory():
        rows = originals.inventory()
        if tuple(row["path"] for row in rows) != NORMAL_FILES or len(rows) != 244:
            raise AssertionError("complete final scientific originals")
        if sum(row["bytes"] for row in rows) > TOTAL_BYTES:
            raise AssertionError("final original capacity")

    if failure.primary is None:
        failure.attempt("final-originals", final_inventory)
        failure.attempt("final-deadline-before-output", clock.final_check)
        if failure.primary is None:
            failure.attempt("final-output", lambda: print(
                "FLOOR35 QUALIFICATION PASSED; authoritative exit and retention still required", flush=True))
        failure.attempt("final-deadline-after-flush", clock.final_check)
    failure.attempt("disarm", clock.disarm)
    if failure.primary is None:
        failure.attempt("final-elapsed", clock.final_check)

    def diagnostic(name, value):
        if originals is not None and name not in originals.sizes:
            originals.write(name, value)

    if failure.primary is not None:
        failure.attempt("failure-original", lambda: diagnostic("FAILURE.json", {
            "schema": "floor35.failure.v1", "passed": False,
            "failure": failure.record(), "phase": clock.record(),
            "partial_originals_not_deleted": True, "candidate_retried": False,
        }))
        failure.attempt("retention-errors-original", lambda: diagnostic(
            "RETENTION_ERRORS.json", failure.record()))
    failure.raise_first()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
