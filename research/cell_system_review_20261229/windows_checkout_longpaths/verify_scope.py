"""Static scope check; this does not execute Windows or change Git configuration."""
import copy
import hashlib
import json
import platform
import subprocess
from pathlib import Path
import yaml

def windows_capable(job):
    runner = job.get("runs-on")
    if runner is None:
        return False
    if "windows" in str(runner).lower():
        return True
    if isinstance(runner, str) and "inputs." in runner:
        return True
    if not isinstance(runner, str) or "matrix." not in runner:
        return False
    matrix = job.get("strategy", {}).get("matrix", {})
    assert isinstance(matrix, dict), "Unresolved matrix requires review"
    values = [matrix.get(k) for k in ("os", "runner", "runs_on")]
    for row in matrix.get("include", []):
        values.extend(row.get(k) for k in ("os", "runner", "runs_on"))
    return "windows" in str(values).lower()

def main():
    root = Path(__file__).resolve().parents[1]
    review = root / "review"
    manifest = json.loads((review / "WORKFLOW_BASE_MANIFEST.json").read_text())
    change = json.loads((review / "CHANGE_MANIFEST.json").read_text())
    expected = {(f, j) for f, jobs in change["jobs"].items() for j in jobs}
    step = {"name": "Enable long paths for Windows checkout",
            "if": "runner.os == 'Windows'", "shell": "bash",
            "working-directory": "${{ runner.temp }}",
            "run": "git config --global core.longpaths true"}
    block = ("      - name: Enable long paths for Windows checkout\n"
             "        if: runner.os == 'Windows'\n"
             "        shell: bash\n"
             "        working-directory: ${{ runner.temp }}\n"
             "        run: git config --global core.longpaths true\n").encode()
    found, rows = set(), []
    jobs = files = defaults = 0
    for entry in manifest["files"]:
        path = entry["path"]
        old_bytes = (root / "base" / path).read_bytes()
        new_bytes = (root / "source" / path).read_bytes()
        assert hashlib.sha256(old_bytes).hexdigest() == entry["base_sha256"]
        assert hashlib.sha1(b"blob " + str(len(old_bytes)).encode() + b"\0" + old_bytes).hexdigest() == entry["base_blob"]
        old = yaml.load(old_bytes.decode(), Loader=yaml.BaseLoader)
        new = yaml.load(new_bytes.decode(), Loader=yaml.BaseLoader)
        reduced = copy.deepcopy(new)
        filename = Path(path).name
        files += old_bytes != new_bytes
        assert (old_bytes != new_bytes) == (filename in change["jobs"])
        assert new_bytes.replace(block, b"") == old_bytes
        for name, job in old["jobs"].items():
            jobs += 1
            pair = (filename, name)
            checkouts = [i for i, s in enumerate(job.get("steps", []))
                         if s.get("uses", "").startswith("actions/checkout@")]
            if windows_capable(job) and checkouts:
                found.add(pair)
            if pair not in expected:
                assert new["jobs"][name] == job
                continue
            assert checkouts[0] == 0
            assert new["jobs"][name]["steps"][0] == step
            assert new["jobs"][name]["steps"][1:] == job["steps"]
            reduced["jobs"][name]["steps"].pop(0)
            directory = job.get("defaults", old.get("defaults", {})).get("run", {}).get("working-directory")
            defaults += directory == "codex-rs"
            rows.append({"workflow": path, "job": name,
                         "base_checkout_index": 0, "new_configuration_index": 0,
                         "new_first_checkout_index": 1,
                         "original_checkout_count": len(checkouts),
                         "inherited_working_directory": directory})
        assert reduced == old
    assert found == expected, {"missing": sorted(found - expected), "extra": sorted(expected - found)}
    assert (len(manifest["files"]), jobs, files, len(rows), defaults) == (74, 186, 11, 17, 7)
    syntax = subprocess.run(["bash", "-n"], input=step["run"] + "\n", text=True, capture_output=True)
    whitespace = subprocess.run(["git", "diff", "--no-index", "--check", "--", str(root / "base"), str(root / "source")], text=True, capture_output=True)
    assert syntax.returncode == 0, syntax.stderr
    assert whitespace.returncode == 1, whitespace.stdout + whitespace.stderr
    assert not whitespace.stdout and not whitespace.stderr
    result = {"schema": "hepta.windows-checkout.static-validation.v1",
              "base_commit": change["base_commit"], "platform": platform.platform(),
              "python": platform.python_version(), "pyyaml": yaml.__version__,
              "workflow_count": 74, "job_count": jobs, "changed_workflows": files,
              "windows_capable_checkout_jobs": len(rows), "added_lines": len(rows) * 5,
              "jobs_overriding_codex_rs_default_directory": defaults,
              "all_other_workflow_bytes_and_structure_preserved": True,
              "all_existing_checkout_refs_options_action_pins_permissions_tests_filters_and_matrices_preserved": True,
              "bash_syntax_exit_code": syntax.returncode,
              "no_index_diff_check_exit_code": whitespace.returncode,
              "no_index_difference_exit_expected": True,
              "whitespace_diagnostics_empty": True,
              "windows_execution_performed": False,
              "global_git_configuration_changed_on_a_host": False,
              "post_fix_ci_result": "not run by this validation",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "change_manifest_sha256": hashlib.sha256((review / "CHANGE_MANIFEST.json").read_bytes()).hexdigest(),
              "jobs": rows}
    with (review / "STATIC_VALIDATION.json").open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
