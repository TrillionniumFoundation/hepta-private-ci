"""Owner-only frozen identities, routing and content-bound artifact handoffs."""

import json
from pathlib import Path
import secrets

from experiments.stateful_tool_cas_v2 import store
from experiments.stateful_tool_cas_v2.boundary_io import identity as tool_identity
from .child import ARTIFACT, REQUEST
from .child_identity import identity as child_identity
from .common import PROFILE, canonical, fields, sha
from .exposure import parse
from .planner import INTENT
from .public_process import save_raw, write


ROOT = Path(__file__).resolve().parent


def identity():
    sources = {}
    for path in sorted(ROOT.rglob("*.py")):
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("owner source link or escape")
        sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    return dict(schema="hepta.public-tool-loop-owner-identity.v2", owner_sources=sources,
        actual_tool_identity=tool_identity(), public_child_identity=child_identity())


def make_plan(info):
    ids = [secrets.token_hex(32) for _ in range(19)]
    if len(set(ids)) != len(ids):
        raise ValueError("independent public nonce collision before execution")
    calls = []
    for index in range(1, 15):
        worker = 1 if index <= 4 else 2 if index <= 9 else 3
        step = index-1 if worker == 1 else index-(5 if worker == 2 else 10)
        operation = "probe" if worker == 1 else ("read", "stage", "read", "commit", "read")[step]
        calls.append(dict(index=index, worker=worker, request_id=f"run_call_{index:02}",
            source_id=ids[index+4], episode_id=ids[worker+1], expected_operation=operation))
    return dict(schema="hepta.public-tool-loop-plan.v2", identity=identity(), private_tool_info=info,
        context=dict(profile=PROFILE, deployment_id=info["deployment_id"], revision=info["revision"],
            context_id=ids[0], tokens=info["tokens"]), world_id=ids[1], calls=calls,
        goals=[26, 27], worker_ranges=[[1, 4], [5, 9], [10, 14]],
        artifact_source_counts=[4, 9, 14], public_child_modes=dict(fit=1, decide=10, continue_count=2, restore=1),
        actual_tool_budget=14, expected_owner_workers=3, expected_public_children=14,
        native_authority=False, independent_science_n=0)


def load_plan(root, expected_sha):
    raw = (root / "PLAN.json").read_bytes()
    if sha(raw) != expected_sha:
        raise ValueError("original complete loop plan changed")
    plan = json.loads(raw)
    if (plan["schema"] != "hepta.public-tool-loop-plan.v2" or plan["identity"] != identity()
            or plan["worker_ranges"] != [[1, 4], [5, 9], [10, 14]] or plan["goals"] != [26, 27]
            or plan["actual_tool_budget"] != 14 or plan["artifact_source_counts"] != [4, 9, 14]):
        raise ValueError("frozen source/runtime or declared task allocation changed")
    if store.public_info(root / "world.sqlite") != plan["private_tool_info"]:
        raise ValueError("actual owner world differs from the frozen routing descriptor")
    return plan


def public_ids(plan, index):
    row = plan["calls"][index-1]
    return dict(context=plan["context"], world_id=plan["world_id"], episode_id=row["episode_id"], source_id=row["source_id"])


def wire_request(plan, index, action):
    fields(action, ("operation", "arguments"))
    row, info = plan["calls"][index-1], plan["private_tool_info"]
    if row["index"] != index or action["operation"] != row["expected_operation"]:
        raise ValueError("proposal does not match this frozen operation slot")
    request = dict(schema=store.SCHEMA, profile=store.PROFILE, request_id=row["request_id"], **action,
        **{key: info[key] for key in ("deployment_id", "revision", "environment_commitment")})
    raw = (canonical(request)+"\n").encode()
    store.decode(raw)
    intent = None
    if action["operation"] == "read":
        intent = dict(schema=INTENT, context_id=plan["context"]["context_id"], world_id=plan["world_id"],
            episode_id=row["episode_id"], request_id=row["request_id"], object_key=action["arguments"]["object_key"])
    return raw, intent


def source_entries(root, plan, count):
    entries = []
    for index in range(1, count+1):
        raw = (root / "public" / f"source-{index:02}.json").read_bytes()
        value = parse(raw)
        audit = json.loads((root / "owner" / f"ADMISSION-{index:02}.json").read_bytes())
        if (sha(raw) != audit["public_body_sha256"] or audit.get("journal_join") != "exact_complete_record"
                or any(value[key] != expected for key, expected in public_ids(plan, index).items())
                or value["request"]["request_id"] != plan["calls"][index-1]["request_id"]):
            raise ValueError("complete current public source does not join its admitted original")
        entries.append(dict(body_utf8=raw.decode(), body_sha256=sha(raw)))
    return entries


def artifact_save(root, count, response):
    artifact = response["artifact"]
    raw = (canonical(artifact)+"\n").encode()
    if artifact["schema"] != ARTIFACT or sha(raw) != response["artifact_sha256"] or len(raw) != response["artifact_bytes"]:
        raise ValueError("actual complete child artifact differs from its reported bytes")
    digest = save_raw(root / "artifacts" / f"ARTIFACT-{count:02}.json", raw)
    write(root / "artifacts" / f"HANDOFF-{count:02}.json", dict(schema="hepta.local-public-artifact-handoff.v2",
        source_count=count, artifact_sha256=digest, artifact_bytes=len(raw),
        child_request_sha256=response["request_sha256"], native_authority=False, adoption_status="NO_ADOPTION"))
    return digest


def artifact_load(root, count):
    raw = (root / "artifacts" / f"ARTIFACT-{count:02}.json").read_bytes()
    receipt = json.loads((root / "artifacts" / f"HANDOFF-{count:02}.json").read_bytes())
    if receipt["source_count"] != count or receipt["artifact_sha256"] != sha(raw) or receipt["artifact_bytes"] != len(raw):
        raise ValueError("actual prior artifact handoff bytes changed")
    return json.loads(raw)


def child_request(root, plan, key, mode, count, prior, task=None):
    return dict(schema=REQUEST, operation_id=key, mode=mode, expected_identity=plan["identity"]["public_child_identity"],
        prior_artifact=prior, sources=source_entries(root, plan, count), task=task)
