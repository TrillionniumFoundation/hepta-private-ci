#!/usr/bin/python3
"""Publish reviewed bytes privately, or prove a separate reader can pull them."""

import base64
import json
import math
import os
import platform
from pathlib import Path
import signal
import sys
import tempfile
import time
import traceback

from build import Attempt, BRANCH, PACKAGE, REPOSITORY, SOURCE, workflow_ref_allowed
from common import (
    CONFIG_FIELDS,
    REGISTRY_REPOSITORY,
    descriptor_path,
    json_write,
    require,
    sha_file,
)
from publish_image import MANIFEST_TYPE, Registry
from package_metadata import PackageMetadata
from verify_image import verify

REFERENCE = "ghcr.io/" + REGISTRY_REPOSITORY


def registry_attempt(mode, arch, root, *, seconds, deadline_unix):
    require(mode in ("publish", "consume"), "invalid publication role")
    return Attempt(
        arch,
        root,
        seconds=seconds,
        deadline_unix=deadline_unix,
        bytes_only_publication=(
            mode == "publish" and arch == "arm64" and platform.machine() == "x86_64"
        ),
    )


def execution_identity(attempt):
    return {
        "host_os": "linux",
        "host_architecture": attempt.host_arch,
        "artifact_architecture": attempt.arch,
        "bytes_only_cross_arch_publication": attempt.bytes_only_publication,
    }


def read_json(path, limit):
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= limit,
        "missing, linked, or oversized JSON evidence",
    )
    return json.loads(path.read_bytes())


def handoff_budget(receipt, qualification, arch, identity, now):
    require(
        receipt["schema"] == "hepta.rbe-new-baseline.attempt.v1"
        and receipt["status"] == "new-baseline-image-only-qualified"
        and receipt["qualification"] == qualification
        and receipt["architecture"] == arch
        and receipt["exception"] is None
        and receipt["cleanup_exception"] is None,
        "build did not reach its successful terminal receipt",
    )
    require(
        qualification["schema"] == "hepta.rbe-new-baseline.build.v1"
        and qualification["status"] == "new-baseline-image-only-qualified"
        and qualification["architecture"] == arch
        and qualification["identity"] == identity
        and identity["kind"] == "github-workflow",
        "build is not from this exact native workflow source and run",
    )
    require(
        receipt["original_tests_qualified"] is False
        and receipt["original_baseline_equivalence"] is False
        and receipt["consumer_digest_changed"] is False
        and receipt["registry_write_attempted"] is False
        and qualification["original_baseline_equivalence"] is False
        and qualification["original_operator_tests_run"] is False
        and qualification["verifier_regressions_passed"] is True,
        "image qualification was relabelled as original-suite qualification",
    )
    values = [
        receipt[name] for name in ("started_unix", "deadline_unix", "elapsed_seconds")
    ]
    require(
        all(type(value) in (int, float) and math.isfinite(value) for value in values),
        "invalid original build clock",
    )
    started, deadline, spent = values
    require(
        deadline == started + 1200
        and 0 <= spent <= 1200
        and qualification["deadline_unix"] == deadline
        and deadline > now,
        "original 1200-second image deadline exhausted or changed",
    )
    require(
        receipt["commands"]
        and all(
            item["state"] == "completed"
            and item["exit_code"] == 0
            and item["terminal_confirmed"] is True
            and item["capture_complete"] is True
            for item in receipt["commands"]
        ),
        "build has incomplete terminal command evidence",
    )
    return min(1200 - spent, deadline - now)


def verify_handoff(attempt, directory, receipt, qualification, identity):
    handoff_budget(receipt, qualification, attempt.arch, identity, time.time())
    for item in receipt["commands"]:
        for stream in ("stdout", "stderr"):
            name = item[stream]
            require(Path(name).name == name, "command evidence escaped its artifact")
            path = directory / name
            require(
                path.is_file()
                and not path.is_symlink()
                and path.stat().st_size == item[stream + "_bytes"]
                and sha_file(path) == item[stream + "_sha256"],
                "terminal build command evidence changed",
            )
    archive = directory / "image.oci.tar"
    require(
        archive.is_file()
        and not archive.is_symlink()
        and archive.stat().st_size == qualification["oci_archive"]["bytes"]
        and sha_file(archive) == qualification["oci_archive"]["sha256"],
        "qualified OCI archive changed during handoff",
    )
    baseline_path = directory / "ubuntu-baseline-image.json"
    require(
        sha_file(baseline_path) == qualification["ubuntu_baseline_file_sha256"],
        "qualified Ubuntu baseline evidence changed",
    )
    baseline = read_json(baseline_path, 1024 * 1024)
    # Keep the source artifact immutable; only the reviewed verifier's output is
    # materialized into this separate evidence directory.
    os.link(archive, attempt.root / "image.oci.tar")
    lock = read_json(SOURCE / PACKAGE / "inputs.json", 1024 * 1024)
    labels = {
        "org.opencontainers.image.source": "https://github.com/"
        + identity["repository"],
        "io.hepta.baseline.contract": lock["baseline_id"],
        "io.hepta.identity.kind": identity["kind"],
        "io.hepta.source.snapshot": identity["source_snapshot_sha256"],
        "org.opencontainers.image.revision": identity["github_commit"],
        "io.hepta.source.tree": identity["tree"],
        "io.hepta.source.run": identity["github_run_id"]
        + "-"
        + identity["github_run_attempt"],
    }
    result = verify(attempt.root, SOURCE, attempt.arch, identity, baseline, labels)
    require(
        all(qualification.get(key) == value for key, value in result.items()),
        "independent OCI verification differs from build qualification",
    )
    attempt.remaining()
    return result


def publish(attempt, qualification, identity):
    manifest_raw = (attempt.root / "platform-manifest.json").read_bytes()
    manifest = json.loads(manifest_raw)
    digest = qualification["platform_manifest"]["digest"]
    tag = (
        "baseline-v2-source-"
        + identity["github_commit"]
        + "-run-"
        + identity["github_run_id"]
    )
    tag += "-attempt-" + identity["github_run_attempt"] + "-" + attempt.arch
    attempt.state.update(tag=REFERENCE + ":" + tag, expected_platform_digest=digest)
    metadata = PackageMetadata(attempt)
    before = metadata.read(purpose="pre-publication-private-check", allow_missing=True)
    registry = Registry(attempt)
    previous = registry.manifest(tag)
    require(
        previous is None or previous == manifest_raw,
        "existing source/run/attempt tag has different bytes",
    )
    if previous is None:
        attempt.state["registry_write_attempted"] = True
        for descriptor in [manifest["config"], *manifest["layers"]]:
            registry.blob(descriptor, attempt.root / "oci")
        previous = registry.manifest(tag)
        require(
            previous is None or previous == manifest_raw,
            "tag changed before publication; refuse overwrite",
        )
        if previous is None:
            metadata.read(purpose="pre-manifest-private-check", allow_missing=True)
            json_write(
                attempt.root / "publication-intent.json",
                {
                    "reference": REFERENCE + ":" + tag,
                    "platform_digest": digest,
                    "identity": identity,
                    "package_visibility_changed": False,
                },
            )
            status, headers, _ = registry.request(
                "PUT",
                registry.prefix + "manifests/" + tag,
                body=manifest_raw,
                headers={"Content-Type": MANIFEST_TYPE, "If-None-Match": "*"},
            )
            require(
                status == 201 and headers.get("docker-content-digest") == digest,
                "manifest publication terminal identity was not confirmed",
            )
    require(
        registry.manifest(tag) == manifest_raw
        and registry.manifest(digest) == manifest_raw,
        "published platform manifest readback differs",
    )
    attempt.state["registry_publication_confirmed"] = True
    package = metadata.confirm_after_publication()
    require(
        before["state"] != "private" or before["package_id"] == package["package_id"],
        "package identity changed during publication",
    )
    record = {
        "package": package,
        "private_metadata_confirmed": True,
        "schema": "hepta.rbe-new-baseline.private-publication.v1",
        "identity": identity,
        "architecture": attempt.arch,
        "image": REFERENCE + "@" + digest,
        "manifest_digest": digest,
        "config_digest": manifest["config"]["digest"],
        "tag": tag,
        "deadline_unix": qualification["deadline_unix"],
        "registry_publication_confirmed": True,
        "package_visibility_changed": False,
        "package_acl_changed": False,
        "anonymous_pull_claimed": False,
        "original_operator_tests_run": False,
        "consumer_digest_changed": False,
    }
    json_write(attempt.root / "published-manifest.json", record)
    return "published-private-not-original-tests-qualified"


def check_pulled_image(inspected, config, manifest_digest, config_digest, arch):
    require(len(inspected) == 1, "pulled platform image identity is ambiguous")
    image = inspected[0]
    require(
        image["Architecture"] == arch
        and image["Os"] == "linux"
        and REFERENCE + "@" + manifest_digest in image.get("RepoDigests", [])
        and image["RootFS"]["Type"] == "layers"
        and image["RootFS"]["Layers"] == config["rootfs"]["diff_ids"],
        "private pull did not yield the exact approved platform rootfs",
    )
    # Docker's containerd image store can report the manifest as Id; the classic
    # store reports the config. Both are already bound to exact OCI bytes above.
    require(image["Id"] in (manifest_digest, config_digest), "pulled image Id differs")
    if "Descriptor" in image:
        require(
            image["Descriptor"]["digest"] == manifest_digest,
            "pulled descriptor differs",
        )
    require(
        all(
            image["Config"].get(field) == config["config"].get(field)
            for field in (*CONFIG_FIELDS, "Labels")
        ),
        "pulled runtime configuration differs",
    )


def consume(attempt, qualification, identity, publication_directory):
    require(
        not getattr(attempt, "bytes_only_publication", False),
        "bytes-only publisher cannot perform independent consumption",
    )
    publication = read_json(
        publication_directory / "published-manifest.json", 1024 * 1024
    )
    digest = qualification["platform_manifest"]["digest"]
    require(
        publication["schema"] == "hepta.rbe-new-baseline.private-publication.v1"
        and publication["identity"] == identity
        and publication["architecture"] == attempt.arch
        and publication["manifest_digest"] == digest
        and publication["config_digest"] == qualification["image_config_digest"]
        and publication["image"] == REFERENCE + "@" + digest
        and publication["deadline_unix"] == qualification["deadline_unix"]
        and publication["registry_publication_confirmed"] is True
        and publication["package_visibility_changed"] is False
        and publication["package_acl_changed"] is False,
        "private publication handoff differs from this exact build and run",
    )
    package = PackageMetadata(attempt).read(
        purpose="independent-reader-private-check", allow_missing=False
    )
    require(
        publication.get("private_metadata_confirmed") is True
        and publication.get("package") == package,
        "reader package identity differs from publication",
    )
    registry = Registry(attempt, scope="pull")
    raw = (attempt.root / "platform-manifest.json").read_bytes()
    require(
        registry.manifest(digest) == raw,
        "reader cannot retrieve the exact approved manifest",
    )
    manifest = json.loads(raw)
    config = json.loads(
        descriptor_path(attempt.root / "oci", manifest["config"]).read_bytes()
    )
    actor, token = os.environ["GITHUB_ACTOR"], os.environ["GITHUB_TOKEN"]
    auth = base64.b64encode((actor + ":" + token).encode()).decode("ascii")
    # The credential file lives outside uploaded evidence and is removed before
    # any terminal receipt is emitted. Token values never enter command argv.
    with tempfile.TemporaryDirectory(
        prefix="hepta-rbe-reader-auth-", dir=os.environ["RUNNER_TEMP"]
    ) as temporary:
        path = Path(temporary) / "config.json"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            json.dump({"auths": {"ghcr.io": {"auth": auth}}}, stream)
        environment = {"DOCKER_CONFIG": temporary}
        reference = REFERENCE + "@" + digest
        attempt.run(
            ["docker", "pull", "--platform", "linux/" + attempt.arch, reference],
            environment=environment,
        )
        inspected = json.loads(
            attempt.run(
                ["docker", "image", "inspect", reference], environment=environment
            )
        )
    check_pulled_image(
        inspected, config, digest, manifest["config"]["digest"], attempt.arch
    )
    attempt.remaining()
    attempt.state.update(private_pull_confirmed=True, registry_scope_requested="pull")
    json_write(
        attempt.root / "private-consumer-candidate.json",
        {
            "schema": "hepta.rbe-new-baseline.private-consumer.v1",
            "identity": identity,
            "architecture": attempt.arch,
            "image": reference,
            "manifest_digest": digest,
            "config_digest": manifest["config"]["digest"],
            "private_pull_confirmed": True,
            "reader_job_permission": "packages:read",
            "package": package,
            "private_metadata_confirmed": True,
            "package_visibility_changed": False,
            "package_acl_changed": False,
            "anonymous_pull_claimed": False,
            "original_operator_tests_run": False,
            "consumer_digest_changed": False,
        },
    )
    return "privately-pulled-not-original-tests-qualified"


def validate_activation(environment, event):
    require(
        environment.get("GITHUB_ACTIONS") == "true"
        and environment.get("GITHUB_REPOSITORY") == REPOSITORY
        and workflow_ref_allowed(environment),
        "registry operations require the exact reviewed workflow branch",
    )
    name = environment.get("GITHUB_EVENT_NAME")
    if name == "push":
        require(
            event.get("ref") == BRANCH
            and event.get("after") == environment.get("GITHUB_SHA")
            and event.get("deleted") is False,
            "push source event differs",
        )
    else:
        require(
            name == "workflow_dispatch"
            and event.get("inputs", {}).get("publish_private") in (True, "true")
            and event["inputs"].get("source_sha") == environment.get("GITHUB_SHA"),
            "private publication was not selected for this source",
        )


def main():
    require(
        len(sys.argv) in (5, 6),
        "mode, architecture, input and new evidence paths required",
    )
    mode, arch, directory, root = (
        sys.argv[1],
        sys.argv[2],
        Path(sys.argv[3]),
        Path(sys.argv[4]),
    )
    require(
        mode in ("publish", "consume") and arch in ("amd64", "arm64"),
        "invalid publication mode",
    )
    require(
        (mode == "consume") == (len(sys.argv) == 6),
        "consumer publication artifact is required",
    )
    event = read_json(Path(os.environ["GITHUB_EVENT_PATH"]), 1024 * 1024)
    validate_activation(os.environ, event)
    policy = read_json(SOURCE / PACKAGE / "inputs.json", 1024 * 1024)[
        "publication_policy"
    ]
    require(
        policy
        == {
            "activation": "reviewed-dedicated-branch-push-or-explicit-dispatch",
            "registry_repository": REGISTRY_REPOSITORY,
            "package_visibility_changes": False,
            "package_acl_changes": False,
            "reader_job_permission": "packages:read",
        },
        "reviewed private publication policy differs",
    )
    started = time.monotonic()
    try:
        receipt = read_json(directory / "receipt.json", 8 * 1024 * 1024)
        qualification = read_json(directory / "qualification.json", 1024 * 1024)
        budget = handoff_budget(
            receipt, qualification, arch, qualification["identity"], time.time()
        )
    except Exception as caught:
        # Admission can fail before an Attempt exists, especially after a
        # queued job exhausts the original build deadline. Retain that failure
        # without allocating another execution budget or starting a publisher.
        root.mkdir(mode=0o700)
        json_write(
            root / "receipt.json",
            {
                "schema": "hepta.rbe-new-baseline.registry-attempt.v1",
                "status": "failed-not-qualified",
                "phase": "handoff-validation",
                "architecture": arch,
                "deadline_unix": None,
                "elapsed_seconds": time.monotonic() - started,
                "commands": [],
                "state": {
                    "mode": mode,
                    "registry_write_attempted": False,
                    "registry_publication_confirmed": False,
                    "private_pull_confirmed": False,
                },
                "exception": {
                    "type": type(caught).__name__,
                    "message": str(caught),
                    "traceback": traceback.format_exc(),
                },
                "original_baseline_equivalence": False,
                "package_visibility_changed": False,
                "package_acl_changed": False,
                "original_operator_tests_run": False,
                "consumer_digest_changed": False,
            },
        )
        print(json.dumps({"status": "failed-not-qualified", "evidence": str(root)}))
        return 1
    attempt = registry_attempt(
        mode, arch, root, seconds=budget, deadline_unix=qualification["deadline_unix"]
    )
    attempt.state = {
        "mode": mode,
        "registry_write_attempted": False,
        "registry_publication_confirmed": False,
        "private_pull_confirmed": False,
    }
    error, status = None, "failed-not-qualified"

    def expired(signum, frame):
        raise TimeoutError("original 1200-second image deadline exhausted")

    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, attempt.remaining(cleanup=True))
    try:
        identity = attempt.source_identity()
        verify_handoff(attempt, directory, receipt, qualification, identity)
        if mode == "publish":
            status = publish(attempt, qualification, identity)
        else:
            status = consume(attempt, qualification, identity, Path(sys.argv[5]))
        attempt.remaining()
    except BaseException as caught:
        error = {
            "type": type(caught).__name__,
            "message": str(caught),
            "traceback": traceback.format_exc(),
        }
        status = "failed-not-qualified"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    json_write(
        root / "receipt.json",
        {
            "schema": "hepta.rbe-new-baseline.registry-attempt.v1",
            "status": status,
            "architecture": arch,
            "deadline_unix": attempt.deadline_unix,
            "execution": execution_identity(attempt),
            "elapsed_seconds": time.monotonic() - attempt.started,
            "commands": attempt.commands,
            "state": attempt.state,
            "exception": error,
            "original_baseline_equivalence": False,
            "package_visibility_changed": False,
            "package_acl_changed": False,
            "original_operator_tests_run": False,
            "consumer_digest_changed": False,
        },
    )
    print(
        json.dumps({"status": status, "evidence": str(root), "error": error}),
        flush=True,
    )
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
