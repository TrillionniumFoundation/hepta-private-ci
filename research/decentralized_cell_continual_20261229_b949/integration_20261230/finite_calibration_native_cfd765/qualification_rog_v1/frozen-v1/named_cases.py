"""Exact nextest result validation derived from reviewed blob 65518d29.

The only grammar addition admits the original ROG numbered PASS records,
requiring every ordinal in sequence and a single consistent presentation.
"""

from fractions import Fraction
import hashlib
import re

def named_cases(output, record, binary, expected):
    """Admit exact runner lines bound to this command's retained raw log.

    First-attempt SLOW progress is not a retry. Its exact case, ordering,
    increasing positive thresholds and Summary count must agree. Failed,
    retried or flaky results remain in the raw log and are never admitted.
    """
    try:
        name = record["log_file"]
        if not isinstance(name, str) or re.fullmatch(r"[0-9a-z-]+\.json\.[0-9a-f]{32}\.log", name) is None:
            raise ValueError("unrecognized invocation-owned log name")
        with (output / name).open("rb") as stream:
            raw = stream.read(64 * 1024 * 1024 + 1)
        if (len(raw) > 64 * 1024 * 1024 or type(record.get("log_bytes")) is not int
                or len(raw) != record["log_bytes"]
                or hashlib.sha256(raw).hexdigest() != record.get("log_sha256")):
            raise ValueError("raw log differs from the execution receipt")
        lines = re.sub(r"\x1b\[[0-9;]*m", "", raw.decode("utf-8")).splitlines()
        runs = [i for i, line in enumerate(lines) if re.match(r"\s*Nextest run ID\b", line)]
        starts = [i for i, line in enumerate(lines) if re.match(r"\s*Starting\b", line)]
        summaries = [i for i, line in enumerate(lines) if re.match(r"\s*Summary\b", line)]
        if len(runs) != 1 or len(starts) != 1 or len(summaries) != 1 or not runs[0] < starts[0] < summaries[0]:
            raise ValueError("one complete fixed-count local nextest run is required")
        if (re.fullmatch(r"\s*Nextest run ID [0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12} with nextest profile: local", lines[runs[0]]) is None
                or re.fullmatch(rf"\s*Starting {len(expected)} tests across 1 binary(?: \(\d+ tests? skipped\))?", lines[starts[0]]) is None):
            raise ValueError("local profile, count or single binary differs")
        seconds = r"\d+(?:\.\d+)?"
        duration = rf"\[\s*{seconds}s\]"
        summary = re.fullmatch(
            rf"\s*Summary {duration} {len(expected)} tests run: {len(expected)} passed"
            r"(?: \(([1-9]\d*) slow\))?, \d+ skipped",
            lines[summaries[0]],
        )
        if summary is None:
            raise ValueError("component summary contains failures, retries or different counts")
        slow_count = int(summary[1]) if summary[1] else 0
        if slow_count > len(expected):
            raise ValueError("slow count exceeds the actual passing case count")
        matched = []
        indexed_mode = None
        slow_thresholds = {}
        slow_progress_events = 0
        for index, line in enumerate(lines):
            slow = re.fullmatch(rf"\s*TRY 1 SLOW \[>\s*({seconds})s\] (\S+) (\S+)", line)
            row = re.fullmatch(rf"\s*PASS \[\s*({seconds})s\] (?:\(\s*\d+/\d+\)\s+)?(\S+) (\S+)", line)
            if slow:
                elapsed = Fraction(slow[1])
                if (not starts[0] < index < summaries[0] or slow[2] != binary
                        or slow[3] not in expected or slow[3] in matched
                        or elapsed <= slow_thresholds.get(slow[3], Fraction(0))):
                    raise ValueError("first-attempt slow progress differs from its pending exact case")
                slow_thresholds[slow[3]] = elapsed
                slow_progress_events += 1
            elif row:
                ordinal = re.fullmatch(rf"\s*PASS \[\s*{seconds}s\] \(\s*(\d+)/(\d+)\)\s+\S+ \S+", line)
                indexed = ordinal is not None
                if indexed_mode is None:
                    indexed_mode = indexed
                if (indexed != indexed_mode or (ordinal and
                        (int(ordinal[1]) != len(matched) + 1 or int(ordinal[2]) != len(expected)))):
                    raise ValueError("indexed runner results are mixed, repeated or out of sequence")
                if (not starts[0] < index < summaries[0] or row[2] != binary
                        or row[3] not in expected or row[3] in matched
                        or Fraction(row[1]) < slow_thresholds.get(row[3], Fraction(0))):
                    raise ValueError("PASS result differs from its exact original case or progress")
                matched.append(row[3])
            elif re.match(r"\s*(?:PASS|SLOW|FAIL|TRY|FLAKY|RETRY|TIMEOUT|EXECFAIL|LEAK|SKIP)\b", line):
                raise ValueError("non-success or unrecognized runner result retained")
        if slow_count != len(slow_thresholds):
            raise ValueError("Summary slow count differs from actual first-attempt slow cases")
        return {"passed": len(matched) == len(expected) and set(matched) == set(expected),
                "expected_binary": binary, "expected": list(expected), "observed": matched,
                "log_file": name, "log_bytes": len(raw), "log_sha256": record["log_sha256"],
                "run": lines[runs[0]], "summary": lines[summaries[0]],
                "slow_count": slow_count, "slow_progress_events": slow_progress_events,
                "slow_cases": sorted(slow_thresholds)}
    except (OSError, ValueError, KeyError, UnicodeError) as error:
        return {"passed": False, "reason": str(error)}

