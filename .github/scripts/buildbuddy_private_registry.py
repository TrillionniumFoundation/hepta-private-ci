#!/usr/bin/env python3
"""Keep private RBE credentials outside Bazel argv, environment, and logs.

The workflow must first qualify the exact private image and its reader token.
This module transports those credentials; it does not certify image contents,
change platform pins, grant registry access, or replace the operator test gate.
The opt-in covers this carrier's qualification. Existing broad CI workflows
must retain their current event and secret policy until separately reviewed.
"""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import time

from buildbuddy_registry_credential_helper import IMAGE, SECRET_KEYS, checked_value


REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
CARRIER = "integration/rust-consolidation-20261205-batch70-reviewed-runtime"
REFS = {
    "refs/heads/main",
    "refs/heads/codex/rbe-baseline-v2-20261205",
    "refs/heads/integration/rust-consolidation-20261205-batch70-reviewed-runtime",
}
PUBLIC_ENVIRONMENT = {
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TMPDIR",
    "TMP",
    "TEMP",
    "CARGO_HOME",
    "RUSTUP_HOME",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "GITHUB_ACTIONS",
    "GITHUB_REPOSITORY",
    "GITHUB_REF",
    "GITHUB_SHA",
    "GITHUB_EVENT_NAME",
    "GITHUB_EVENT_PATH",
    "GITHUB_HEAD_REF",
    "GITHUB_BASE_REF",
    "GITHUB_WORKSPACE",
    "GITHUB_RUN_ID",
    "GITHUB_RUN_ATTEMPT",
    "GITHUB_SERVER_URL",
    "GITHUB_API_URL",
    "RUNNER_OS",
    "RUNNER_ARCH",
    "RUNNER_TEMP",
    "RUNNER_TOOL_CACHE",
    "BAZEL_OUTPUT_USER_ROOT",
    "BAZEL_REPOSITORY_CACHE",
    "BAZEL_REPO_CONTENTS_CACHE",
    "CODEX_BAZEL_BIN",
    "HEPTA_RBE_PRIVATE_REGISTRY",
    "HEPTA_RBE_PRIVATE_IMAGE",
    "HEPTA_RBE_SOURCE_SHA",
}
AUTH_OPTIONS = {
    "--remote_header",
    "--remote_cache_header",
    "--remote_exec_header",
    "--bes_header",
    "--credential_helper",
    "--google_credentials",
}


def enabled(environment):
    return environment.get("HEPTA_RBE_PRIVATE_REGISTRY") == "true"


def source_parents(environment):
    """Accept only this repository's reviewed refs or its carrier merge event."""
    event_name = environment.get("GITHUB_EVENT_NAME")
    if event_name in {"push", "workflow_dispatch"}:
        if environment.get("GITHUB_REF") not in REFS:
            raise ValueError("private RBE source ref is outside qualification scope")
        return None
    if event_name != "pull_request":
        raise ValueError("private RBE workflow event is outside qualification scope")
    try:
        with Path(environment["GITHUB_EVENT_PATH"]).open("rb") as stream:
            raw = stream.read(1048577)
        if len(raw) > 1048576:
            raise ValueError("event exceeds bound")
        event = json.loads(raw)
        number, pull = event["number"], event["pull_request"]
        head, base = pull["head"], pull["base"]
        if (
            type(number) is not int
            or number <= 0
            or environment.get("GITHUB_REF") != f"refs/pull/{number}/merge"
            or environment.get("GITHUB_HEAD_REF") != CARRIER
            or environment.get("GITHUB_BASE_REF") != "main"
            or head["ref"] != CARRIER
            or base["ref"] != "main"
            or head["repo"]["full_name"] != REPOSITORY
            or head["repo"]["fork"] is not False
            or base["repo"]["full_name"] != REPOSITORY
            or not re.fullmatch("[0-9a-f]{40}", head["sha"])
            or not re.fullmatch("[0-9a-f]{40}", base["sha"])
        ):
            raise ValueError("untrusted pull request")
        return base["sha"], head["sha"]
    except (OSError, KeyError, TypeError, ValueError):
        raise ValueError("private RBE carrier pull request is not authorized") from None


def validate(arguments, environment):
    """Require the reviewed repository's explicit Linux qualification context."""
    if (
        os.name != "posix"
        or environment.get("RUNNER_OS") != "Linux"
        or environment.get("GITHUB_ACTIONS") != "true"
        or environment.get("GITHUB_REPOSITORY") != REPOSITORY
        or not re.fullmatch("[0-9a-f]{40}", environment.get("GITHUB_SHA", ""))
        or environment.get("HEPTA_RBE_SOURCE_SHA") != environment.get("GITHUB_SHA")
        or not IMAGE.fullmatch(environment.get("HEPTA_RBE_PRIVATE_IMAGE", ""))
        or environment.get("CODEX_BAZEL_CI_RUNNER_EXECUTION") == "true"
    ):
        raise ValueError("private RBE workflow context is not authorized")
    source_parents(environment)
    credentials = {name: checked_value(environment, name) for name in SECRET_KEYS}
    username = checked_value(credentials, "HEPTA_RBE_REGISTRY_USERNAME", maximum=128)
    if ":" in username:
        raise ValueError("private RBE registry identity is invalid")
    options = arguments[: arguments.index("--")] if "--" in arguments else arguments
    if any(argument.split("=", 1)[0] in AUTH_OPTIONS for argument in options):
        raise ValueError("private RBE authentication has one credential owner")
    # Reject accidental token interpolation before constructing the child argv.
    secrets = [
        credentials["BUILDBUDDY_API_KEY"],
        credentials["HEPTA_RBE_REGISTRY_PASSWORD"],
    ]
    if any(secret in argument for secret in secrets for argument in arguments):
        raise ValueError("credential values must not enter Bazel arguments")
    return credentials


def helper_argument(arguments, environment):
    validate(arguments, environment)
    helper = (
        Path(__file__).with_name("buildbuddy_registry_credential_helper.py").resolve()
    )
    if not helper.is_file() or not os.access(helper, os.X_OK):
        raise ValueError("private RBE credential helper is not executable")
    return "--credential_helper=remote.buildbuddy.io=" + str(helper)


@contextmanager
def credential_environment(arguments, environment):
    credentials = validate(arguments, environment)
    child = {
        key: value for key, value in environment.items() if key in PUBLIC_ENVIRONMENT
    }
    child["GIT_NO_LAZY_FETCH"] = "1"
    if any(
        secret in value
        for secret in (
            credentials["BUILDBUDDY_API_KEY"],
            credentials["HEPTA_RBE_REGISTRY_PASSWORD"],
        )
        for value in child.values()
    ):
        raise ValueError("credential values must not enter the Bazel environment")
    # Check the executed checkout before creating credential material. No token
    # is supplied to Git, and no mutable branch name substitutes for its SHA.
    workspace = Path(environment.get("GITHUB_WORKSPACE", "")).resolve()
    if not Path(__file__).resolve().is_relative_to(workspace):
        raise ValueError("private RBE helper is outside the reviewed checkout")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=workspace,
        env=child,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if head.returncode or head.stdout.strip() != environment["HEPTA_RBE_SOURCE_SHA"]:
        raise ValueError("private RBE checkout differs from the reviewed source")
    expected_parents = source_parents(environment)
    if expected_parents is not None:
        # Read the actual commit object so a normal depth-one Actions checkout
        # can prove its merge parents without fetching or trusting a ref label.
        commit = subprocess.run(
            ["git", "cat-file", "commit", "HEAD"],
            cwd=workspace,
            env=child,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        parents = [
            line.removeprefix("parent ")
            for line in commit.stdout.split("\n\n", 1)[0].splitlines()
            if line.startswith("parent ")
        ]
        if commit.returncode or len(parents) != 2 or parents != list(expected_parents):
            raise ValueError("private RBE merge parents differ from the carrier event")
    clean = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=workspace,
        env=child,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if clean.returncode or clean.stdout:
        raise ValueError("private RBE checkout is not clean")
    with tempfile.TemporaryDirectory(prefix="hepta-bazel-credentials-") as directory:
        path = Path(directory) / "credentials.json"
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            json.dump(
                {"schema": "hepta.buildbuddy.credentials.v1", **credentials}, stream
            )
        child["HEPTA_RBE_CREDENTIAL_FILE"] = str(path)
        yield child


def run_bazel(command, environment):
    """Retire the owned child before the credential context removes its file."""
    process = subprocess.Popen(command, env=environment, start_new_session=True)
    interrupted, deadline = None, None

    def forward(signum, frame):
        nonlocal interrupted, deadline
        if interrupted is None:
            interrupted, deadline = signum, time.monotonic() + 10
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            pass

    previous = {
        signum: signal.signal(signum, forward)
        for signum in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        while True:
            try:
                code = process.wait(timeout=1)
                return (
                    128 + interrupted
                    if interrupted is not None
                    else (128 - code if code < 0 else code)
                )
            except subprocess.TimeoutExpired:
                if deadline is not None and time.monotonic() >= deadline:
                    os.killpg(process.pid, signal.SIGKILL)
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
