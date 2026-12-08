"""Private owner audit to separately stored, complete policy-eligible sources."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time

from . import public_exposure as public
from .boundary_io import sha, write
from .store import canonical


FROZEN_INDEX_SHA = "fa5f55d3af1cfcc7551d77b00378f7d2661bac71a240644e902435019ffecaa7"


def eligible(request, response, context, world_id, episode_id, source_id):
    """Private response hashes and configuration are deliberately not copied."""
    result = dict(schema=public.SCHEMA, source_id=source_id, context=context,
        world_id=world_id, episode_id=episode_id,
        request={key: request[key] for key in ("request_id", "deployment_id", "revision", "operation", "arguments")},
        observation=dict(resolution=response["resolution"], outcome=response["receipt"]["outcome"]),
        origin="content-bound-external-unanchored")
    return public.parse((canonical(result)+"\n").encode())


def export_frozen_fixture(input_directory, output_directory):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    root = Path(input_directory).resolve()
    index_raw = (root / "READONLY-INDEX.json").read_bytes()
    if sha(index_raw) != FROZEN_INDEX_SHA:
        raise ValueError("this owner exporter only admits the published original fixture")
    index = json.loads(index_raw)
    raw_root = root / "execution-v1"
    for relative, pin in index["original_files"].items():
        path = raw_root / relative
        if path.is_symlink() or not path.resolve().is_relative_to(raw_root):
            raise ValueError("private original link or escape")
        data = path.read_bytes()
        if len(data) != pin["bytes"] or sha(data) != pin["sha256"]:
            raise ValueError("published private original bytes changed")
    plan = json.loads((raw_root / "PLAN.json").read_bytes())
    info = plan["public_info"]
    allocated = set()
    def allocate():
        value = secrets.token_hex(32)
        if value in allocated:
            raise ValueError("opaque identifier collision; no automatic redraw")
        allocated.add(value)
        return value
    context_id, world_id, episode_id = (allocate() for _ in range(3))
    context = dict(deployment_id=info["deployment_id"], revision=info["revision"], context_id=context_id,
        tokens=info["tokens"], profile=public.PROFILE)
    output = Path(output_directory).resolve()
    output.mkdir()
    (output / "public").mkdir()
    (output / "owner").mkdir()
    sources, private_rows = [], []
    private_hashes = set(re.findall(r'"([a-f0-9]{64})"', index_raw.decode()))
    private_hashes.add(info["environment_commitment"])
    with closing(sqlite3.connect((raw_root / "world.sqlite").as_uri()+"?mode=ro", uri=True)) as db:
        ledger = db.execute("SELECT sequence,request_id,raw_utf8,raw_sha256,response FROM exposures ORDER BY sequence").fetchall()
        if len(ledger) != len(index["calls"]) or len(ledger) != 20:
            raise ValueError("complete actual fixture exposures required")
        for position, (entry, original) in enumerate(zip(ledger, index["calls"], strict=True), 1):
            sequence, request_id, command, command_sha, response_json = entry
            worker, offset = original["worker"], original["index"]
            attempt_raw = (raw_root / f"worker-{worker}/CALL-{offset}-ATTEMPT.json").read_bytes()
            response_raw = (raw_root / f"worker-{worker}/CALL-{offset}-RESPONSE.json").read_bytes()
            attempt, record = json.loads(attempt_raw), json.loads(response_raw)
            backend, request = record["tool_response"], json.loads(command)
            execution = json.loads((raw_root / f"WORKER-{worker}-EXECUTION.json").read_bytes())
            reported = execution["reported_result"]
            if (sequence != position or request_id != request["request_id"] or command_sha != sha(command.encode())
                    or command != plan["batches"][worker-1][offset] or command != attempt["request_utf8"]
                    or attempt["request_sha256"] != command_sha or attempt["plan_sha256"] != index["plan_sha256"]
                    or record["attempt_sha256"] != sha(attempt_raw) or sha(response_raw) != reported["response_sha256"][offset]
                    or record["pid"] != attempt["pid"] or record["pid"] != execution["pid"]
                    or json.loads(bytes.fromhex(execution["stdout_hex"])) != reported
                    or json.loads(response_json) != backend or backend["receipt"]["raw_request_sha256"] != command_sha):
                raise ValueError("actual database/process/original request join differs")
            source_id = allocate()
            document = eligible(request, backend, context, world_id, episode_id, source_id)
            source_raw = (canonical(document)+"\n").encode()
            if any(private_hash in source_raw.decode() for private_hash in private_hashes):
                raise ValueError("private digest crossed the public input boundary")
            filename = f"source-{position:02d}.json"
            body_sha = write(output / "public" / filename, document)
            sources.append(dict(source_id=source_id, file=filename, body_sha256=body_sha, bytes=len(source_raw)))
            private_rows.append(dict(source_id=source_id, public_body_sha256=body_sha, original=original))
    if sha((raw_root / "world.sqlite").read_bytes()) != index["sqlite_sha256"]:
        raise ValueError("read-only admission changed or lost the original database")
    public_manifest = dict(schema="hepta.policy-eligible-tool-source-manifest.v1", sources=sources,
        origin="content-bound-external-unanchored", new_tool_api_calls=0, independent_science_n=0)
    public_manifest_sha = write(output / "public" / "MANIFEST.json", public_manifest)
    write(output / "owner" / "AUDIT.json", dict(schema="hepta.sqlite-tool-private-owner-admission.v1",
        original_index_sha256=FROZEN_INDEX_SHA, original_plan_sha256=index["plan_sha256"], original_sqlite_sha256=index["sqlite_sha256"],
        context_id=context_id, original_environment_commitment=info["environment_commitment"], world_id=world_id, episode_id=episode_id,
        private_to_public_rows=private_rows, nonce_generation="23 independent secrets.token_hex(32) calls; no state-derived inputs",
        private_hashes_absent_from_public_bodies=True, public_manifest_sha256=public_manifest_sha,
        native_observer_created=False, native_execution_custody=False))
    result = dict(schema="hepta.sqlite-tool-public-source-export-result.v1", status="ADMITTED_EXTERNAL_UNANCHORED",
        policy_eligible_sources=len(sources), public_manifest_sha256=public_manifest_sha, actual_nonce_allocations=23,
        cpu_ns_before_summary=time.process_time_ns()-cpu, wall_ns_before_summary=time.perf_counter_ns()-wall,
        extra_tool_api_calls=0, extra_worker_processes=0, independent_science_n=0, native_authority=False,
        qualified_risk=None, adoption_status="NO_ADOPTION", source_policy="learner receives only complete public/source-XX.json bodies")
    write(output / "RESULT.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(canonical(export_frozen_fixture(args.input, args.output)))
