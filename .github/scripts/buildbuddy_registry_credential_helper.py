#!/usr/bin/env python3
"""Supply scoped BuildBuddy credentials through Bazel's private helper pipe."""

import datetime
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import urllib.parse


HOST = "remote.buildbuddy.io"
EXECUTION_SERVICE = "/build.bazel.remote.execution.v2.Execution"
IMAGE = re.compile(
    r"ghcr\.io/trillionniumfoundation/hepta-rbe-openssh@sha256:[0-9a-f]{64}\Z"
)
SECRET_KEYS = (
    "BUILDBUDDY_API_KEY",
    "HEPTA_RBE_REGISTRY_USERNAME",
    "HEPTA_RBE_REGISTRY_PASSWORD",
)


def read_credentials(
    environment, *, schema="hepta.buildbuddy.credentials.v1", fields=SECRET_KEYS
):
    """Read an owned 0600 file inside an owned 0700 temporary directory.

    Bazel records its client environment in BEP and Java logs, so credential
    values must never enter that environment. Only this private file's path
    crosses the Bazel boundary. The caller owns and removes its lifetime.
    """
    if os.name != "posix" or any(key in environment for key in SECRET_KEYS):
        raise ValueError("credential values must not enter the Bazel environment")
    path = Path(environment.get("HEPTA_RBE_CREDENTIAL_FILE", ""))
    if not path.is_absolute():
        raise ValueError("credential file path must be absolute")
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(parent)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise ValueError("credential directory is not private")
        descriptor = os.open(
            path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent
        )
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_nlink != 1
            ):
                raise ValueError("credential file is not private")
            raw = stream.read(16385)
    finally:
        os.close(parent)
    if len(raw) > 16384:
        raise ValueError("credential file exceeds bound")
    credentials = json.loads(raw)
    if (
        not isinstance(credentials, dict)
        or credentials.get("schema") != schema
        or set(credentials) - {"schema", *fields}
    ):
        raise ValueError("credential file schema is invalid")
    return credentials


def checked_value(environment, name, *, maximum=8192):
    value = environment.get(name)
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= maximum
        or any(not 33 <= ord(character) <= 126 for character in value)
    ):
        raise ValueError("credential input is unavailable or invalid")
    return value


def response(request, environment, *, now=None):
    """Return credentials only for the exact TLS BuildBuddy origin.

    Registry credentials are needed only by Execution RPCs. Cache, downloader,
    capabilities and BES requests receive only the existing BuildBuddy API key.
    The workflow must provide an independent package-read token after verifying
    the reviewed private image; this helper cannot mint or broaden its scope.
    """
    if not isinstance(request, dict) or not isinstance(request.get("uri"), str):
        raise ValueError("invalid credential helper request")
    uri = urllib.parse.urlsplit(request["uri"])
    if (
        len(request["uri"]) > 4096
        or uri.scheme not in ("https", "grpcs")
        or uri.hostname != HOST
        or uri.port not in (None, 443)
        or uri.username is not None
        or uri.password is not None
        or uri.query
        or uri.fragment
        or not uri.path.startswith("/")
    ):
        raise ValueError("credential helper origin is outside its scope")

    if environment.get("HEPTA_RBE_PRIVATE_REGISTRY") != "true" or not IMAGE.fullmatch(
        environment.get("HEPTA_RBE_PRIVATE_IMAGE", "")
    ):
        raise ValueError("reviewed private-image mode is not configured")

    credentials = read_credentials(environment)
    headers = {
        "x-buildbuddy-api-key": [checked_value(credentials, "BUILDBUDDY_API_KEY")]
    }
    if uri.path in (
        EXECUTION_SERVICE,
        EXECUTION_SERVICE + "/Execute",
        EXECUTION_SERVICE + "/WaitExecution",
    ):
        user = checked_value(credentials, "HEPTA_RBE_REGISTRY_USERNAME", maximum=128)
        if ":" in user:
            raise ValueError("registry username is invalid")
        headers.update(
            {
                "x-buildbuddy-platform.container-registry-username": [user],
                "x-buildbuddy-platform.container-registry-password": [
                    checked_value(credentials, "HEPTA_RBE_REGISTRY_PASSWORD")
                ],
            }
        )

    expires = datetime.datetime.fromtimestamp(
        (time.time() if now is None else now) + 60, datetime.timezone.utc
    )
    return {
        "headers": headers,
        "expires": expires.isoformat(timespec="seconds").replace("+00:00", "Z"),
    }


def main():
    try:
        if sys.argv[1:] != ["get"]:
            raise ValueError("only the get command is supported")
        raw = sys.stdin.buffer.read(16385)
        if len(raw) > 16384:
            raise ValueError("credential helper input exceeds bound")
        result = response(json.loads(raw), os.environ)
        encoded = json.dumps(result, separators=(",", ":")) + "\n"
    except (KeyError, TypeError, ValueError, UnicodeError, OSError):
        # Bazel may include helper stderr in its logs. Do not echo the request,
        # environment, response, token or exception text on this error path.
        print("BuildBuddy credential request refused.", file=sys.stderr)
        return 1

    # Bazel reads this pipe as credentials; it is never a retained test log.
    sys.stdout.write(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
