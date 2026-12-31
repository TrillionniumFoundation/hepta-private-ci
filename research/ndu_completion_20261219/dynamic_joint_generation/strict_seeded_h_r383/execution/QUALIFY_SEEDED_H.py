"""Fixed seeded-H successor qualification; retained baselines are never rerun."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from fractions import Fraction as Q

ROOT = Path(__file__).resolve().parent
PINS = {
    "dyadic_interval.py": (4622, "bd8c4364d8d93e30180b8a9a65cc5d9f9daf4efc3d191b250851b10cbdffb706"),
    "strict_h.py": (11467, "ccedf731f9b60505d5938231c158d269dd93218197cc7a09096c875ae5a98add"),
    "seeded_h.py": (6959, "550a73087d64190bdabc638fd4d2104aaceefae058dec3c65302ce50f18d83ed"),
    "INPUTS.json": (38934, "ad40249f0ae29e3040bdfccaee483ec7e0c3c2b4e09148b2b78d5f610e3f97e0"),
}
checks = 0


def need(value, label):
    global checks
    checks += 1
    if not value:
        raise ValueError(label)


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1, "regular single-link source")
        need(0 <= first.st_size <= cap, "bounded source")
        raw = b""
        while len(raw) <= cap:
            part = os.read(fd, min(65536, cap + 1 - len(raw)))
            if not part:
                break
            raw += part
        last = os.fstat(fd)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(identity(first) == identity(last) and len(raw) == first.st_size, "unchanged full source")
        return raw
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            if primary is None:
                raise
            primary.add_note("close after primary: " + type(exc).__name__)


def sources():
    result = {}
    for name, expected in PINS.items():
        raw = read_regular(ROOT / name, 65536)
        need(pin(raw) == expected, "fixed source " + name)
        result[name] = list(expected)
    result[Path(__file__).name] = list(pin(read_regular(Path(__file__), 65536)))
    return result


def frac(pair):
    q = Q(*map(int, pair))
    need([str(q.numerator), str(q.denominator)] == pair, "canonical input fraction")
    return q


def encode(value):
    def exact(x):
        if type(x) is Q:
            return [str(x.numerator), str(x.denominator)]
        raise TypeError("unsupported output object")
    return (json.dumps(value, default=exact, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def main():
    report = {"schema": "strict-seeded-H-fixed36-qualification-v1", "status": "STARTED",
              "cases_started": 0, "cases_completed": 0, "accepted": 0, "rejected": 0,
              "rows": [], "primary_error": None, "integrity_error": None,
              "old_inverse_calls_reexecuted": 0, "risk_sqrt_or_isqrt_calls": 0,
              "new_model_calls": 0, "provider_calls": 0}
    try:
        report["source_before"] = sources()
        inputs = json.loads(read_regular(ROOT / "INPUTS.json", 65536))
        need(inputs["schema"] == "seeded-H-fixed-qualification-inputs-v1", "fixed input schema")
        need(inputs["counts"] == {"total": 36, "accepted": 24, "rejected": 12,
                                 "paired_to_saved_old_inverse": 22, "additional_explicit_domain": 2},
             "fixed input counts")
        need(len(inputs["cases"]) == 36 and len({x["id"] for x in inputs["cases"]}) == 36,
             "complete unique menu")
        report["input_sources"] = inputs["old_sources"]
        sys.path.insert(0, str(ROOT))
        from seeded_h import inverse_seeded
        from dyadic_interval import IntervalFailure
        for case in inputs["cases"]:
            row = {"id": case["id"], "input": case, "status": "STARTED", "journal": {}}
            report["rows"].append(row)
            report["cases_started"] += 1
            lo, hi = map(frac, case["rhs"])
            if case.get("rhs_kind") == "float":
                lo = -1.0
            try:
                result = inverse_seeded(lo, hi, case["target"], case["anchor_word"],
                                        case["q"], row["journal"])
            except IntervalFailure as error:
                row.update(status="REJECTED", error_type=type(error).__name__, error=str(error))
                need(case["expect"] == "REJECTED" and str(error) == case["error"], "exact expected rejection")
                need(row["journal"]["status"] == "FAILED", "failed prefix retained")
                report["rejected"] += 1
            else:
                row.update(status="ENCLOSED", result=result)
                need(case["expect"] == "ENCLOSED", "expected enclosure")
                low, high = result["bracket"]
                need(-4 <= low <= high <= 0, "negative-domain bracket")
                need(high-low == result["width"] <= Q(1, 1 << case["q"]), "required output width")
                need(result["target"] == case["target"] and result["rhs"] == (lo, hi), "same target/RHS")
                need(result["maximum_anchor_midpoint_calls"] == 2 + (case["q"]+11)//8,
                     "proven finite call bound")
                need(result["anchor_midpoint_calls"] <= result["maximum_anchor_midpoint_calls"],
                     "actual call bound")
                need(result["anchor_midpoint_calls"] == len(result["steps"]) ==
                     row["journal"]["h_anchor_calls_started"] == row["journal"]["h_anchor_calls_completed"],
                     "complete step/call counts")
                need(result["risk_evaluations"] == result["model_calls"] == 0, "no model/risk")
                need(result["work"]["h_calls"] == len(result["steps"]) +
                     result["domain"]["additional_h_calls"], "all strict H calls")
                if "require_domain_method" in case:
                    need(result["domain"]["method"] == case["require_domain_method"], "explicit domain branch")
                if "saved_baseline" in case:
                    old = case["saved_baseline"]
                    old_low, old_high = map(frac, old["bracket"])
                    need(max(low, old_low) <= min(high, old_high), "overlap with previously saved strict root band")
                    row["comparison"] = {"saved_old_H_calls": old["h_calls"],
                        "new_H_calls": result["work"]["h_calls"],
                        "saved_old_grid_operations": old["grid_operations"],
                        "new_grid_operations": result["work"]["operations"],
                        "saved_old_width": frac(old["width"]), "new_width": high-low,
                        "root_bands_intersect": True,
                        "entire_intervals_need_not_equal": True}
                report["accepted"] += 1
            report["cases_completed"] += 1
        need(report["cases_completed"] == 36 and report["accepted"] == 24 and report["rejected"] == 12,
             "whole fixed menu complete")
        paired = [x["comparison"] for x in report["rows"] if "comparison" in x]
        need(len(paired) == 22, "complete paired actual menu")
        report["paired_comparison"] = {"cases": len(paired),
            "saved_old_H_calls": sum(x["saved_old_H_calls"] for x in paired),
            "new_H_calls": sum(x["new_H_calls"] for x in paired),
            "saved_old_grid_operations": sum(x["saved_old_grid_operations"] for x in paired),
            "new_grid_operations": sum(x["new_grid_operations"] for x in paired),
            "host_walltime_speedup_claim": False,
            "H_grid_counters_do_not_count_every_Python_fraction_operation": True}
        report["all_recorded_new_H_calls_including_rejections"] = sum(
            x["journal"].get("work", {}).get("h_calls", 0) for x in report["rows"])
        report["status"] = "QUALIFIED_SEEDED_H_36"
    except BaseException as error:
        report["status"] = "FAILED"
        report["primary_error"] = {"type": type(error).__name__, "message": str(error)[:2048]}
    finally:
        try:
            report["source_after"] = sources()
            need(report.get("source_before") == report["source_after"], "complete source unchanged")
        except BaseException as error:
            report["status"] = "FAILED"
            report["integrity_error"] = {"type": type(error).__name__, "message": str(error)[:2048]}
    report["predicate_checks"] = checks
    raw = encode(report)
    if len(raw) > 4 << 20:
        raise ValueError("full output exceeds frozen 4 MiB cap")
    written = sys.stdout.buffer.write(raw)
    if written != len(raw):
        raise OSError("short full report write")
    sys.stdout.buffer.flush()
    return 0 if report["status"] == "QUALIFIED_SEEDED_H_36" else 1


if __name__ == "__main__":
    raise SystemExit(main())
