#!/usr/bin/python3
"""Build one native, explicitly new RBE baseline; never publish an image."""

import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import time
import traceback

SOURCE = Path.cwd().resolve()
sys.path.insert(0, str(SOURCE / ".github/rbe-openssh"))
from common import require, sha_file
from verify_image import verify

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
BRANCH = "refs/heads/integration/rust-consolidation-rbe-20261207-d673"
DISPATCH_BRANCH = "refs/heads/main"
WORKFLOW = ".github/workflows/hepta-rbe-baseline-v2.yml"
PACKAGE = ".github/rbe-baseline-v2"
# The task's native ARM VZ route reset Go registry token requests while verified
# HTTPS requests succeeded. Keep this compatibility policy explicit in source
# for both buildx's auth session and BuildKit, without disabling TLS validation.
GO_TRANSPORT = "http2client=0,tlsmlkem=0"


def workflow_ref_allowed(environment):
    return environment.get("GITHUB_REF") == BRANCH or (
        environment.get("GITHUB_REF") == DISPATCH_BRANCH
        and environment.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    )


def check_builder_transport(container):
    require(
        [value for value in container["Config"]["Env"] if value.startswith("GODEBUG=")]
        == ["GODEBUG=" + GO_TRANSPORT],
        "builder Go transport differs from the reviewed source",
    )


class Attempt:
    def __init__(
        self,
        arch,
        root,
        *,
        seconds=1200,
        deadline_unix=None,
        bytes_only_publication=False,
    ):
        self.started = time.monotonic()
        self.started_unix = time.time()
        require(
            type(seconds) in (int, float)
            and math.isfinite(seconds)
            and 0 < seconds <= 1200,
            "invalid original time remainder",
        )
        self.deadline_unix = (
            self.started_unix + seconds if deadline_unix is None else deadline_unix
        )
        require(
            type(self.deadline_unix) in (int, float)
            and math.isfinite(self.deadline_unix),
            "invalid original deadline",
        )
        seconds = min(seconds, self.deadline_unix - self.started_unix)
        require(seconds > 0, "original 1200-second image deadline exhausted")
        self.deadline = self.started + seconds
        require(type(bytes_only_publication) is bool, "invalid publication host mode")
        host = platform.machine()
        if bytes_only_publication:
            require(
                arch == "arm64"
                and sys.platform == "linux"
                and host == "x86_64"
                and os.environ.get("GITHUB_JOB") == "publish_arm64",
                "cross-architecture bytes require the Linux AMD64 publisher role",
            )
        else:
            require(
                sys.platform == "linux"
                and host == {"amd64": "x86_64", "arm64": "aarch64"}[arch],
                "native Linux architecture required",
            )
        self.bytes_only_publication = bytes_only_publication
        self.host_arch = {"x86_64": "amd64", "aarch64": "arm64"}[host]
        self.arch, self.root, self.commands = arch, root, []
        self.root.mkdir(mode=0o700)
        self.docker_config = self.root / "anonymous-docker-config"
        self.docker_config.mkdir(mode=0o700)
        (self.docker_config / "config.json").write_text('{"auths":{}}\n')
        self.environment = os.environ.copy()
        for key in (
            "GH_TOKEN",
            "GITHUB_TOKEN",
            "ACTIONS_RUNTIME_TOKEN",
            "DOCKER_AUTH_CONFIG",
        ):
            self.environment.pop(key, None)
        self.environment.update(
            DOCKER_CONFIG=str(self.docker_config),
            PYTHONDONTWRITEBYTECODE="1",
            GODEBUG=GO_TRANSPORT,
        )
        self.builder = (
            "hepta-new-base-"
            + arch
            + "-"
            + str(os.getpid())
            + "-"
            + str(time.time_ns())
        )
        self.created = False

    def remaining(self, cleanup=False):
        remaining = self.deadline - time.monotonic() - (0 if cleanup else 30)
        require(remaining > 0, "original 1200-second image deadline exhausted")
        return remaining

    def run(self, argv, *, cleanup=False, environment=None):
        if self.bytes_only_publication:
            require(
                argv
                in (
                    ["git", "rev-parse", "HEAD"],
                    ["git", "status", "--porcelain=v1"],
                    ["git", "rev-parse", "HEAD^{tree}"],
                ),
                "bytes-only publisher may execute only source identity commands",
            )
        number = len(self.commands)
        out, err = (
            self.root / ("command-%03d.stdout" % number),
            self.root / ("command-%03d.stderr" % number),
        )
        record = {
            "argv": argv,
            "stdout": out.name,
            "stderr": err.name,
            "state": "requested",
        }
        self.commands.append(record)
        started = time.monotonic()
        with out.open("xb") as stdout, err.open("xb") as stderr:
            process = subprocess.Popen(
                argv,
                stdout=stdout,
                stderr=stderr,
                stdin=subprocess.DEVNULL,
                env={
                    **self.environment,
                    **(environment or {}),
                    "GIT_NO_LAZY_FETCH": "1",
                },
                start_new_session=True,
            )
            try:
                code = process.wait(timeout=self.remaining(cleanup))
                record.update(
                    state="completed",
                    exit_code=code,
                    terminal_confirmed=True,
                    capture_complete=True,
                )
            except BaseException as error:
                record.update(
                    state="interrupted",
                    exception=type(error).__name__,
                    terminal_confirmed=False,
                    capture_complete=False,
                )
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                    code = process.wait(
                        timeout=max(0.001, min(5, self.deadline - time.monotonic()))
                    )
                    record.update(exit_code=code, terminal_confirmed=True)
                except BaseException:
                    pass
                raise
            finally:
                record["elapsed_seconds"] = time.monotonic() - started
                print(
                    json.dumps(
                        {
                            "command": number,
                            "argv": argv,
                            "state": record["state"],
                            "exit_code": record.get("exit_code"),
                            "elapsed_seconds": record["elapsed_seconds"],
                        }
                    ),
                    flush=True,
                )
        for name, path in (("stdout", out), ("stderr", err)):
            record[name + "_bytes"] = path.stat().st_size
            record[name + "_sha256"] = sha_file(path)
        require(code == 0, "command failed: " + repr(argv))
        return out.read_bytes()

    def source_identity(self):
        files = {}
        for directory in (".github/rbe-openssh", PACKAGE):
            for path in sorted((SOURCE / directory).rglob("*")):
                if path.is_file():
                    require(not path.is_symlink(), "source symlink rejected")
                    files[str(path.relative_to(SOURCE))] = {
                        "sha256": sha_file(path),
                        "bytes": path.stat().st_size,
                    }
        path = SOURCE / WORKFLOW
        require(
            path.is_file() and not path.is_symlink(),
            "workflow source must be a regular file",
        )
        files[WORKFLOW] = {"sha256": sha_file(path), "bytes": path.stat().st_size}
        digest = hashlib.sha256(
            json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        identity = {
            "kind": "local-source-snapshot",
            "source_files": files,
            "source_snapshot_sha256": digest,
            "repository": REPOSITORY,
            "github_run_id": None,
            "github_commit": None,
        }
        if os.environ.get("GITHUB_ACTIONS") == "true":
            require(
                os.environ["GITHUB_REPOSITORY"] == REPOSITORY
                and workflow_ref_allowed(os.environ),
                "GitHub repository/ref mismatch",
            )
            require(
                os.environ["GITHUB_WORKFLOW_REF"]
                == REPOSITORY + "/" + WORKFLOW + "@" + os.environ["GITHUB_REF"],
                "workflow source mismatch",
            )
            event_name = os.environ["GITHUB_EVENT_NAME"]
            require(
                event_name in ("push", "workflow_dispatch"), "GitHub event mismatch"
            )
            commit = os.environ["GITHUB_SHA"]
            require(
                re.fullmatch("[0-9a-f]{40}", commit) is not None,
                "invalid source commit",
            )
            if event_name == "workflow_dispatch":
                event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
                require(
                    event["inputs"]["source_sha"] == commit, "dispatch source differs"
                )
            for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
                require(
                    re.fullmatch("[1-9][0-9]*", os.environ[key]) is not None,
                    "invalid run identity",
                )
            require(
                self.run(["git", "rev-parse", "HEAD"]).decode().strip() == commit,
                "Git checkout differs",
            )
            require(
                self.run(["git", "status", "--porcelain=v1"]) == b"",
                "Git checkout is dirty",
            )
            identity.update(
                kind="github-workflow",
                github_commit=commit,
                tree=self.run(["git", "rev-parse", "HEAD^{tree}"]).decode().strip(),
                ref=os.environ["GITHUB_REF"],
                workflow=WORKFLOW,
                github_run_id=os.environ["GITHUB_RUN_ID"],
                github_run_attempt=os.environ["GITHUB_RUN_ATTEMPT"],
            )
        return identity

    def build(self):
        require(not self.bytes_only_publication, "bytes-only publisher cannot build")
        identity = self.source_identity()
        lock = json.loads((SOURCE / PACKAGE / "inputs.json").read_text())
        require(
            lock["schema"] == "hepta.rbe-new-baseline.inputs.v1"
            and lock["original_baseline_equivalence"] is False,
            "explicit new baseline input contract required",
        )
        for test in ("helper_regressions.py", "tool_supply_tests.py"):
            self.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    ".github/rbe-openssh/" + test,
                    ".github/rbe-openssh",
                ]
            )
        for test in (
            "guard_tests.py",
            "private_publication_tests.py",
            "rendezvous_tests.py",
            "subprocess_environment_tests.py",
        ):
            self.run([sys.executable, "-B", PACKAGE + "/" + test])
        self.run(["docker", "version"])
        self.run(["docker", "buildx", "version"])
        base = (
            "docker.io/library/ubuntu@"
            + lock["architectures"][self.arch]["ubuntu_manifest"]
        )
        self.run(["docker", "pull", "--platform", "linux/" + self.arch, base])
        baseline = json.loads(self.run(["docker", "image", "inspect", base]))
        require(len(baseline) == 1, "base image identity is ambiguous")
        baseline = baseline[0]
        require(
            any(
                x.endswith("@" + lock["architectures"][self.arch]["ubuntu_manifest"])
                for x in baseline.get("RepoDigests", [])
            ),
            "base manifest digest missing",
        )
        (self.root / "ubuntu-baseline-image.json").write_text(
            json.dumps(baseline, indent=2, sort_keys=True) + "\n"
        )
        self.run(
            [
                "docker",
                "buildx",
                "create",
                "--name",
                self.builder,
                "--driver",
                "docker-container",
                "--driver-opt",
                "image=" + lock["buildkit"]["image"],
                "--driver-opt",
                "env.BUILDKIT_STEP_LOG_MAX_SIZE=-1",
                "--driver-opt",
                "env.BUILDKIT_STEP_LOG_MAX_SPEED=-1",
                "--driver-opt",
                # buildx parses each driver option as CSV, including one argv.
                '"env.GODEBUG=' + GO_TRANSPORT + '"',
                "--driver-opt",
                "memory=2g",
                "--driver-opt",
                "memory-swap=2g",
                "--driver-opt",
                "cpu-period=100000",
                "--driver-opt",
                "cpu-quota=200000",
            ]
        )
        self.created = True
        self.run(["docker", "buildx", "inspect", "--bootstrap", self.builder])
        containers = json.loads(
            self.run(["docker", "inspect", "buildx_buildkit_" + self.builder + "0"])
        )
        require(len(containers) == 1, "builder container identity is ambiguous")
        container = containers[0]
        check_builder_transport(container)
        limits = container["HostConfig"]
        require(
            limits["Memory"] == limits["MemorySwap"] == 2 * 1024**3
            and limits["CpuPeriod"] == 100000
            and limits["CpuQuota"] == 200000,
            "builder resource limits changed",
        )
        require(
            {
                "BUILDKIT_STEP_LOG_MAX_SIZE=-1",
                "BUILDKIT_STEP_LOG_MAX_SPEED=-1",
            }.issubset(set(container["Config"]["Env"])),
            "builder logs can be clipped",
        )
        (self.root / "builder-container.json").write_text(
            json.dumps(container, indent=2, sort_keys=True) + "\n"
        )
        builder_image = self.run(["docker", "image", "inspect", container["Image"]])
        (self.root / "builder-image.json").write_bytes(builder_image)
        labels = {
            "org.opencontainers.image.source": "https://github.com/" + REPOSITORY,
            "io.hepta.baseline.contract": lock["baseline_id"],
            "io.hepta.identity.kind": identity["kind"],
            "io.hepta.source.snapshot": identity["source_snapshot_sha256"],
        }
        if identity["kind"] == "github-workflow":
            labels.update(
                {
                    "org.opencontainers.image.revision": identity["github_commit"],
                    "io.hepta.source.tree": identity["tree"],
                    "io.hepta.source.run": identity["github_run_id"]
                    + "-"
                    + identity["github_run_attempt"],
                }
            )
        argv = [
            "docker",
            "buildx",
            "build",
            "--builder",
            self.builder,
            "--progress",
            "plain",
            "--platform",
            "linux/" + self.arch,
            "--no-cache",
            "--provenance=false",
            "--sbom=false",
            "--output",
            "type=oci,dest=" + str(self.root / "image.oci.tar"),
            "--file",
            PACKAGE + "/Dockerfile",
        ]
        for key, value in labels.items():
            argv.extend(["--label", key + "=" + value])
        argv.append(".")
        self.run(argv)
        for record in self.commands:
            for name in ("stdout", "stderr"):
                require(
                    b"[output clipped" not in (self.root / record[name]).read_bytes(),
                    "build evidence was clipped",
                )
        result = verify(self.root, SOURCE, self.arch, identity, baseline, labels)
        self.remaining()
        (self.root / "verification-input.json").write_text(
            json.dumps(
                {
                    "schema": "hepta.rbe-new-baseline.verification-candidate.v1",
                    "identity": identity,
                    "architecture": self.arch,
                    "labels": labels,
                },
                sort_keys=True,
            )
            + "\n"
        )
        checks = json.loads(
            self.run(
                [
                    sys.executable,
                    "-B",
                    PACKAGE + "/verification_regressions.py",
                    str(SOURCE),
                    str(self.root),
                ]
            )
        )
        require(
            checks["tests_run"] == 8 and checks["failures"] == checks["errors"] == 0,
            "actual OCI tamper regressions failed",
        )
        self.remaining()
        result.update(
            verified_go_transport={
                "docker_client": self.environment["GODEBUG"],
                "buildkit_container": GO_TRANSPORT,
                "tls_certificate_verification_policy_changed": False,
            },
            verifier_regressions_passed=True,
            ubuntu_baseline_file_sha256=sha_file(
                self.root / "ubuntu-baseline-image.json"
            ),
            deadline_unix=self.deadline_unix,
            oci_archive={
                "file": "image.oci.tar",
                "bytes": (self.root / "image.oci.tar").stat().st_size,
                "sha256": sha_file(self.root / "image.oci.tar"),
            },
        )
        return result


def main():
    require(
        len(sys.argv) == 3 and sys.argv[1] in ("amd64", "arm64"),
        "architecture and new evidence directory required",
    )
    root = Path(sys.argv[2]).resolve()
    attempt = Attempt(sys.argv[1], root)
    result, error, cleanup_error = None, None, None

    def expired(signum, frame):
        raise TimeoutError("original 1200-second image deadline exhausted")

    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(
        signal.ITIMER_REAL, max(0.001, attempt.deadline - time.monotonic())
    )
    try:
        result = attempt.build()
    except BaseException as caught:
        error = {
            "type": type(caught).__name__,
            "message": str(caught),
            "traceback": traceback.format_exc(),
        }
    finally:
        if attempt.created:
            try:
                attempt.run(
                    ["docker", "buildx", "rm", "--force", attempt.builder], cleanup=True
                )
            except BaseException as caught:
                cleanup_error = {"type": type(caught).__name__, "message": str(caught)}
        signal.setitimer(signal.ITIMER_REAL, 0)
    success = (
        result is not None
        and error is None
        and cleanup_error is None
        and time.monotonic() <= attempt.deadline
    )
    receipt = {
        "schema": "hepta.rbe-new-baseline.attempt.v1",
        "status": (
            "new-baseline-image-only-qualified" if success else "failed-not-qualified"
        ),
        "architecture": attempt.arch,
        "requested_go_transport": GO_TRANSPORT,
        "started_unix": attempt.started_unix,
        "deadline_unix": attempt.deadline_unix,
        "elapsed_seconds": time.monotonic() - attempt.started,
        "commands": attempt.commands,
        "exception": error,
        "cleanup_exception": cleanup_error,
        "original_tests_qualified": False,
        "original_baseline_equivalence": False,
        "registry_write_attempted": False,
        "consumer_digest_changed": False,
        "qualification": result if success else None,
    }
    (root / "receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    )
    if success:
        (root / "qualification.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n"
        )
    print(
        json.dumps(
            {
                "evidence": str(root),
                "status": receipt["status"],
                "error": error,
                "cleanup_error": cleanup_error,
            }
        ),
        flush=True,
    )
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
