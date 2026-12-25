"""Bounded, read-only observations of open pull-request reference dependencies."""

import json
import os
import re
import urllib.request


class PullRequestObservationError(ValueError):
    """An incomplete or malformed observation cannot authorize ref retirement."""


def normalize_pull_requests(records: list, repository: str) -> list[dict]:
    if not isinstance(records, list) or len(records) > 20_000:
        raise PullRequestObservationError("Missing or excessive pull-request inventory")
    result = {}
    for record in records:
        if not isinstance(record, dict) or record.get("state") != "open":
            raise PullRequestObservationError("Expected an open pull-request record")
        if "head" in record:
            try:
                head, base = record["head"], record["base"]
                item = {
                    "number": record["number"],
                    "state": "open",
                    "head_ref": head["ref"],
                    "head_sha": head["sha"],
                    "head_repo": (head.get("repo") or {}).get("full_name"),
                    "base_ref": base["ref"],
                    "base_sha": base["sha"],
                    "base_repo": base["repo"]["full_name"],
                }
            except (AttributeError, KeyError, TypeError) as error:
                raise PullRequestObservationError("Incomplete pull-request reference") from error
        else:
            item = {
                key: record.get(key)
                for key in ("number", "state", "head_ref", "head_sha", "head_repo", "base_ref", "base_sha")
            }
            item["base_repo"] = record.get("base_repo", repository)
        number = item["number"]
        if type(number) is not int or number < 1 or number in result:
            raise PullRequestObservationError("Invalid or repeated pull-request number")
        if item["head_repo"] is not None and not isinstance(item["head_repo"], str):
            raise PullRequestObservationError("Invalid pull-request head repository")
        if item["base_repo"] != repository:
            raise PullRequestObservationError("Pull request belongs to another repository")
        for side in ("head", "base"):
            if not isinstance(item[f"{side}_ref"], str) or not item[f"{side}_ref"]:
                raise PullRequestObservationError("Missing pull-request branch name")
            if (
                not isinstance(item[f"{side}_sha"], str)
                or re.fullmatch(r"[0-9a-f]{40}", item[f"{side}_sha"]) is None
            ):
                raise PullRequestObservationError("Missing pull-request commit identity")
        result[number] = item
    return [result[number] for number in sorted(result)]


def observe_pull_requests(repository: str) -> list[dict]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "hepta-branch-retirement",
    }
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    records = []
    for page in range(1, 201):
        url = f"https://api.github.com/repos/{repository}/pulls?state=open&per_page=100&page={page}"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read(8 * 1024 * 1024 + 1)
        if len(payload) > 8 * 1024 * 1024:
            raise PullRequestObservationError("Pull-request page exceeds observation bound")
        batch = json.loads(payload)
        if not isinstance(batch, list) or len(batch) > 100:
            raise PullRequestObservationError("Unexpected pull-request page")
        records.extend(batch)
        if len(batch) < 100:
            return normalize_pull_requests(records, repository)
    raise PullRequestObservationError("Pull-request pagination did not terminate within its bound")


def pull_request_references(records: list[dict], repository: str) -> dict[str, list[dict]]:
    references = {}
    for record in normalize_pull_requests(records, repository):
        for side in ("head", "base"):
            if record[f"{side}_repo"] == repository:
                references.setdefault(record[f"{side}_ref"], []).append(
                    {"number": record["number"], "role": side}
                )
    return references
