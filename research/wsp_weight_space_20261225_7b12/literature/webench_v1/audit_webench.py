"""Replay author aggregate accounting and independently rebuild it with SQLite."""
import csv
import hashlib
import io
import json
import re
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    start = time.process_time()
    protocol_raw = (ROOT/"WEBENCH_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == protocol["source_sha256"]
    pins = json.loads((ROOT/"UPSTREAM_SOURCE_PINS.json").read_text())
    inputs = {}
    for pin in pins:
        if pin["repository"] != "StanfordBioinformatics/WEBench":
            continue
        path = ROOT/"upstream/webench"/pin["path"]
        data = path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == pin["sha256"]
        assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest() == pin["git_blob_sha"]
        inputs[pin["path"]] = {"sha256": pin["sha256"], "git_blob_sha": pin["git_blob_sha"], "bytes": len(data)}
    author = subprocess.run([sys.executable, str(ROOT/"upstream/webench/reproduce_results.py"),
                             str(ROOT/"upstream/webench/results.csv")],
                            capture_output=True, timeout=10, check=False)
    (ROOT/"WEBENCH_AUTHOR_STDOUT.txt").write_bytes(author.stdout)
    (ROOT/"WEBENCH_AUTHOR_STDERR.txt").write_bytes(author.stderr)
    assert author.returncode == 0, author.stderr.decode()
    rows = list(csv.DictReader(io.StringIO((ROOT/"upstream/webench/results.csv").read_text())))
    columns = list(rows[0])
    assert columns == protocol["columns"]
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE evidence ("+",".join('"'+c+'" TEXT NOT NULL' for c in columns)+")")
    db.executemany("INSERT INTO evidence VALUES ("+",".join("?" for _ in columns)+")",
                   [tuple(row[c] for c in columns) for row in rows])
    db.execute("CREATE VIEW counted AS SELECT * FROM evidence WHERE counted_as IN ('pass','failure')")
    categories = {}
    for category in protocol["categories"]+["All"]:
        condition = "1" if category == "All" else "category=?"
        args = () if category == "All" else (category,)
        n, passed = db.execute("SELECT count(*),sum(counted_as='pass') FROM counted WHERE "+condition, args).fetchone()
        groups = db.execute("SELECT count(*) FROM (SELECT category,task_group_folder FROM counted WHERE "+condition+
                            " GROUP BY category,task_group_folder)", args).fetchone()[0]
        tasks = db.execute("SELECT count(*) FROM (SELECT category,task_group_folder,version FROM counted WHERE "+condition+
                           " GROUP BY category,task_group_folder,version)", args).fetchone()[0]
        categories[category] = {"groups": groups, "tasks": tasks, "counted": n, "passed": passed,
                                "failed": n-passed, "rate": passed/n}
    original_rows = {}
    for line in author.stdout.decode().splitlines():
        match = re.match(r"^(Construct|Repair|Edit|Compress|Convert|Merge|Adapt|Read|Diagnose|Verify|All)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+\(", line)
        if match:
            category, *numbers = match.groups()
            original_rows[category] = tuple(map(int, numbers))
    assert set(original_rows) == set(categories)
    for category, value in categories.items():
        assert original_rows[category] == tuple(value[k] for k in ("groups", "tasks", "counted", "passed"))
    by_answer = {key: {"counted": n, "passed": passed, "failed": n-passed}
                 for key, n, passed in db.execute("SELECT answer_depends_on,count(*),sum(counted_as='pass') FROM counted GROUP BY answer_depends_on")}
    by_network = {key: {"counted": n, "passed": passed, "failed": n-passed}
                  for key, n, passed in db.execute("SELECT network_weights,count(*),sum(counted_as='pass') FROM counted GROUP BY network_weights")}
    excluded = Counter((r["in_benchmark"], r["hidden_test"], r["why_not_counted"])
                       for r in rows if r["counted_as"] == "not counted")
    excluded_groups = [{"in_benchmark": k[0], "hidden_test": k[1], "reason": k[2], "instances": v}
                       for k, v in sorted(excluded.items())]
    benchmark_excluded_failed = sum(v for (inside, hidden, why), v in excluded.items()
                                    if inside == "yes" and hidden == "failed")
    counted = categories["All"]
    per_task = list(db.execute("SELECT category,task_group_folder,version,count(*) n,sum(counted_as='pass') p FROM counted GROUP BY category,task_group_folder,version"))
    majority_failed = [r for r in per_task if r[3]-r[4] > r[4]]
    zero_test_failures = db.execute("SELECT count(*) FROM counted WHERE counted_as='failure' AND test_runs_used='0'").fetchone()[0]
    result = {"schema": "hepta-webench-accounting-audit-v1", "completed": True,
              "upstream_repository": "StanfordBioinformatics/WEBench",
              "upstream_commit": protocol["upstream_commit"], "paper": "arXiv:2611.37841v2",
              "source_sha256": protocol["source_sha256"],
              "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(), "inputs": inputs,
              "author_script_executions": 1, "author_exit_code": author.returncode,
              "author_stdout_sha256": hashlib.sha256(author.stdout).hexdigest(),
              "independent_method": "SQLite grouping from all CSV rows, checked against original author stdout",
              "all_rows": len(rows), "benchmark_rows": sum(r["in_benchmark"] == "yes" for r in rows),
              "by_category": categories, "by_answer_dependency": by_answer, "by_network_origin": by_network,
              "minimum_counted_instances_per_task": min(r[3] for r in per_task),
              "tasks_with_majority_failures": len(majority_failed),
              "categories_with_majority_failed_tasks": len({r[0] for r in majority_failed}),
              "counted_failures_using_zero_network_tests": zero_test_failures,
              "excluded_groups": excluded_groups,
              "denominator_sensitivity": {"additional_benchmark_failed_instances": benchmark_excluded_failed,
                  "counted_pass_rate": counted["rate"],
                  "rate_if_all_excluded_benchmark_hidden_failures_count_as_failures": counted["passed"]/(counted["counted"]+benchmark_excluded_failed),
                  "interpretation": "Alternative bookkeeping of existing selected instances, not a fresh performance estimate or confidence bound"},
              "new_editor_calls": 0, "new_network_runs": 0, "training_steps": 0,
              "scope": "Reproduction of retained aggregate accounting, not a new benchmark run or independent hidden-test validation",
              "data_attribution": "Ali Sharifi-Zarchi and Amir Bahmani, WEBench, CC BY-SA 4.0; derived accounting tables retain CC BY-SA 4.0",
              "CPU_seconds_excluding_child": time.process_time()-start}
    with (ROOT/"WEBENCH_ACCOUNTING_RESULT.json").open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"completed": True, "rows": len(rows), "category_tables_equal": len(categories),
                      "main": counted, "dependence": by_answer, "sensitivity": result["denominator_sensitivity"]}))


if __name__ == "__main__":
    main()
