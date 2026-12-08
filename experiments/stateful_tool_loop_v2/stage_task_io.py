"""Frozen owner-side inputs for one actual task using an unchanged v3 artifact."""

import io
import json
from pathlib import Path
import secrets
import zipfile

from experiments.stateful_tool_cas_v2 import store
from experiments.stateful_tool_cas_v2.boundary_io import identity as tool_identity
from .common import canonical, sha
from .exposure import parse
from .public_process import save_raw
from .stage_belief import restore
from .stage_planner_identity import check_producer, identity as consumer_identity


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_SHA = "9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773"
ARTIFACT_PATH = "qualification-results/native-tool-state-owner-chain-v1/native-run-v1-diagnosis/PUBLISHED-GEN2-ORIGINAL.json"
PROTOCOL_PATH = "qualification/cell-continuation-20261208/stage-current-task-v1/PROTOCOL.zh-CN.md"
PACKAGES = ("stateful_tool_dev1", "stateful_tool_cas_v2", "stateful_tool_loop_v2")


def implementation():
    paths = [ROOT / PROTOCOL_PATH]
    for package in PACKAGES:
        paths.extend(sorted(p for p in (ROOT / "experiments" / package).glob("*.py")
                            if not p.name.startswith("test_")))
    sources = {}
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("complete owned source files cannot escape the source root")
        sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    return dict(schema="hepta.full-v3-current-task-owner-identity.v1", sources=sources,
        consumer=consumer_identity(), actual_tool=tool_identity(),
        scope="declared complete project sources and runtime; external owner, not native custody")


def original_artifact(path):
    raw = Path(path).read_bytes()
    if len(raw) != 22405 or sha(raw) != ARTIFACT_SHA:
        raise ValueError("exact complete originally published gen2 payload required")
    value = json.loads(raw)
    if raw != (canonical(value)+"\n").encode("ascii"):
        raise ValueError("original artifact encoding changed")
    check_producer(value["identity"], consumer_identity())
    sources, windows = restore(value["checkpoint"])
    if len(sources) != 14 or len(windows) != 2 or len(value["checkpoint"]["derived"]["contexts"]) != 1:
        raise ValueError("complete original 14-source two-window state required")
    return raw, value, [parse(source) for source in sources]


def source_archive(root, pinned):
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, expected in sorted(pinned["sources"].items()):
            content = (ROOT / name).read_bytes()
            if sha(content) != expected:
                raise ValueError("source changed before original launch")
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
    content = raw.getvalue()
    return dict(bytes=len(content), sha256=save_raw(root / "FROZEN-SOURCES.zip", content),
                source_files=len(pinned["sources"]))


def make_plan(root, original, artifact, history, pinned):
    context = artifact["checkpoint"]["derived"]["contexts"][0]["context"]
    if context["tokens"] != [f"k{i}" for i in range(8)]:
        raise ValueError("fixed original public eight-token semantics required")
    nonces = [secrets.token_hex(32) for _ in range(7)]
    old = {row[key] for row in history for key in ("source_id", "world_id", "episode_id")}
    if len(set(nonces)) != 7 or set(nonces) & old:
        raise ValueError("new world, episode and sources must differ from every historical identity")
    # This is an explicitly authored, fixed-semantics engineering world. Its
    # original deployment semantics are assumed, not inferred or newly learned.
    info = store.create_database(root / "world.sqlite", context["deployment_id"], context["revision"],
        dict(zip(context["tokens"], store.FUNCTIONS, strict=True)), secrets.token_bytes(32), dict(a=17))
    old_requests = {row["request"]["request_id"] for row in history}
    calls = []
    for index, operation in enumerate(("read", "stage", "read", "commit", "read"), 1):
        request_id = f"fresh_v3_{nonces[0][:12]}_{index}"
        if request_id in old_requests:
            raise ValueError("new request cannot alias an old exposure")
        calls.append(dict(index=index, expected_operation=operation, request_id=request_id,
                          source_id=nonces[index+1], episode_id=nonces[1]))
    return dict(schema="hepta.full-v3-actual-current-task-plan.v1", identity=pinned,
        artifact_sha256=sha(original), artifact_bytes=len(original),
        private_tool_info=info, context=context, world_id=nonces[0], calls=calls,
        initial_value=17, goal=34, actual_tool_budget=5, maximum_public_children=5,
        old_source_count=14, old_window_count=2, original_artifact_changed=False,
        fixed_public_mapping=True, new_random_semantics_or_independent_cohort=False,
        native_authority=False, independent_science_n=0, adoption="NO_ADOPTION",
        purpose="actual new SQLite effects and final fresh read under external owner; no system benefit claim")
