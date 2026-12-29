"""Original-byte collection for the registered source-derived feedback-gain controls."""
import json
import re
import xml.etree.ElementTree as ET

CALL = "HEPTA_FEEDBACK_GAIN_CALL_V1 "
SUMMARY = "HEPTA_FEEDBACK_GAIN_CONTROL_V1 "
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate JSON field")
        result[name] = value
    return result


def collect_originals(command, directory, support):
    records, summaries, errors, streams = [], [], [], {}
    for name in ("stdout", "stderr"):
        binding = command.get(name)
        if binding is None:
            errors.append({"stream": name, "error": "unbound original stream"})
            continue
        raw = support.checked_file(directory / (name + ".log"), binding)
        text = raw.decode("utf-8")
        streams[name] = text
        for number, original in enumerate(text.splitlines(), 1):
            line = ANSI.sub("", original).lstrip()
            for marker, destination in ((CALL, records), (SUMMARY, summaries)):
                if not line.startswith(marker):
                    continue
                location = {"stream": name, "line_number": number}
                try:
                    destination.append({"original": json.loads(line[len(marker):], object_pairs_hook=unique),
                                        "capture": location})
                except BaseException as error:
                    errors.append({**location, "error": repr(error)})
    result = {"calls": records, "summaries": summaries, "parse_errors": errors,
              "missing_or_incomplete_calls_are_unknown": True}
    support.write_json_new(directory / "ACTUAL_MARKERS.json", result)
    return result, streams


def verify_calls(markers, protocol):
    if markers["parse_errors"]:
        raise ValueError("native marker parse incomplete")
    methods = ("decode", "derive", "profile", "check")
    if tuple(protocol["methods"]) != methods:
        raise ValueError("registered method set differs")
    expected = {row["control"]: row for row in protocol["controls"]}
    observed_ids = {item["original"].get("control")
                    for item in markers["calls"] + markers["summaries"]}
    if observed_ids != set(expected):
        raise ValueError("native control identity set differs")
    fields = ("entered", "returned", "accepted", "refused")
    totals = {kind: dict.fromkeys(fields, 0) for kind in methods}
    results = []
    for control, specification in expected.items():
        calls = [item["original"] for item in markers["calls"]
                 if item["original"].get("control") == control]
        summaries = [item["original"] for item in markers["summaries"]
                     if item["original"].get("control") == control]
        count = 2 * sum(specification[kind]["entered"] for kind in methods)
        if len(calls) != count or len(summaries) != 1:
            raise ValueError("native attempt missing, repeated or incomplete: " + control)
        observed = {kind: dict.fromkeys(fields, 0) for kind in methods}
        stack = []
        for index, row in enumerate(calls):
            if (set(row) != {"control", "sequence", "method", "phase", "outcome"}
                    or type(row["sequence"]) is not int or row["sequence"] != index):
                raise ValueError("noncontiguous or duplicate actual call sequence")
            method = row["method"]
            if method not in observed:
                raise ValueError("unknown actual numerical method")
            if row["phase"] == "enter" and row["outcome"] == "pending":
                stack.append(method)
                observed[method]["entered"] += 1
            elif row["phase"] == "return" and row["outcome"] in ("accepted", "refused"):
                if not stack or stack.pop() != method:
                    raise ValueError("unpaired nested actual return")
                observed[method]["returned"] += 1
                observed[method][row["outcome"]] += 1
            else:
                raise ValueError("unknown call phase/outcome")
        if stack:
            raise ValueError("unresolved actual nested request")
        for method in methods:
            if observed[method] != specification[method]:
                raise ValueError("actual numerical count differs: " + control + "/" + method)
            for field, value in observed[method].items():
                totals[method][field] += value
        wanted = {"control": control, "call_records": len(calls), **observed}
        if summaries[0] != wanted:
            raise ValueError("native summary differs from original call prefix")
        results.append(wanted)
    if len(markers["calls"]) != 260 or len(markers["summaries"]) != 8:
        raise ValueError("fixed completed marker counts differ")
    return {"controls": results, "totals": totals, "call_records": 260,
            "completed_controls": 8, "unmatched_entries": 0, "unobserved_tail_calls": 0}

def first_attempt(junit_raw, streams, protocol):
    cases = ET.fromstring(junit_raw).findall(".//testcase")
    names = [row["test"] for row in protocol["controls"]]
    actual_names = [case.attrib.get("name") for case in cases]
    result = {"accepted": False, "actual_testcases": actual_names, "controls": []}
    if len(cases) != 8 or sorted(actual_names) != sorted(names):
        result["error"] = "JUnit must contain exactly the eight selected tests"
        return result
    for name in names:
        case = next(item for item in cases if item.attrib.get("name") == name)
        tags = [child.tag for child in case]
        allowed = {"system-out", "system-err", "properties"}
        statuses = []
        for stream, text in streams.items():
            for number, original in enumerate(text.splitlines(), 1):
                line = ANSI.sub("", original)
                if not re.search(r"(?<![A-Za-z0-9_:])" + re.escape(name) + r"(?![A-Za-z0-9_:])", line):
                    continue
                # Accept nextest's optional timing/ordinal/binary fields between
                # the leading status and the exact test name. Output headers
                # and libtest prose have no all-caps leading status.
                match = re.match(r"^\s*([A-Z][A-Z0-9_-]*)(?:\s|$)", line)
                if match:
                    statuses.append({"stream": stream, "line_number": number,
                                     "status": match.group(1), "original": original})
        accepted = bool(statuses) and all(row["status"] == "PASS" for row in statuses)
        accepted = accepted and all(tag in allowed for tag in tags)
        result["controls"].append({"test": name, "attributes": dict(case.attrib),
                                   "child_tags": tags, "status_lines": statuses, "accepted": accepted})
    result["accepted"] = all(row["accepted"] for row in result["controls"])
    return result
