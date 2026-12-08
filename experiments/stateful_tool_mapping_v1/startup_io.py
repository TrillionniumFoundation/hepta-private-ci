"""Create-only launch preparation and complete pinned original-file handling."""
import io
import json
from pathlib import Path
import secrets
import zipfile
from experiments.stateful_tool_cas_v2.boundary_io import identity as tool_identity
from experiments.stateful_tool_loop_v2.common import canonical, fields, name, nonce, sha
from experiments.stateful_tool_loop_v2.exposure import parse
from experiments.stateful_tool_loop_v2.public_process import save_raw, write
from experiments.stateful_tool_loop_v2.stage_planner_identity import identity as planner_identity
from .controller_identity import ROOT, identity as controller_identity
from .protocol import OLD_PINS, OLD_WINDOWS

PROTOCOL = "qualification/native-tool-mapping-identification-v1/PROTOCOL.zh-CN.md"
PACKAGES = ("stateful_tool_dev1", "stateful_tool_cas_v2", "stateful_tool_loop_v2", "stateful_tool_mapping_v1")
SPEC = "hepta.fixed-mapping-eight-call-launch.v1"
PREPARED = "hepta.fixed-mapping-eight-call-prepared.v1"


def strict(raw):
    def pairs(items):
        if len({key for key, _ in items}) != len(items):
            raise ValueError("duplicate original JSON field")
        return dict(items)
    return json.loads(raw, object_pairs_hook=pairs)


def original(reference, maximum=8*1024*1024):
    fields(reference, ("path", "sha256"))
    nonce(reference["sha256"])
    path = Path(reference["path"])
    if not path.is_absolute() or path.is_symlink() or path.resolve(strict=True) != path or not path.is_file():
        raise ValueError("absolute original regular file without links required")
    if not 1 <= path.stat().st_size <= maximum:
        raise ValueError("original file size outside its fixed bound")
    raw = path.read_bytes()
    if not 1 <= len(raw) <= maximum or sha(raw) != reference["sha256"]:
        raise ValueError("original file differs from its external exact pin")
    return raw


def implementation():
    paths = [ROOT / PROTOCOL]
    for package in PACKAGES:
        paths.extend(sorted((ROOT / "experiments" / package).rglob("*.py")))
    sources = {}
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("complete owner source link or escape")
        sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    return dict(schema="hepta.fixed-mapping-eight-call-source.v1", sources=sources,
        controller=controller_identity(), planner=planner_identity(), tool=tool_identity())


def source_archive(root, frozen):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for key, expected in sorted(frozen["sources"].items()):
            raw = (ROOT / key).read_bytes()
            if sha(raw) != expected:
                raise ValueError("owner source changed before archive")
            info = zipfile.ZipInfo(key, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    raw = stream.getvalue()
    return dict(bytes=len(raw), sha256=save_raw(root / "FROZEN-SOURCES.zip", raw), files=len(frozen["sources"]))


def relocate(root, reference, filename, maximum):
    raw = original(reference, maximum)
    path = root / filename
    save_raw(path, raw)
    return dict(path=str(path), sha256=sha(raw))


def prepare(spec_ref):
    spec_raw = original(spec_ref, 64*1024)
    spec = strict(spec_raw)
    fields(spec, ("schema", "root", "run_id", "native_binary", "native_build_receipt",
        "native_source_manifest", "initial_batch_task", "clock_policy"))
    name(spec["run_id"])
    if spec["schema"] != SPEC or len(spec["run_id"]) > 40:
        raise ValueError("fixed launch profile and bounded unique run ID required")
    fields(spec["clock_policy"], ("maximum_anchor_age_ms", "maximum_wall_clock_skew_ms"))
    if any(type(value) is not int or value <= 0 for value in spec["clock_policy"].values()):
        raise ValueError("explicit positive original protected-clock policy required")
    root = Path(spec["root"])
    if not root.is_absolute() or root.parent.resolve(strict=True) != root.parent:
        raise ValueError("absent absolute root under an existing nonlinked parent required")
    original(spec["native_binary"], 512*1024*1024)
    root.mkdir(mode=0o700)
    for directory in ("owner", "public", "inputs", "native", "worker", "controller", "planner", "handoff"):
        (root / directory).mkdir(mode=0o700)
    save_raw(root / "LAUNCH-SPEC.json", spec_raw)
    task_ref = relocate(root, spec["initial_batch_task"], "inputs/INITIAL-TASK-ORIGINAL.json", 64*1024)
    batch = strict(original(task_ref, 64*1024))
    fields(batch, ("task", "batch_sizes"))
    task = batch["task"]
    fields(task, ("operation_id", "host_config", "sources", "windows"))
    if batch["batch_sizes"] != [14] or len(task["sources"]) != 14 or len(task["windows"]) != 2:
        raise ValueError("one explicit original fourteen-body batch with two windows required")
    task["operation_id"] = spec["run_id"]+"_initial"
    task["host_config"] = relocate(root, task["host_config"], "inputs/HOST-CONFIG.json", 128*1024)
    bodies, references = [], []
    for i, ref in enumerate(task["sources"]):
        value = relocate(root, ref, f"public/history-{i:02}.json", 8193)
        references.append(value)
        bodies.append(original(value, 8193))
    if {sha(raw) for raw in bodies} != set(OLD_PINS):
        raise ValueError("exact fourteen original public inputs required")
    observed_windows = set()
    for i, window in enumerate(task["windows"]):
        fields(window, ("sources", "attempts", "plan_sha256"))
        nonce(window["plan_sha256"])
        if (len(window["sources"]) != 3 or len(window["attempts"]) != 3
                or any(type(index) is not int or not 0 <= index < 14 for index in window["sources"])):
            raise ValueError("three original in-range window bodies and private attempts required")
        observed_windows.add(tuple(sha(bodies[index]) for index in window["sources"]))
        window["attempts"] = [relocate(root, ref, f"owner/HISTORY-WINDOW-{i}-{part}.json", 64*1024)
                              for part, ref in enumerate(window["attempts"])]
    if observed_windows != OLD_WINDOWS:
        raise ValueError("complete original two stage windows required")
    task["sources"] = references
    write(root / "inputs/INITIAL-BATCH-TASK.json", batch)
    native = dict(binary=spec["native_binary"],
        build_receipt=relocate(root, spec["native_build_receipt"], "inputs/NATIVE-BUILD-RECEIPT.json", 8*1024*1024),
        source_manifest=relocate(root, spec["native_source_manifest"], "inputs/NATIVE-SOURCE-MANIFEST.json", 8*1024*1024))
    frozen = implementation()
    host = strict(original(task["host_config"], 128*1024))
    if host["identity"] != frozen["controller"]["producer"] or host["maximum_elapsed_seconds"] != 25:
        raise ValueError("actual original ten-file host/runtime and unchanged 25-second child cap required")
    old_ids = {row[key] for row in map(parse, bodies) for key in ("world_id", "episode_id", "source_id")}
    ids = [secrets.token_hex(32) for _ in range(10)]
    if len(set(ids)) != 10 or old_ids.intersection(ids):
        raise ValueError("fresh world, episode and eight source IDs must be distinct from history")
    prepared = dict(schema=PREPARED, status="PREPARED_NOT_EXECUTED", root=str(root), run_id=spec["run_id"],
        initial_batch_task=batch, native=native, clock_policy=spec["clock_policy"], frozen=frozen,
        source_archive=source_archive(root, frozen), world_id=ids[0], episode_id=ids[1], source_ids=ids[2:],
        original_launch_sha256=sha(spec_raw), initial_value=17, goal=289, tool_budget=8,
        native_commands=["create", "initialize_tool_state_batches", "continue_tool_state"],
        public_controller_calls=4, public_planner_calls=5, native_learning_children=2,
        native_act_current_gate="MISSING; external SQLite owner actions only", scientific_n=0,
        production_lifetime_changes=False, automatic_retry=False, execution_permission="external root gate still required")
    if implementation() != frozen:
        raise ValueError("sources changed during launch preparation")
    write(root / "PREPARED.json", prepared)
    return prepared


def remap_continuation(base, prior, added, run_id, manifest):
    by_sha = {ref["sha256"]: ref for ref in base["task"]["sources"]}
    sources = [by_sha[sha(text.encode("ascii"))] for text in prior["checkpoint"]["sources"]]
    index = {ref["sha256"]: i for i, ref in enumerate(sources)}
    windows = [dict(window, sources=[index[base["task"]["sources"][i]["sha256"]] for i in window["sources"]])
               for window in base["task"]["windows"]]
    raw = (canonical(prior)+"\n").encode("ascii")
    return dict(task=dict(operation_id=run_id+"_continue", host_config=base["task"]["host_config"],
        sources=sources+added, windows=windows), expected_parent_manifest_sha256=manifest,
        expected_parent_payload_sha256=sha(raw), inherited_body_count=14, new_batch_sizes=[3])
