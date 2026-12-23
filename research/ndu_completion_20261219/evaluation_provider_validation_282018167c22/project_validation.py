"""Project closed execution receipts and full logs; never build or run tests."""
import argparse
import gzip
import hashlib
import json
import re
from pathlib import Path

PUBLICATION = "d987d5f61520cf0c8b075c5b0c5cb02c3016bf5a"
JOBS = [
    ("validation_v1", "1a2a05a9648-d253-dd40", 101),
    ("validation_v2", "1a2a06339e3-d253-de7f", 100),
    ("helper_v1", "1a2a06a3b3a-d253-df56", 0),
    ("validation_v3", "1a2a0711446-d253-dffe", 0),
    ("lint_v1", "1a2a075ab85-d253-e05e", 0),
]


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def decoded(value):
    if isinstance(value, list):
        for item in value:
            yield from decoded(item)
    elif isinstance(value, dict):
        yield value
        if value.get("status") == "fulfilled":
            yield from decoded(value["value"])
        for item in value.get("content", []):
            if item.get("type") == "text":
                yield from decoded(json.loads(item["text"]))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    assert not a.output.exists()
    a.output.mkdir(parents=True)
    before = {}

    def take(relative):
        path = a.raw / relative
        before[relative] = identity(path)
        return path.read_bytes()

    def read_json(relative):
        return json.loads(take(relative))

    fixed = read_json("FORMATTED_CANDIDATE_MANIFEST.json")
    assert fixed["just_fmt_actual_exit"] == 0
    sources = []
    for row in fixed["files"]:
        content = take("candidate/" + row["path"])
        assert len(content) == row["bytes"]
        assert hashlib.sha256(content).hexdigest() == row["after_sha256"]
        sources.append({"path": row["path"], "bytes": row["bytes"], "sha256": row["after_sha256"]})
    receipts, logs, statistics = [], [], {}
    for name, job, expected_exit in JOBS:
        relative = ("metadata/TEST_V1_TERMINAL.private.json" if name == "validation_v1"
                    else name + "/TERMINAL.json")
        candidates = [x for x in decoded(read_json(relative))
                      if x.get("job_id") == job and "exit_code" in x]
        assert len(candidates) == 1
        terminal = candidates[0]
        assert terminal["exit_code"] == expected_exit
        assert terminal["state"] == ("succeeded" if expected_exit == 0 else "failed")
        for field in ["output_complete", "output_durable", "terminal_publication_confirmed"]:
            assert terminal[field] is True
        assert terminal["timed_out"] is False and terminal["cancelled"] is False
        keys = ["job_id", "state", "exit_code", "at_unix_ms", "output_complete", "output_durable",
                "terminal_publication_confirmed", "timed_out", "cancelled", "log_bytes", "log_truncated"]
        receipts.append({"stage": name, "projection_not_raw_tool_output": True,
                         "raw_terminal_identity": before[relative],
                         "terminal": {k: terminal[k] for k in keys if k in terminal}})
        for stream in ["stdout", "stderr"]:
            data = take(name + "/" + stream + ".log")
            assert len(data) == terminal["log_bytes"][stream]["stored"]
            assert terminal["log_bytes"][stream]["seen"] == len(data)
            assert terminal["log_truncated"][stream] is False
            filename = name + "_" + stream + ".log.gz"
            with (a.output / filename).open("xb") as f:
                with gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as z:
                    z.write(data)
            assert gzip.decompress((a.output / filename).read_bytes()) == data
            logs.append({"stage": name, "stream": stream, "filename": filename,
                         "uncompressed": before[name + "/" + stream + ".log"],
                         "compressed": identity(a.output / filename), "exact_original_bytes": True})
            if stream == "stderr" and name in ["validation_v2", "validation_v3"]:
                text = data.decode("utf-8")
                match = re.search(r"Summary \[\s*([0-9.]+)s\] (\d+) tests run: (\d+) passed(?:, (\d+) failed)?, (\d+) skipped", text)
                assert match, name
                statistics[name] = {"nextest_scope_seconds": match[1], "tests_run": int(match[2]),
                                    "passed": int(match[3]), "failed": int(match[4] or 0), "skipped": int(match[5]),
                                    "new_provider_tests": [line.strip() for line in text.splitlines()
                                                           if "PASS [" in line and "evaluation_provider_tests::" in line],
                                    "native_capture_tests": [line.strip() for line in text.splitlines()
                                                             if re.search(r"(?:PASS|FAIL) \[", line) and "::native_terminal_capture_" in line]}
    assert (statistics["validation_v2"]["passed"], statistics["validation_v2"]["failed"]) == (333, 3)
    assert (statistics["validation_v3"]["passed"], statistics["validation_v3"]["failed"]) == (336, 0)
    assert all(len(statistics[x]["new_provider_tests"]) == 4 for x in statistics)
    helper = read_json("helper_v1/RESULT.json")
    lint = read_json("lint_v1/RESULT.json")
    for result, key in [(helper, "actual_build_exit_code"), (lint, "actual_lint_exit_code")]:
        assert result[key] == 0 and result["source_before"] == result["source_after"] == sources
    assert take("lint_v1/before.diff") == take("lint_v1/after.diff")
    assert read_json("validation_v1/RESULT.json")["tests_started"] == 0
    write_json(a.output / "SOURCE_BINDINGS.json", {"publication": PUBLICATION, "sources": sources,
               "equivalent_code_base": fixed["equivalent_code_base"], "code_tree": fixed["code_tree"],
               "just_fmt_actual_exit": 0, "lint_changed_tracked_agentd_diff": False})
    write_json(a.output / "ACTUAL_EXECUTION_RECEIPTS.json", receipts)
    write_json(a.output / "LOG_INDEX.json", logs)
    write_json(a.output / "RESULTS.json", {"schema": "hepta.evaluation-provider.validation-public.v1",
               "package_gate_passed": True, "publication": PUBLICATION, "statistics": statistics,
               "v1_actual_exit": 101, "v1_tests_started": 0, "helper_actual_exit": 0, "lint_actual_exit": 0,
               "helper_binary": {k: helper["binary"][k] for k in ["bytes", "sha256"]},
               "within_budget_is_not_full_cost_accounting": True, "tests_after_lint": False,
               "test_argv": ["just", "test", "--locked", "-p", "codex-hepta-agentd", "--test-threads", "1", "--retries", "0"],
               "helper_argv": ["cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex"],
               "lint_argv": ["just", "fix", "--locked", "-p", "codex-hepta-agentd"],
               "explicit_controls_not_defaults": {"test_threads": 1, "retries": 0}})
    scope = take("SCOPE_ZH.md")
    (a.output / "SCOPE_ZH.md").write_bytes(scope)
    (a.output / "project_validation.py").write_bytes(Path(__file__).read_bytes())
    assert before == {name: identity(a.raw / name) for name in before}
    write_json(a.output / "INPUT_IDENTITIES.json", before)
    write_json(a.output / "MANIFEST.json", {"schema": "hepta.evaluation-provider.public-manifest.v1",
               "files": {p.name: identity(p) for p in sorted(a.output.iterdir()) if p.is_file()}})
    print(json.dumps({"output": str(a.output), "payloads": len(list(a.output.iterdir())) - 1,
                      "tests_passed": 336, "skipped": 6, "manifest": identity(a.output / "MANIFEST.json")}))


if __name__ == "__main__":
    main()
