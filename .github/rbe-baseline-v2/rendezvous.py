#!/usr/bin/python3
"""Admit sequenced isolated roles without creating or resetting image time."""

from datetime import datetime
import json
import os
from pathlib import Path
import sys
import time
import urllib.request

from build import BRANCH, DISPATCH_BRANCH, REPOSITORY, WORKFLOW, workflow_ref_allowed
from common import json_write, require
from publish_image import NoRedirect

ROLE_NAMES = {
    "build": "Native new baseline image",
    "publish": "Publish exact new baseline privately",
    "consume": "Verify separate package reader",
}
WAIT_STEPS = {
    "publish": "Wait for this architecture's successful native build",
    "consume": "Wait for this architecture's successful publication",
}
JOB_SECONDS = 21 * 60
IMAGE_SECONDS = 1200


def identity(environment):
    require(
        environment.get("GITHUB_ACTIONS") == "true"
        and environment.get("GITHUB_REPOSITORY") == REPOSITORY
        and workflow_ref_allowed(environment)
        and environment.get("GITHUB_WORKFLOW_REF")
        == REPOSITORY + "/" + WORKFLOW + "@" + environment.get("GITHUB_REF", ""),
        "coordination requires the exact reviewed workflow",
    )
    for name in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        value = environment[name]
        require(
            value.isascii() and value.isdecimal() and int(value) > 0,
            "invalid workflow run identity",
        )
    commit = environment["GITHUB_SHA"]
    require(
        len(commit) == 40 and all(c in "0123456789abcdef" for c in commit),
        "invalid workflow source",
    )
    return {
        "run_id": environment["GITHUB_RUN_ID"],
        "attempt": environment["GITHUB_RUN_ATTEMPT"],
        "source_sha": commit,
    }


def role_job(jobs, role, arch):
    name = ROLE_NAMES[role] + " (" + arch + ")"
    matches = [job for job in jobs if job["name"] == name]
    require(len(matches) <= 1, "ambiguous isolated role")
    return matches[0] if matches else None


def remaining(job, now):
    started = datetime.fromisoformat(job["started_at"].replace("Z", "+00:00"))
    elapsed = now - started.timestamp()
    require(elapsed >= 0, "isolated role clock is ahead of observer")
    return JOB_SECONDS - elapsed


def allocated(job):
    return (
        job.get("status") == "in_progress"
        and type(job.get("runner_id")) is int
        and job["runner_id"] > 0
        and isinstance(job.get("runner_name"), str)
        and bool(job["runner_name"])
        and type(job.get("steps")) is list
    )


def ready(jobs, arch, now):
    roles = {name: role_job(jobs, name, arch) for name in ROLE_NAMES}
    builder = roles["build"]
    if builder is None or not allocated(builder):
        if builder and builder["status"] == "completed":
            raise RuntimeError("native build ended before coordination")
        return False
    require(
        remaining(builder, now) >= IMAGE_SECONDS + 5,
        "native build cannot retain the original image budget",
    )
    # The exact workflow uses same-architecture needs chains. A downstream job
    # may not appear in the API until it becomes runnable; no runner is reserved
    # for it. Its eventual queue delay still consumes the build receipt's one
    # absolute 1200-second deadline, checked by unchanged handoff_budget().
    for name in ("publish", "consume"):
        job = roles[name]
        require(
            job is None
            or (
                job.get("status") in ("queued", "pending", "waiting")
                and type(job.get("runner_id")) is int
                and job["runner_id"] == 0
                and job.get("runner_name") == ""
                and type(job.get("steps")) is list
                and not job["steps"]
            ),
            "downstream role started or ended before native build: " + name,
        )
    return True


def artifact_name(role, arch, context):
    prefix = (
        "hepta-rbe-new-baseline" if role == "build" else "hepta-rbe-private-publish"
    )
    return "-".join(
        (prefix, arch, context["source_sha"], context["run_id"], context["attempt"])
    )


def available(jobs, artifacts, producer, arch, context):
    job = role_job(jobs, producer, arch)
    if job is None or job["status"] != "completed":
        return False
    require(job["conclusion"] == "success", "native producer did not succeed")
    name = artifact_name(producer, arch, context)
    matches = [item for item in artifacts if item["name"] == name]
    require(len(matches) <= 1, "ambiguous exact source artifact")
    if not matches:
        return False
    item = matches[0]
    require(
        item["expired"] is False
        and type(item["id"]) is int
        and item["id"] > 0
        and type(item["size_in_bytes"]) is int
        and item["size_in_bytes"] > 0,
        "exact source artifact is not available",
    )
    return True


class Actions:
    def __init__(self, context):
        self.context = context
        self.prefix = (
            "https://api.github.com/repos/"
            + REPOSITORY
            + "/actions/runs/"
            + context["run_id"]
        )
        self.attempt = context["attempt"]
        token = os.environ["GITHUB_TOKEN"]
        require(token and "\n" not in token and "\r" not in token, "missing read token")
        self.headers = {
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def read(self, suffix):
        request = urllib.request.Request(self.prefix + suffix, headers=self.headers)
        with urllib.request.build_opener(NoRedirect()).open(
            request, timeout=15
        ) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
        require(len(raw) <= 4 * 1024 * 1024, "coordination metadata exceeds bound")
        return json.loads(raw)

    def jobs(self):
        result = self.read("/attempts/" + self.attempt + "/jobs?per_page=100")
        require(
            result["total_count"] == len(result["jobs"]) <= 100,
            "isolated role list is incomplete",
        )
        expected = (
            int(self.context["run_id"]),
            int(self.context["attempt"]),
            self.context["source_sha"],
        )
        require(
            all(
                (job.get("run_id"), job.get("run_attempt"), job.get("head_sha"))
                == expected
                for job in result["jobs"]
            ),
            "job source, run or attempt differs",
        )
        return result["jobs"]

    def artifacts(self):
        result = self.read("/artifacts?per_page=100")
        require(
            result["total_count"] == len(result["artifacts"]) <= 100,
            "artifact list is incomplete",
        )
        return result["artifacts"]


def main():
    require(len(sys.argv) == 4, "role, architecture and evidence path required")
    role, arch, evidence = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    require(role in ROLE_NAMES and arch in ("amd64", "arm64"), "invalid isolated role")
    context = identity(os.environ)
    api = Actions(context)
    evidence.parent.mkdir(mode=0o700)
    status, error, last = "failed-not-qualified", None, []
    observed_unix = None
    try:
        require(
            os.environ.get("GITHUB_JOB") == role + "_" + arch,
            "coordination requires the exact architecture-specific job role",
        )
        while True:
            jobs = api.jobs()
            now = time.time()
            observed_unix = now
            current = role_job(jobs, role, arch)
            require(
                current and allocated(current),
                "current isolated role has no allocated runner",
            )
            require(remaining(current, now) > 30, "role coordination time exhausted")
            last = [
                {
                    key: job.get(key)
                    for key in (
                        "id",
                        "name",
                        "status",
                        "conclusion",
                        "runner_id",
                        "runner_name",
                        "started_at",
                        "run_id",
                        "run_attempt",
                        "head_sha",
                        "steps",
                    )
                }
                for job in jobs
                if any(
                    job["name"] == name + " (" + arch + ")"
                    for name in ROLE_NAMES.values()
                )
            ]
            if role == "build":
                require(
                    remaining(current, now) >= IMAGE_SECONDS + 5,
                    "build cannot retain the original image budget",
                )
                complete = ready(jobs, arch, now)
            else:
                artifacts = api.artifacts()
                complete = available(jobs, artifacts, "build", arch, context)
                if role == "consume":
                    complete = complete and available(
                        jobs, artifacts, "publish", arch, context
                    )
            if complete:
                status = (
                    "native-build-admitted-with-original-budget"
                    if role == "build"
                    else "exact-artifacts-ready"
                )
                break
            time.sleep(2)
    except Exception as caught:
        error = {"type": type(caught).__name__, "message": str(caught)}
    json_write(
        evidence,
        {
            "schema": "hepta.rbe-role-coordination.v1",
            "status": status,
            "identity": context,
            "architecture": arch,
            "role": role,
            "jobs": last,
            "observed_unix": observed_unix,
            "job_timeout_seconds": JOB_SECONDS,
            "original_image_budget_seconds": IMAGE_SECONDS,
            "exception": error,
            "image_deadline_created": False,
            "downstream_runner_reservation_claimed": False,
            "sequencing": "same-architecture build then publish then independent reader",
            "registry_write_attempted": False,
            "consumer_digest_changed": False,
        },
    )
    print(json.dumps({"status": status, "evidence": str(evidence)}), flush=True)
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
