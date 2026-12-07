#!/usr/bin/python3
"""Fail closed unless GitHub confirms this exact package remains private."""

import hashlib
import json
import os
import time
import urllib.error
import urllib.request

from common import REPOSITORY, require
from publish_image import NoRedirect

OWNER = "TrillionniumFoundation"
PACKAGE_NAME = "hepta-rbe-openssh"
METADATA_PATH = "/orgs/" + OWNER + "/packages/container/" + PACKAGE_NAME
METADATA_URL = "https://api.github.com" + METADATA_PATH


def validate_package_metadata(status, body, *, allow_missing):
    if status == 404:
        message = body.get("message", "").lower().rstrip(".")
        require(
            allow_missing and message in ("not found", "package not found"),
            "private package visibility is not confirmed",
        )
        # GitHub documents private as the first-publication default for an
        # organization's package. This is only permission to attempt creation;
        # a real post-publication GET must still confirm private visibility.
        # https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility
        return {
            "state": "not-found",
            "visibility_confirmed": False,
            "first_publication_default": "private",
        }
    require(status == 200, "package metadata authority was not established")
    require(
        body.get("visibility") == "private",
        "package is not private; refuse registry write or consumption",
    )
    require(
        body.get("name") == PACKAGE_NAME
        and body.get("package_type") == "container"
        and (body.get("owner") or {}).get("login", "").lower() == OWNER.lower()
        and (body.get("repository") or {}).get("full_name") == REPOSITORY,
        "package owner, name, type or linked repository differs",
    )
    require(
        type(body.get("id")) is int and body["id"] > 0, "package identity is missing"
    )
    return {
        "state": "private",
        "visibility_confirmed": True,
        "visibility": "private",
        "package_id": body["id"],
        "owner": OWNER,
        "name": PACKAGE_NAME,
        "repository": REPOSITORY,
    }


class PackageMetadata:
    def __init__(self, attempt):
        self.attempt = attempt
        self.requests = attempt.state.setdefault("package_metadata_requests", [])

    def read(self, *, purpose, allow_missing):
        record = {
            "purpose": purpose,
            "method": "GET",
            "path": METADATA_PATH,
            "state": "requested",
        }
        self.requests.append(record)
        token = os.environ["GITHUB_TOKEN"]
        require(
            token and "\n" not in token and "\r" not in token,
            "missing ephemeral package token",
        )
        request = urllib.request.Request(
            METADATA_URL,
            headers={
                "Authorization": "Bearer " + token,
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "Accept-Encoding": "identity",
                "User-Agent": "hepta-rbe-private-baseline-qualification",
            },
        )
        try:
            try:
                response = urllib.request.build_opener(NoRedirect()).open(
                    request, timeout=min(30, self.attempt.remaining())
                )
            except urllib.error.HTTPError as error:
                response = error
            with response:
                raw = response.read(1024 * 1024 + 1)
                require(len(raw) <= 1024 * 1024, "package metadata exceeds bound")
                require(
                    response.headers.get("Content-Encoding", "identity") == "identity",
                    "package metadata encoding changed",
                )
                record.update(
                    state="completed",
                    http_status=response.status,
                    response_bytes=len(raw),
                    response_sha256=hashlib.sha256(raw).hexdigest(),
                )
                # Authentication failures and redirects are never treated as a
                # missing package, even if a response body resembles a 404.
                require(
                    response.status in (200, 404),
                    "package metadata authority was not established",
                )
                result = validate_package_metadata(
                    response.status, json.loads(raw), allow_missing=allow_missing
                )
                record["result"] = result
                self.attempt.remaining()
                return result
        except BaseException as error:
            record["exception_type"] = type(error).__name__
            raise

    def confirm_after_publication(self):
        # Only metadata reads can be retried for brief API propagation delay.
        # These reads consume the existing build deadline; no write is retried.
        for delay in (0, 0.25, 0.75):
            require(
                self.attempt.remaining() > delay, "original image deadline exhausted"
            )
            if delay:
                time.sleep(delay)
            result = self.read(
                purpose="post-publication-private-check", allow_missing=True
            )
            if result["state"] == "private":
                return result
        raise RuntimeError("published package private visibility was not confirmed")
