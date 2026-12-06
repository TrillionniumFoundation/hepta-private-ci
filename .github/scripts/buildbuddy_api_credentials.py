#!/usr/bin/env python3
"""Transport a POSIX Bazel invocation's scoped API key through a private pipe."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
import urllib.parse

from buildbuddy_private_registry import AUTH_OPTIONS
from buildbuddy_registry_credential_helper import (
    SECRET_KEYS,
    checked_value,
    read_credentials,
)


HOSTS = {"remote.buildbuddy.io", "openai.buildbuddy.io"}
SCHEMA = "hepta.buildbuddy.api-credentials.v1"


def batch_startup_args(arguments):
    """A fresh batch JVM cannot reuse a previous invocation's credential cache."""
    options = arguments[: arguments.index("--")] if "--" in arguments else arguments
    if any(
        argument.split("=", 1)[0] == "--nobatch"
        or (argument.startswith("--batch=") and argument != "--batch=true")
        for argument in options
    ):
        raise ValueError("authenticated Bazel requires an isolated batch process")
    command_index = next(
        (
            index
            for index, argument in enumerate(arguments)
            if not argument.startswith("-")
        ),
        len(arguments),
    )
    return (
        []
        if any(
            argument in {"--batch", "--batch=true"}
            for argument in arguments[:command_index]
        )
        else ["--batch"]
    )


def validate_inputs(arguments, environment, host):
    if host not in HOSTS:
        raise ValueError("unsupported BuildBuddy origin")
    key = checked_value(environment, "BUILDBUDDY_API_KEY")
    options = arguments[: arguments.index("--")] if "--" in arguments else arguments
    if any(argument.split("=", 1)[0] in AUTH_OPTIONS for argument in options):
        raise ValueError("BuildBuddy authentication has one credential owner")
    if any(key in argument for argument in arguments):
        raise ValueError("credential values must not enter Bazel arguments")
    batch_startup_args(arguments)
    return key


def helper_argument(arguments, environment, host):
    validate_inputs(arguments, environment, host)
    helper = Path(__file__).resolve()
    if not helper.is_file() or not os.access(helper, os.X_OK):
        raise ValueError("BuildBuddy credential helper is not executable")
    return f"--credential_helper={host}={helper}"


@contextmanager
def credential_environment(arguments, environment, host):
    """Own a private credential file until the batch process has terminated."""
    if os.name != "posix":
        raise ValueError("private API credential files require POSIX ownership")
    helper_argument(arguments, environment, host)
    key = checked_value(environment, "BUILDBUDDY_API_KEY")
    child = {
        name: value for name, value in environment.items() if name not in SECRET_KEYS
    }
    secrets = [key]
    if environment.get("HEPTA_RBE_REGISTRY_PASSWORD"):
        secrets.append(environment["HEPTA_RBE_REGISTRY_PASSWORD"])
    if any(secret in value for secret in secrets for value in child.values()):
        raise ValueError("credential values must not enter the Bazel environment")
    with tempfile.TemporaryDirectory(prefix="hepta-bazel-api-") as directory:
        path = Path(directory) / "credentials.json"
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            json.dump(
                {"schema": SCHEMA, "host": host, "BUILDBUDDY_API_KEY": key}, stream
            )
        child["HEPTA_RBE_CREDENTIAL_FILE"] = str(path)
        yield child


def response(request, environment):
    if not isinstance(request, dict) or not isinstance(request.get("uri"), str):
        raise ValueError("invalid credential helper request")
    credentials = read_credentials(
        environment, schema=SCHEMA, fields=("host", "BUILDBUDDY_API_KEY")
    )
    return response_headers(request, credentials)


def response_headers(request, credentials):
    if not isinstance(request, dict) or not isinstance(request.get("uri"), str):
        raise ValueError("invalid credential helper request")
    host = credentials.get("host")
    uri = urllib.parse.urlsplit(request["uri"])
    if (
        host not in HOSTS
        or len(request["uri"]) > 4096
        or uri.scheme not in ("https", "grpcs")
        or uri.hostname != host
        or uri.port not in (None, 443)
        or uri.username is not None
        or uri.password is not None
        or uri.query
        or uri.fragment
        or not uri.path.startswith("/")
    ):
        raise ValueError("credential helper origin is outside its scope")
    return {
        "headers": {
            "x-buildbuddy-api-key": [checked_value(credentials, "BUILDBUDDY_API_KEY")]
        }
    }


def main():
    try:
        if sys.argv[1:] != ["get"]:
            raise ValueError("only the get command is supported")
        raw = sys.stdin.buffer.read(16385)
        if len(raw) > 16384:
            raise ValueError("credential helper input exceeds bound")
        encoded = json.dumps(
            response(json.loads(raw), os.environ), separators=(",", ":")
        )
    except (KeyError, TypeError, ValueError, UnicodeError, OSError):
        print("BuildBuddy credential request refused.", file=sys.stderr)
        return 1
    sys.stdout.write(encoded + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
