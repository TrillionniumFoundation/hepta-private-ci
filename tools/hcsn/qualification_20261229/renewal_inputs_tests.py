"""Filesystem and real sparse-checkout regressions; no numerical model execution."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from renewal_inputs import PATH_SET_ORIGIN, REQUIRED_PATHS, preflight, receipt_matches


ROOT = Path(__file__).resolve().parents[3]
STOCHASTIC = "tools/hcsn/stochastic_renewal_20261229"
QUALIFICATION = "tools/hcsn/qualification_20261229"


class RenewalInputTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = Path(temporary.name) / "fixture"
        self.fixture.mkdir()
        for relative in REQUIRED_PATHS:
            destination = self.fixture / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, destination)

    def test_complete_set_and_legitimate_empty_logs(self):
        historical_bytes = (ROOT / PATH_SET_ORIGIN["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(historical_bytes).hexdigest(), PATH_SET_ORIGIN["sha256"])
        historical = json.loads(historical_bytes)
        result = preflight(self.fixture)
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["required_count"], 39)
        self.assertEqual(set(result["observed_sha256"]), set(historical["frozen_before_sha256"]))
        self.assertEqual(result["observed_sha256"], {
            path: hashlib.sha256((self.fixture / path).read_bytes()).hexdigest()
            for path in historical["frozen_before_sha256"]
        })
        self.assertEqual(sum((self.fixture / path).stat().st_size == 0 for path in REQUIRED_PATHS), 3)

    def test_missing_directory_rejected(self):
        shutil.rmtree(self.fixture / STOCHASTIC)
        result = preflight(self.fixture)
        self.assertFalse(result["passed"])
        self.assertEqual(result["observed_count"], 37)
        self.assertEqual(set(result["errors"]), {p for p in REQUIRED_PATHS if p.startswith(STOCHASTIC + "/")})

    def test_missing_single_file_rejected(self):
        relative = REQUIRED_PATHS[0]
        (self.fixture / relative).unlink()
        result = preflight(self.fixture)
        self.assertFalse(result["passed"])
        self.assertEqual(set(result["errors"]), {relative})
        self.assertEqual(result["observed_count"], 38)

    def test_empty_directory_rejected(self):
        directory = self.fixture / "research/hcsn_rollover_theta_20261229/torch_qualification"
        missing = {str(p.relative_to(self.fixture)) for p in directory.iterdir()}
        shutil.rmtree(directory)
        directory.mkdir()
        result = preflight(self.fixture)
        self.assertFalse(result["passed"])
        self.assertEqual(set(result["errors"]), missing)

    def test_directory_in_place_of_file_rejected(self):
        relative = REQUIRED_PATHS[0]
        path = self.fixture / relative
        path.unlink()
        path.mkdir()
        result = preflight(self.fixture)
        self.assertFalse(result["passed"])
        self.assertEqual(set(result["errors"]), {relative})

    def test_legacy_receipt_must_cover_both_observations(self):
        before = preflight(self.fixture)
        observed = before["observed_sha256"]
        fields = ("frozen_before_sha256", "frozen_after_sha256")
        complete = {field: dict(observed) for field in fields}
        self.assertTrue(receipt_matches(before, complete))
        for field in fields:
            for mutation in ("missing", "changed", "absent"):
                with self.subTest(field=field, mutation=mutation):
                    result = {key: dict(value) for key, value in complete.items()}
                    if mutation == "missing":
                        del result[field][REQUIRED_PATHS[0]]
                    elif mutation == "changed":
                        result[field][REQUIRED_PATHS[0]] = "0" * 64
                    else:
                        del result[field]
                    self.assertFalse(receipt_matches(before, result))

    def test_real_driver_stops_before_numerics_on_missing_input(self):
        for name in ("run_cpu.py", "renewal_inputs.py"):
            target = self.fixture / QUALIFICATION / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / QUALIFICATION / name, target)
        (self.fixture / REQUIRED_PATHS[0]).unlink()
        # No numerical sources or dependencies are installed into this fixture.
        for arguments in ([], ["--renewal-risk-only"]):
            with self.subTest(arguments=arguments):
                output = self.fixture / ("limited" if arguments else "full")
                process = subprocess.run(
                    [sys.executable, "-B", str(self.fixture / QUALIFICATION / "run_cpu.py"),
                     "--output", str(output), *arguments],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(process.returncode, 1, process.stderr)
                report = json.loads((output / "SUMMARY.json").read_text())
                self.assertEqual(report["sections"], {})
                self.assertFalse(report["all_sections_passed"])
                self.assertEqual(set(report["input_preflight"]["errors"]), {REQUIRED_PATHS[0]})
                self.assertEqual(json.loads((output / "INPUT_PREFLIGHT.json").read_text()), report["input_preflight"])

    def test_actual_git_sparse_layout_and_old_omission(self):
        workflow_path = ".github/workflows/hcsn-numerics.yml"
        workflow = ((ROOT / workflow_path).read_text() if (ROOT / workflow_path).exists()
                    else subprocess.check_output(["git", "show", "HEAD:" + workflow_path], cwd=ROOT, text=True))
        lines = workflow.splitlines()
        marker = next(i for i, line in enumerate(lines) if line.strip() == "sparse-checkout: |")
        indent = len(lines[marker]) - len(lines[marker].lstrip())
        directories = []
        for line in lines[marker + 1:]:
            if line.strip() and len(line) - len(line.lstrip()) <= indent:
                break
            if line.strip():
                directories.append(line.strip())
        partial_source = self.fixture.parent / "partial-source"
        checkout = self.fixture.parent / "sparse"
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        without_stochastic = [p for p in directories if p != STOCHASTIC]
        for source, destination, layouts in (
            (ROOT, partial_source, (directories,)),
            (partial_source, checkout, (directories, without_stochastic)),
        ):
            # CI is a shallow partial clone: an unfiltered clone tries to pack
            # blobs its upload-pack cannot lazily fetch. Keep the local transfer
            # filtered, then request only the already-materialized sparse paths.
            clone = subprocess.run(
                ["git", "clone", "--no-checkout", "--quiet", "--depth=1", "--filter=blob:none",
                 "--upload-pack=git -c uploadpack.allowFilter=true upload-pack",
                 source.as_uri(), str(destination)],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(clone.returncode, 0, clone.stderr)
            self.assertEqual(subprocess.check_output(
                ["git", "rev-parse", "--is-shallow-repository"], cwd=destination, text=True).strip(), "true")
            self.assertEqual(subprocess.check_output(
                ["git", "config", "remote.origin.promisor"], cwd=destination, text=True).strip(), "true")
            for selected in layouts:
                subprocess.run(["git", "sparse-checkout", "set", "--cone", "--stdin"], cwd=destination,
                               input="\n".join(selected) + "\n", check=True, capture_output=True, text=True, timeout=60)
                subprocess.run(["git", "checkout", "--detach", "--quiet", revision], cwd=destination,
                               check=True, capture_output=True, text=True, timeout=60)
                result = preflight(destination)
                if selected == directories:
                    self.assertTrue(result["passed"], result)
                    self.assertEqual(result["observed_sha256"], preflight(ROOT)["observed_sha256"])
                else:
                    self.assertFalse((destination / STOCHASTIC).exists())
                    self.assertFalse(result["passed"])
                    self.assertEqual(result["observed_count"], 37)
                    self.assertEqual(set(result["errors"]), {p for p in REQUIRED_PATHS if p.startswith(STOCHASTIC + "/")})

    def test_local_object_checkout_preserves_sparse_layout_and_old_omission(self):
        workflow_path = ".github/workflows/hcsn-numerics.yml"
        workflow = ((ROOT / workflow_path).read_text() if (ROOT / workflow_path).exists()
                    else subprocess.check_output(["git", "show", "HEAD:" + workflow_path], cwd=ROOT, text=True))
        lines = workflow.splitlines()
        marker = next(i for i, line in enumerate(lines) if line.strip() == "sparse-checkout: |")
        indent = len(lines[marker]) - len(lines[marker].lstrip())
        directories = []
        for line in lines[marker + 1:]:
            if line.strip() and len(line) - len(line.lstrip()) <= indent:
                break
            if line.strip():
                directories.append(line.strip())
        checkout = self.fixture.parent / "sparse"
        # A sparse or shallow runner already has the objects needed for this
        # revision. Borrow them read-only, without cloning refs or fetching history.
        revision, object_format, objects = subprocess.check_output(
            ["git", "rev-parse", "HEAD", "--show-object-format", "--path-format=absolute",
             "--git-path", "objects"], cwd=ROOT, text=True, timeout=60).splitlines()
        subprocess.run(["git", "init", "--quiet", "--object-format=" + object_format, str(checkout)],
                       check=True, timeout=60)
        (checkout / ".git/objects/info/alternates").write_text(objects + "\n")
        for selected in (directories, [p for p in directories if p != STOCHASTIC]):
            subprocess.run(["git", "sparse-checkout", "set", "--cone", "--stdin"], cwd=checkout,
                           input="\n".join(selected) + "\n", check=True, capture_output=True, text=True, timeout=60)
            subprocess.run(["git", "checkout", "--detach", "--quiet", revision], cwd=checkout,
                           check=True, capture_output=True, text=True, timeout=60)
            result = preflight(checkout)
            if selected == directories:
                self.assertTrue(result["passed"], result)
                self.assertEqual(result["observed_sha256"], preflight(ROOT)["observed_sha256"])
            else:
                self.assertFalse((checkout / STOCHASTIC).exists())
                self.assertFalse(result["passed"])
                self.assertEqual(result["observed_count"], 37)
                self.assertEqual(set(result["errors"]), {p for p in REQUIRED_PATHS if p.startswith(STOCHASTIC + "/")})


    def test_frozen_input_snapshot_preserves_sparse_layout_and_old_omission(self):
        workflow_path = ".github/workflows/hcsn-numerics.yml"
        workflow = ((ROOT / workflow_path).read_text() if (ROOT / workflow_path).exists()
                    else subprocess.check_output(["git", "show", "HEAD:" + workflow_path], cwd=ROOT, text=True))
        lines = workflow.splitlines()
        marker = next(i for i, line in enumerate(lines) if line.strip() == "sparse-checkout: |")
        indent = len(lines[marker]) - len(lines[marker].lstrip())
        directories = []
        for line in lines[marker + 1:]:
            if line.strip() and len(line) - len(line.lstrip()) <= indent:
                break
            if line.strip():
                directories.append(line.strip())
        # Use the checked-out bytes. A GitHub checkout can be both shallow
        # and filtered, so it need not support a shared local clone.
        checkout = self.fixture
        for command in (["init", "--quiet"], ["add", "--force", "--", "."],
                        ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                         "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "Frozen inputs"]):
            subprocess.run(["git", *command], cwd=checkout, check=True,
                           capture_output=True, text=True, timeout=60)
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip()
        for selected in (directories, [p for p in directories if p != STOCHASTIC]):
            subprocess.run(["git", "sparse-checkout", "set", "--cone", "--stdin"], cwd=checkout,
                           input="\n".join(selected) + "\n", check=True, capture_output=True, text=True, timeout=60)
            subprocess.run(["git", "checkout", "--detach", "--quiet", revision], cwd=checkout,
                           check=True, capture_output=True, text=True, timeout=60)
            result = preflight(checkout)
            if selected == directories:
                self.assertTrue(result["passed"], result)
                self.assertEqual(result["observed_sha256"], preflight(ROOT)["observed_sha256"])
            else:
                self.assertFalse((checkout / STOCHASTIC).exists())
                self.assertFalse(result["passed"])
                self.assertEqual(result["observed_count"], 37)
                self.assertEqual(set(result["errors"]), {p for p in REQUIRED_PATHS if p.startswith(STOCHASTIC + "/")})



if __name__ == "__main__":
    unittest.main()
