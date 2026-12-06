#!/usr/bin/env python3
"""Native Windows API transport candidate; explicit qualification opt-in only."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys

import buildbuddy_api_credentials as api
from buildbuddy_windows_security import WindowsSecurity


QUALIFICATION_FLAG = "HEPTA_BUILDBUDDY_WINDOWS_HELPER"
PYTHON_PATH = "HEPTA_BUILDBUDDY_PYTHON"


def helper_argument(arguments, environment, host):
    api.validate_inputs(arguments, environment, host)
    helper = Path(__file__).with_suffix(".cmd").resolve()
    if not helper.is_file():
        raise ValueError("Windows credential launcher is unavailable")
    return f"--credential_helper={host}={helper}"


@contextmanager
def credential_environment(arguments, environment, host):
    if os.name != "nt" or environment.get(QUALIFICATION_FLAG) != "true":
        raise ValueError("native Windows qualification opt-in is required")
    helper_argument(arguments, environment, host)
    key = api.validate_inputs(arguments, environment, host)
    child = {
        name: value
        for name, value in environment.items()
        if name.upper() not in api.SECRET_KEYS
    }
    secrets = [
        value
        for name, value in environment.items()
        if name.upper() in {"BUILDBUDDY_API_KEY", "HEPTA_RBE_REGISTRY_PASSWORD"}
        and value
    ]
    if any(secret in value for secret in secrets for value in child.values()):
        raise ValueError("credential values must not enter the Bazel environment")
    child[PYTHON_PATH] = sys.executable
    credentials = json.dumps(
        {"schema": api.SCHEMA, "host": host, "BUILDBUDDY_API_KEY": key}
    ).encode()
    with WindowsSecurity().credential_file(credentials) as path:
        child["HEPTA_RBE_CREDENTIAL_FILE"] = str(path)
        yield child


def response(request, environment):
    if environment.get(QUALIFICATION_FLAG) != "true" or any(
        name.upper() in api.SECRET_KEYS for name in environment
    ):
        raise ValueError("credential values must not enter the Bazel environment")
    credentials = json.loads(
        WindowsSecurity().read_file(environment.get("HEPTA_RBE_CREDENTIAL_FILE", ""))
    )
    if (
        not isinstance(credentials, dict)
        or credentials.get("schema") != api.SCHEMA
        or set(credentials) != {"schema", "host", "BUILDBUDDY_API_KEY"}
    ):
        raise ValueError("credential file schema is invalid")
    return api.response_headers(request, credentials)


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
