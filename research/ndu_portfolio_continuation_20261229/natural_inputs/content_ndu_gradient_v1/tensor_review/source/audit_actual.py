"""Single read-only evidence audit, with explicit resource and source identities."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
from audit_common import Audit, identity
from audit_json import inspect_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    args = parser.parse_args()
    a = Audit(args.root, args.output)
    started = time.monotonic()
    try:
        affinity = sorted(os.sched_getaffinity(0))
        limits = resource.getrlimit(resource.RLIMIT_AS)
        a.check("audit_resource_precondition", len(affinity) == 1 and limits == (16*1024**3,)*2)
        directory = Path(__file__).resolve().parent
        raw = (directory/"SOURCE_FREEZE_V1.json").read_bytes()
        a.check("audit_source_freeze_identity", hashlib.sha256(raw).hexdigest() == args.source_freeze_sha256)
        declared = json.loads(raw)["files"]
        source_before = {r["path"]: identity(directory/r["path"]) for r in declared}
        a.check("audit_source_files", source_before ==
                {r["path"]: dict(bytes=r["bytes"],sha256=r["sha256"]) for r in declared})
        a.report["audit_resources"] = dict(affinity=affinity, per_process_rlimit_as=list(limits),
            fixed_external_deadline_seconds=60, aggregate_memory_enforcement="external receipt required")
        q = inspect_json(a)
        from audit_tensors import inspect_tensors
        inspect_tensors(a, q)
        a.check("audit_sources_unchanged", source_before ==
                {r["path"]: identity(directory/r["path"]) for r in declared})
        a.report["audit_source_identities"] = source_before
        a.report["audit_source_freeze_sha256"] = args.source_freeze_sha256
        a.finish()
    except BaseException as error:
        a.report.update(status="FAILED", passed=False, error_type=type(error).__name__,
                        error=str(error), traceback=traceback.format_exc(), checks=len(a.records))
    finally:
        a.report["audit_wall_seconds"] = time.monotonic()-started
        receipt = a.write()
        print(json.dumps(dict(output=str(a.output/"REVIEW.json"), passed=a.report["passed"], **receipt)))
    return 0 if a.report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
