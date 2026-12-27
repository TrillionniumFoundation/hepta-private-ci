"""Compare new unit reports to all old prefix audits, and terminal/group reports at anchors."""
from hashlib import sha256
import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time

from prepare import prepare, modules
from prefix_oracle import SOURCE, COST, digest, check, load_costs

FROZEN = "50ba7d7b0bbacc7e0d1d88bab39ce85a77ebb734427ba82b07f6d2c3d1495625"


def replay(new, refs, cls, records, reference):
    check(reference["source"] == SOURCE and reference["costs"] == COST, "reference inputs")
    baseline = reference["rows"]
    check(len(baseline) == len(records)+1 and digest([r[:3] for r in baseline]) == FROZEN,
          "reference prefix outputs")
    book = cls(refs, new, new, {}, {})
    durations = []
    anchors = []
    checks = []
    for i, (n,expected,complete,old_ns) in enumerate(baseline):
        check(n == i, "prefix order")
        row = records[i-1] if i else None
        t = time.process_time_ns()
        if row:
            # Dry replay only. Production appends via retain() after full projection persistence.
            book._append(row,None)
        u = row["unit"] if row else None
        actual = book.unit_report(u) if u else {k:book.unit_report(k) for k in refs["ledger_schema"].UNITS}
        durations.append(time.process_time_ns()-t)
        check(digest(actual) == expected, f"unit prefix {i}")
        if row:
            check(row in book, "phase membership")
        report = None
        if complete:
            t = time.process_time_ns()
            report = digest(book.full_report())
            anchors.append(time.process_time_ns()-t)
            check(report == complete, f"anchor {i}")
        checks.append([i,digest(actual),report])
    check(list(book)==records and digest(checks)==FROZEN, "reconstruction")
    def stats(xs):
        return {"total_cpu_ns":sum(xs),"median_cpu_ns":statistics.median(xs),
                "last_256_median_cpu_ns":statistics.median(xs[-256:])}
    return dict(prefixes=len(baseline),anchors=len(anchors),full_anchor_cpu_ns=sum(anchors),
                prefix_digest=digest(checks),original=stats([r[3] for r in baseline]),
                append_and_active_report=stats(durations),oracle_workers=reference["workers"],
                original_elapsed_ns=reference["wall_ns"],ordered_rows_equal=True,
                terminal_report_sha256=checks[-1][2],unit_mismatches=0)


def coverage(path):
    # A third traversal with path-based lstat, never open any regular file.
    dirs, files, size = 0,0,0
    def fail(exc):
        raise exc
    for directory, sub, names in os.walk(path, onerror=fail):
        dirs += len(sub)
        for name in names:
            size += (Path(directory)/name).lstat().st_size
        files += len(names)
    return dirs, files, size


def scan(path, old, new):
    counts = coverage(path)
    values = [[],[]]
    for step in range(6):
        for i in (step%2,1-step%2):
            t = time.process_time_ns()
            actual = (old,new)[i].retained(path)
            values[i].append(time.process_time_ns()-t)
            check(actual==counts[2], "different logical bytes")
    check(coverage(path)==counts, "directory population changed")
    return dict(nested_directories=counts[0],regular_files=counts[1],logical_bytes=counts[2],
                old_cpu_ns=values[0],candidate_cpu_ns=values[1],
                median_ratio=statistics.median(values[0])/statistics.median(values[1]))


def run(archive,costs,reference):
    with tempfile.TemporaryDirectory() as tmp:
        old,new,hashes = prepare(archive,Path(tmp).resolve())
        refs,cls,orig,candidate = modules(old,new)
        rows = load_costs(costs)
        r = replay(new,refs,cls,rows,json.loads(reference.read_bytes()))
        scans = {key:scan(costs.parent/"units"/key,orig,candidate)
                 for key in ("a0.s0","a5.s3")}
        return dict(archive_sha256=SOURCE,ledger_sha256=COST,python_sha256=digest(hashes),
                    python=sys.version.split()[0],prefix=r,scans=scans,model_calls=0,
                    formal_run=False)


if __name__=="__main__":
    out = run(*map(Path,sys.argv[1:4]))
    with Path(sys.argv[4]).open("x") as f:
        json.dump(out,f,sort_keys=True,indent=2)
        f.write("\n")
    print(out["prefix"]["prefixes"],out["prefix"]["anchors"])
