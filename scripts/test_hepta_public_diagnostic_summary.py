"""Exercise actual summary CLI and workflow snippets using harmless data only."""

from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github/workflows"
SOURCE = "a" * 40
MARKER = "HARMLESS_PUBLIC_BOUNDARY_FIXTURE_UNIQUE_81EC7A"


def steps(workflow):
    current = None
    for match in re.finditer(
        r"^  (?P<job>[a-z][a-z-]+):\n|^      - name: (?P<step>[^\n]+)\n", workflow, re.M
    ):
        if match["job"]:
            current = match["job"]
        else:
            yield (
                current,
                match["step"],
                re.split(
                    r"^      - |^  [a-z][a-z-]+:\n",
                    workflow[match.end() :],
                    maxsplit=1,
                    flags=re.M,
                )[0],
            )


def run_body(workflow, job, step):
    matches = [body for j, n, body in steps(workflow) if j == job and n == step]
    if len(matches) != 1:
        raise AssertionError((job, step, len(matches)))
    return textwrap.dedent(matches[0].split("        run: |\n", 1)[1])


class PublicSummaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.raw = self.root / "raw"
        self.raw.mkdir()
        self.script = ROOT / "scripts/hepta_public_diagnostic_summary.py"
        self.source_workflow = (WF / "hepta-diagnostic-source-export.yml").read_text()
        self.integration_workflow = (
            WF / "hepta-integration-diagnostics.yml"
        ).read_text()

    def invoke(self, kind, status="failure", source=SOURCE, output=None):
        output = output or self.root / ("public-" + kind) / "summary.json"
        result = subprocess.run(
            [
                "python3",
                str(self.script),
                "--kind",
                kind,
                "--source",
                source,
                "--status",
                status,
                "--raw",
                str(self.raw),
                "--output",
                str(output),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertNotIn(MARKER, result.stdout + result.stderr)
        return result, output

    def test_all_uploads_allowlist_only_successfully_written_summary(self):
        jobs = {}
        for workflow in (self.source_workflow, self.integration_workflow):
            for job, step, body in steps(workflow):
                if step == "Stage public diagnostic summary":
                    self.assertIn("id: public-summary", body)
                    self.assertIn("always() && !cancelled()", body)
                    jobs[job] = re.search(
                        r"/hepta-public-([a-z-]+)/summary\.json", body
                    ).group(1)
                if "actions/upload-artifact@" in body:
                    self.assertEqual(step, "Retain public diagnostic summary only")
                    self.assertRegex(body, r"steps.public-summary.outcome == 'success'")
                    self.assertIn("if-no-files-found: error", body)
                    self.assertIn("-public-summary-v1-", body)
                    self.assertNotIn("include-hidden-files", body)
                    paths = re.findall(r"^          path: (.+)$", body, re.M)
                    self.assertEqual(
                        paths,
                        [
                            "${{ runner.temp }}/hepta-public-"
                            + jobs[job]
                            + "/summary.json"
                        ],
                    )
            self.assertEqual(
                workflow.count("uses: actions/upload-artifact@"),
                workflow.count("name: Retain public diagnostic summary only"),
            )
            self.assertIn("workflow_call:", workflow)
            self.assertIn("workflow_dispatch:", workflow)
        self.assertEqual(len(jobs), 7)

    def test_exit_allowlist_no_paths_or_raw_text(self):
        (self.raw / "cargo-shear.exit").write_text("9\n")
        (self.raw / "cargo-deny.exit").write_text(MARKER)
        (self.raw / "cargo-metadata.exit").symlink_to(self.raw / "cargo-shear.exit")
        for name in ("source.tar.gz", "unlisted.exit", "report.log", "secret.json"):
            (self.raw / name).write_text(MARKER)
        result, out = self.invoke("rust-policy")
        self.assertEqual(result.returncode, 0)
        value = json.loads(out.read_text())
        self.assertEqual(
            value["exit_codes"],
            {"cargo-shear": 9, "cargo-deny": None, "cargo-metadata": None},
        )
        self.assertEqual(
            set(value),
            {
                "schema",
                "kind",
                "source_commit",
                "status",
                "qualification",
                "exit_codes",
            },
        )
        self.assertNotIn(MARKER, out.read_text())
        self.assertEqual((self.raw / "report.log").read_text(), MARKER)

    def test_integration_counts_only_and_failure_status_preserved(self):
        report = {
            "qualification": False,
            "mergeable": False,
            "source": SOURCE,
            "conflicts": [MARKER],
            "stages": [{"path": MARKER}],
            "entries": [{"object": MARKER}],
            "base": MARKER,
            "source_tree": MARKER,
        }
        (self.raw / "integration.json").write_text(json.dumps(report))
        result, out = self.invoke("integration-conflict")
        self.assertEqual(result.returncode, 0)
        value = json.loads(out.read_text())
        self.assertEqual(value["status"], "failure")
        self.assertEqual(
            value["integration"],
            {
                "available": True,
                "mergeable_observed": False,
                "conflicts_count": 1,
                "stages_count": 1,
                "entries_count": 1,
            },
        )
        self.assertNotIn(MARKER, out.read_text())

    def test_missing_or_malformed_report_has_no_clean_claim(self):
        p = self.raw / "integration.json"
        for attempt, data in enumerate(
            (
                None,
                MARKER,
                '{"qualification":false,"mergeable":true,"entries":[]}',
                json.dumps(
                    {
                        "source": "b" * 40,
                        "qualification": False,
                        "mergeable": True,
                        "entries": [],
                        "stages": [],
                        "conflicts": [],
                    }
                ),
            )
        ):
            if data is not None:
                p.write_text(data)
            result, out = self.invoke(
                "integration-conflict", output=self.root / str(attempt) / "summary.json"
            )
            self.assertEqual(result.returncode, 0)
            self.assertEqual(
                json.loads(out.read_text())["integration"], {"available": False}
            )

    def test_invalid_identity_status_and_stale_output_are_refused(self):
        for source, status in ((MARKER, "success"), (SOURCE, MARKER)):
            result, out = self.invoke("source", source=source, status=status)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(out.exists())
        out = self.root / "stale" / "summary.json"
        out.parent.mkdir()
        out.write_text(MARKER)
        result, _ = self.invoke("source", output=out)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(out.read_text(), MARKER)

    def test_actual_stage_commands_for_all_seven_jobs(self):
        work = self.root / "work"
        runner = self.root / "runner-stage"
        (work / "scripts").mkdir(parents=True)
        runner.mkdir()
        shutil.copyfile(self.script, work / "scripts" / self.script.name)
        (work / ".hepta-diagnostics").mkdir()
        for raw in (runner, work / ".hepta-diagnostics"):
            (raw / "unlisted.log").write_text(MARKER)
        env = {
            **os.environ,
            "PUBLIC_SOURCE": SOURCE,
            "PUBLIC_STATUS": "failure",
            "RUNNER_TEMP": str(runner),
        }
        observed = 0
        for workflow in (self.source_workflow, self.integration_workflow):
            for job, name, body in steps(workflow):
                if name != "Stage public diagnostic summary":
                    continue
                command = run_body(workflow, job, name)
                result = subprocess.run(
                    ["bash", "-c", command],
                    cwd=work,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn(MARKER, result.stdout + result.stderr)
                kind = re.search(r"--kind ([a-z-]+)", command).group(1)
                path = runner / ("hepta-public-" + kind) / "summary.json"
                self.assertEqual(
                    [x.name for x in path.parent.iterdir()], ["summary.json"]
                )
                self.assertNotIn(MARKER, path.read_text())
                self.assertEqual(json.loads(path.read_text())["status"], "failure")
                observed += 1
        self.assertEqual(observed, 7)

    def test_real_workflow_conflict_keeps_originals_private(self):
        repo = self.root / "repo"
        runner = self.root / "runner"
        repo.mkdir()
        runner.mkdir()

        def git(*args):
            return subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=fixture",
                    "-c",
                    "user.email=fixture@example.invalid",
                    *args,
                ],
                cwd=repo,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()

        git("init", "-q")
        f = repo / (MARKER + ".txt")
        f.write_text(MARKER + " base\n")
        git("add", "--all")
        git("commit", "-qm", "fixture")
        base = git("rev-parse", "HEAD")
        f.write_text(MARKER + " source\n")
        git("commit", "-qam", "source")
        source = git("rev-parse", "HEAD")
        git("checkout", "-q", "--detach", base)
        f.write_text(MARKER + " target\n")
        git("commit", "-qam", "target")
        target = git("rev-parse", "HEAD")
        git("update-ref", "refs/remotes/origin/main", target)
        git("checkout", "-q", "--detach", source)
        (repo / "scripts").mkdir()
        for name in (
            "hepta_integration_diagnostics.py",
            "hepta_public_diagnostic_summary.py",
        ):
            shutil.copyfile(ROOT / "scripts" / name, repo / "scripts" / name)
        env = {**os.environ, "SOURCE_SHA": source, "RUNNER_TEMP": str(runner)}
        diagnostic = subprocess.run(
            [
                "bash",
                "-c",
                run_body(
                    self.integration_workflow,
                    "merge-diagnostics",
                    "Inspect exact source against freshly fetched main",
                ),
            ],
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(diagnostic.returncode, 1)
        self.assertNotIn(MARKER, diagnostic.stdout + diagnostic.stderr)
        raw = runner / "hepta-integration"
        self.assertTrue(
            all(
                (raw / (name + ".tar.gz")).is_file()
                for name in ("source", "target", "base")
            )
        )
        self.assertEqual(len(list((raw / "conflict-blobs").iterdir())), 3)
        self.assertIn(MARKER, (raw / "integration.json").read_text())
        env.update(PUBLIC_SOURCE=source, PUBLIC_STATUS="failure")
        result = subprocess.run(
            [
                "bash",
                "-c",
                run_body(
                    self.integration_workflow,
                    "merge-diagnostics",
                    "Stage public diagnostic summary",
                ),
            ],
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        public = runner / "hepta-public-integration-conflict"
        self.assertEqual([p.name for p in public.iterdir()], ["summary.json"])
        self.assertNotIn(MARKER, (public / "summary.json").read_text())
        self.assertEqual(
            json.loads((public / "summary.json").read_text())["integration"][
                "stages_count"
            ],
            3,
        )
        self.assertNotIn(MARKER, result.stdout + result.stderr)
        self.assertEqual(git("rev-parse", "HEAD"), source)


if __name__ == "__main__":
    unittest.main()
