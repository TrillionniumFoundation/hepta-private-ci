"""Reanalyse pinned public records without executing author code or loading models."""

import collections
import hashlib
import itertools
import json
import math
import re
import resource
import signal
import statistics
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
TASKS = ["quake_felt", "river_tomorrow", "pm25_tomorrow", "gust_tomorrow",
         "cooldown_tomorrow", "ozone_tomorrow", "hn_popular", "rain_tomorrow",
         "waves_tomorrow"]
FULL = [0, 1, 2, 3, 4]
SUB = [0, 1, 2]


def encoded_json(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    signal.alarm(30)
    started_wall, started_cpu = time.monotonic(), time.process_time()
    out = ROOT / "RESULT.json"
    if out.exists():
        raise FileExistsError("A completed result exists; no repeated run allowed here")
    provenance = json.loads((ROOT / "PRIMARY_PROVENANCE.json").read_text())
    protocol_bytes = (ROOT / "PROTOCOL_FROZEN.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    assert TASKS == protocol["task_order"]
    saved = {}
    originals = []
    for item in provenance["files"]:
        path = ROOT / "original" / item["name"]
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert blob == item["git_blob"], item["name"]
        saved[item["name"]] = raw
        originals.append({"name": item["name"], "bytes": len(raw),
                          "git_blob": blob, "sha256": hashlib.sha256(raw).hexdigest()})
    assert hashlib.sha256(saved["results.jsonl"]).hexdigest() == protocol["fixed_primary_results_sha256"]
    records = [json.loads(line) for line in saved["results.jsonl"].decode().splitlines()]
    superseded = [json.loads(line) for line in saved["superseded.jsonl"].decode().splitlines()]
    assert len(records) == protocol["original_results_records"]
    assert len(superseded) == protocol["superseded_records"]
    cells = collections.defaultdict(dict)
    key_lines = collections.defaultdict(list)
    errors = []
    for line_number, row in enumerate(records, 1):
        key = (row["suite"], row["dataset"], row["method"], row["split"])
        if "roc_auc" in row:
            value = row["roc_auc"]
            assert isinstance(value, (float, int)) and math.isfinite(value) and 0 <= value <= 1
            cells[key[:3]][key[3]] = value
            key_lines[key].append(line_number)
        if row.get("error"):
            errors.append({"line": line_number, "key": list(key), "error": row["error"]})

    def auc(task, method, suffix="", splits=None):
        expected = splits if splits is not None else (SUB if "@" in method else FULL)
        values = cells.get(("fresh", task + suffix, method), {})
        if not all(s in values for s in expected):
            return None
        return sum(values[s] for s in expected) / len(expected)

    def have(method, suffix=""):
        return all(auc(t, method, suffix) is not None for t in TASKS + ["fx_control"])

    def spec(method, suffix="", splits=None):
        return (method, suffix, splits)

    latest = have("tabpfn_latest")
    featllm = have("featllm") and have("featllm", "_blind")
    distill = have("distill_lr@rest")
    comparisons = [
        ("wsp-named-blind", spec("wsp"), spec("wsp", "_blind")),
        ("wsp-tabpfn", spec("wsp"), spec("tabpfn_v2")),
        ("wsp-rf", spec("wsp"), spec("random_forest"))]
    if latest:
        comparisons.append(("wsp-tabpfnlatest", spec("wsp"), spec("tabpfn_latest")))
    comparisons += [
        ("direct-named-blind", spec("llm_direct", splits=SUB), spec("llm_direct", "_blind", SUB)),
        ("direct-wsp", spec("llm_direct", splits=SUB), spec("wsp@sub", splits=SUB)),
        ("direct-tabpfn", spec("llm_direct", splits=SUB), spec("tabpfn@sub", splits=SUB)),
        ("directblind-tabpfnblind", spec("llm_direct", "_blind", SUB), spec("tabpfn@sub", "_blind", SUB))]
    if featllm:
        comparisons += [
            ("featllm-named-blind", spec("featllm"), spec("featllm", "_blind")),
            ("featllm-wsp", spec("featllm"), spec("wsp")),
            ("featllm-tabpfn", spec("featllm"), spec("tabpfn_v2")),
            ("direct-featllm", spec("llm_direct", splits=SUB), spec("featllm@sub", splits=SUB))]
    if distill:
        comparisons += [
            ("distill-wsp", spec("distill_lr@rest", splits=SUB), spec("wsp@rest", splits=SUB)),
            ("distill-tabpfn", spec("distill_lr@rest", splits=SUB), spec("tabpfn_v2@rest", splits=SUB))]
        if have("featllm@rest"):
            comparisons.append(("distill-featllm", spec("distill_lr@rest", splits=SUB), spec("featllm@rest", splits=SUB)))
    sign_patterns = 0
    paired = []
    omitted = []
    for key, lhs, rhs in comparisons:
        a, b = [auc(t, *lhs) for t in TASKS], [auc(t, *rhs) for t in TASKS]
        if None in a or None in b:
            omitted.append(key)
            continue
        delta = [x - y for x, y in zip(a, b)]
        nz = sorted((abs(d), i) for i, d in enumerate(delta) if d != 0)
        ranks = {}
        groups = []
        i = 0
        while i < len(nz):
            j = i + 1
            while j < len(nz) and nz[j][0] == nz[i][0]:
                j += 1
            rank_twice = i + j + 1
            for _, index in nz[i:j]:
                ranks[index] = rank_twice
            if j - i > 1:
                groups.append([index for _, index in nz[i:j]])
            i = j
        observed = sum(rank for index, rank in ranks.items() if delta[index] > 0)
        possible = []
        for signs in itertools.product((0, 1), repeat=len(ranks)):
            possible.append(sum(s * r for s, r in zip(signs, ranks.values())))
        sign_patterns += len(possible)
        lower = sum(x <= observed for x in possible)
        upper = sum(x >= observed for x in possible)
        p = min(1.0, 2 * min(lower, upper) / len(possible))
        paired.append({"key": key, "lhs": lhs, "rhs": rhs,
                       "per_task": dict(zip(TASKS, delta)),
                       "mean": sum(delta) / len(delta), "median": statistics.median(delta),
                       "wins": sum(d > 0 for d in delta), "n": len(delta),
                       "p": p, "zero_indices": [i for i, d in enumerate(delta) if d == 0],
                       "absolute_tie_groups": groups, "sign_patterns": len(possible),
                       "twice_positive_rank_sum": observed})
    assert sign_patterns <= protocol["bounds"]["maximum_sign_patterns"]
    running = 0.0
    for rank, index in enumerate(sorted(range(len(paired)), key=lambda i: paired[i]["p"])):
        row = paired[index]
        running = max(running, min(1.0, (len(paired) - rank) * row["p"]))
        row["p_holm"] = running

    numbers = {}
    for line in saved["numbers.tex"].decode().splitlines():
        match = re.fullmatch(r"\\expandafter\\def\\csname num@([^\\]+)\\endcsname\{(.*)\}", line)
        if match:
            numbers[match.group(1)] = match.group(2)
    assert numbers

    def signed(value):
        return "0.000" if abs(value) < .0005 else f"{value:+.3f}".replace("-", "$-$")

    def pformat(value):
        return "<0.001" if value < .001 else f"{value:.3f}"

    checks = []
    for row in paired:
        values = {"mean": signed(row["mean"]), "median": signed(row["median"]),
                  "wins": f"{row['wins']}/{row['n']}", "p": pformat(row["p"]),
                  "pholm": pformat(row["p_holm"])}
        values.update({task: signed(value) for task, value in row["per_task"].items()})
        for suffix, actual in values.items():
            key = row["key"] + "-" + suffix
            checks.append({"key": key, "actual": actual, "published": numbers.get(key),
                           "equal": actual == numbers.get(key)})
    checks.append({"key": "n-comparisons", "actual": str(len(paired)),
                   "published": numbers.get("n-comparisons"),
                   "equal": str(len(paired)) == numbers.get("n-comparisons")})

    def costs(rows):
        result = {}
        for method in sorted({r["method"] for r in rows if r["suite"] == "fresh"}):
            selected = [r for r in rows if r["suite"] == "fresh" and r["method"] == method]
            charged = [r["cost_usd"] for r in selected if r.get("cost_usd")]
            if not charged:
                continue
            seconds = [r["seconds"] for r in selected if "seconds" in r]
            result[method] = {"records": len(selected), "charged_records": len(charged),
                              "total_reported_usd": sum(charged),
                              "mean_reported_usd": sum(charged) / len(charged),
                              "seconds_records": len(seconds),
                              "sum_reported_seconds": sum(seconds)}
        return result

    for name, raw in saved.items():
        assert (ROOT / "original" / name).read_bytes() == raw, name
    source = Path(__file__).read_bytes()
    result = {"schema": "saved-postcutoff-tabular-reanalysis-result-v1", "status": "COMPLETED",
              "scope": protocol["scope_label"], "author_commit": provenance["commit"],
              "originals": originals, "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
              "source_sha256": hashlib.sha256(source).hexdigest(),
              "input_pre_post_equal": True,
              "counts": {"records": len(records), "superseded": len(superseded),
                         "suite_records": dict(collections.Counter(r["suite"] for r in records)),
                         "comparisons": len(paired), "sign_patterns": sign_patterns,
                         "rounded_checks": len(checks), "new_model_calls": 0,
                         "new_training_steps": 0, "new_LLM_calls": 0},
              "presence": {"latest": latest, "featllm": featllm, "distill": distill},
              "duplicate_auc_keys": [{"key": list(k), "lines": v} for k, v in key_lines.items() if len(v) > 1],
              "error_records": errors, "omitted_comparisons": omitted,
              "comparisons": paired, "published_number_checks": checks,
              "all_rounded_checks_equal": all(c["equal"] for c in checks),
              "retained_costs": costs(records), "superseded_costs": costs(superseded),
              "superseded_reasons": dict(collections.Counter(r.get("superseded_because", "") for r in superseded)),
              "control_auc": {m + suf: auc("fx_control", m, suf, splits)
                              for m, suf, splits in [spec("wsp"), spec("wsp", "_blind"),
                                spec("tabpfn_v2"), spec("random_forest"), spec("featllm"),
                                spec("llm_direct", splits=SUB), spec("llm_direct", "_blind", SUB)]},
              "bootstrap_intervals_recomputed": False,
              "cost_scope": "Published API-equivalent numbers; no independent invoice or complete hardware cost measurement.",
              "process_cpu_seconds": time.process_time() - started_cpu,
              "wall_seconds_before_result_write": time.monotonic() - started_wall,
              "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "python": sys.version}
    blob = encoded_json(result)
    assert len(blob) <= protocol["bounds"]["maximum_output_bytes"]
    with out.open("xb") as handle:
        handle.write(blob)
    print(json.dumps({"status": result["status"], "result_bytes": len(blob),
                      "sha256": hashlib.sha256(blob).hexdigest(),
                      "comparisons": len(paired), "all_rounded_checks_equal": result["all_rounded_checks_equal"],
                      "cpu_seconds": result["process_cpu_seconds"],
                      "wall_seconds": result["wall_seconds_before_result_write"]}, sort_keys=True))


if __name__ == "__main__":
    main()
