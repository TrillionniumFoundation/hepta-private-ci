"""Assemble the frozen validation-selected route; no model construction or forward."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

ROOT = Path("/home/qian-qi/ndu-r399-saved-route-checkpoint-282018-v1")
INPUT = Path("/home/qian-qi/ndu-r399-context-one-update-282018-v1/context_one_update_work")
CAP = 4 * 1024 * 1024
START = time.monotonic()
REPORT = dict(schema="hepta.saved-route-checkpoint.actual.v1", passed=False,
    checks=[], first_error=None, secondary_errors=[], phase="request",
    model_constructions=0, model_forwards=0, model_backwards=0, new_training=0,
    production_activation=False, original_checkpoints_modified=False)
CREATED = False


def identity(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def error_record(exc, phase):
    text = str(exc)
    return dict(phase=phase, type=type(exc).__name__, message=text[:4096],
                message_truncated=len(text) > 4096)


def secondary(exc, phase):
    if len(REPORT["secondary_errors"]) >= 16:
        REPORT["secondary_errors_omitted"] = REPORT.get("secondary_errors_omitted", 0) + 1
    else:
        REPORT["secondary_errors"].append(error_record(exc, phase))


def check(label, ok):
    if len(REPORT["checks"]) >= 512:
        raise ValueError("fixed check journal cap")
    REPORT["checks"].append(dict(label=label, passed=bool(ok)))
    if not ok:
        raise ValueError(label)


def parents(path):
    current = Path("/")
    for part in path.parent.parts[1:]:
        current /= part
        st = current.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid not in (0, os.geteuid()) or st.st_mode & 0o022:
            raise ValueError("ordinary owned non-writable-by-others ancestors")


def signature(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns,
            st.st_mode, st.st_uid, st.st_gid, st.st_nlink)


def read_exact(path, expected, maximum, retain=True):
    parents(path)
    fd = None
    primary = None
    blocks = []
    digest = hashlib.sha256()
    size = 0
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_uid != os.geteuid() or not 0 <= before.st_size <= maximum
                or before.st_size != expected["bytes"]):
            raise ValueError("unique bounded source leaf")
        while True:
            block = os.read(fd, min(1048576, maximum - size + 1))
            if not block:
                break
            size += len(block)
            if size > maximum:
                raise ValueError("read byte cap")
            digest.update(block)
            if retain:
                blocks.append(block)
        if (dict(bytes=size, sha256=digest.hexdigest()) != expected
                or signature(before) != signature(os.fstat(fd))
                or signature(before) != signature(path.lstat())):
            raise ValueError("exact source content and stable identity")
    except BaseException as exc:
        primary = exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as exc:
                if primary is None:
                    primary = exc
                else:
                    secondary(exc, "source_close")
    if primary is not None:
        raise primary
    return b"".join(blocks) if retain else expected


def write_new(path, data, maximum):
    if len(data) > maximum:
        raise ValueError("fixed output file cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    primary = None
    try:
        done = 0
        while done < len(data):
            count = os.write(fd, data[done:])
            if count <= 0:
                raise OSError("nonprogress output write")
            done += count
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
    try:
        os.close(fd)
    except BaseException as exc:
        if primary is None:
            primary = exc
        else:
            secondary(exc, "output_close")
    if primary is not None:
        raise primary
    return identity(data)


def sync_root():
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    primary = None
    try:
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
    try:
        os.close(fd)
    except BaseException as exc:
        if primary is None:
            primary = exc
        else:
            secondary(exc, "directory_close")
    if primary is not None:
        raise primary


class BoundedBuffer(io.BytesIO):
    def __init__(self):
        super().__init__()
        self.failure = None

    def write(self, data):
        if self.failure is not None:
            raise self.failure
        if self.tell() + len(data) > CAP:
            self.failure = ValueError("checkpoint serialization exceeds 4 MiB")
            raise self.failure
        try:
            return super().write(data)
        except BaseException as exc:
            self.failure = exc
            raise

    def seek(self, offset, whence=0):
        if self.failure is not None:
            raise self.failure
        pos = offset if whence == 0 else self.tell() + offset if whence == 1 else len(self.getbuffer()) + offset
        if not 0 <= pos <= CAP:
            self.failure = ValueError("checkpoint seek exceeds bound")
            raise self.failure
        return super().seek(offset, whence)


def deadline(_signum, _frame):
    raise TimeoutError("fixed 110-second assembly deadline")


def run(config):
    global CREATED
    os.umask(0o077)
    check("request schema", config["schema"] == "hepta.saved-route-checkpoint.request.v1")
    check("fixed root", config["root"] == str(ROOT) and config["input_root"] == str(INPUT))
    check("fixed interpreter", sys.executable == config["interpreter"]
          and sys.version.split()[0] == "3.12.3")
    check("frozen owner source", identity(config["owner_source"].encode()) == config["owner_identity"])
    check("full original private archive already collected", config["collection_precondition"]["passed"] is True
          and config["collection_precondition"]["archive"] == config["archive_identity"]
          and config["collection_precondition"]["member_count"] == 29)
    parents(ROOT)
    ROOT.mkdir(mode=0o700, exist_ok=False)
    CREATED = True
    write_new(ROOT / "SOURCE.py", config["owner_source"].encode(), 65536)
    write_new(ROOT / "CONFIG.json", canonical(config), 262144)
    write_new(ROOT / "STARTED.json", canonical(dict(pid=os.getpid(), model_calls=0)), 4096)
    read_exact(Path(config["interpreter"]), config["interpreter_identity"], 16777216, False)
    selection_raw = config["selection_content"].encode()
    check("frozen selection bytes", identity(selection_raw) == config["selection_identity"])
    selection = json.loads(selection_raw)
    check("validation-fixed route", selection["policy"] == "new_old"
          and selection["image_phase"] == "final" and selection["speech_phase"] == "initial"
          and selection["no_test_statistics_in_selection"] is True)
    write_new(ROOT / "SELECTION.original.json", selection_raw, 65536)
    REPORT["phase"] = "source_capture"
    result_raw = read_exact(INPUT / "results/RESULT.json", config["result_identity"], 262144)
    result = json.loads(result_raw)
    check("original single update passed", result["passed"] is True
          and result["status"] == "PASSED_SINGLE_CONTEXT_UPDATE"
          and result["recorded_accepted_updates"] == 1 and len(result["arms"]) == 1)
    arm = result["arms"][0]
    check("complete context state", arm["arm"] == "context_ndu"
          and arm["architecture"] == "context" and arm["completed"] is True)
    before = {}
    for name, expected in config["source_contracts"].items():
        before[name] = read_exact(INPUT / name, expected, 65536, False)
    archive = INPUT / "archive_originals/training_private_results.zip"
    read_exact(archive, config["archive_identity"], 33554432, False)
    source_bytes = {}
    for phase, name in (("final", "CURRENT.context_ndu.pt"), ("initial", "GRADIENT_POINT.context_ndu.pt")):
        expected = result["evidence"]["private_files"][name]
        check("frozen checkpoint " + phase, expected == config["checkpoints"][name])
        source_bytes[phase] = read_exact(INPUT / "results/private" / name, expected, CAP)
    REPORT["sources_before"] = before
    REPORT["checkpoint_sources"] = config["checkpoints"]
    REPORT["phase"] = "weights_only_load"
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    check("pinned CPU Torch", str(torch.__version__) == "2.9.1+cpu" and torch.version.cuda is None)
    rng = torch.get_rng_state().clone()

    def tensor_identity(value):
        data = value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
        return dict(shape=list(value.shape), dtype=str(value.dtype), device=str(value.device),
                    sha256=hashlib.sha256(data).hexdigest())

    def flatten(models, expected, label):
        check(label + " complete modalities", type(models) is dict and set(models) == {"image", "speech"})
        flat = {}
        for kind in ("image", "speech"):
            state = models[kind]
            check(label + " model and head " + kind, type(state) is dict and set(state) == {"model", "head"}
                  and type(state["model"]) is dict and type(state["head"]) is dict)
            model_keys = {r["name"] for r in arm["original_metadata"][kind]["actual_state_dict_schema"]}
            check(label + " original model schema " + kind, set(state["model"]) == model_keys)
            head_keys = {k.removeprefix(kind + ".context_head.") for k in expected
                         if k.startswith(kind + ".context_head.")}
            check(label + " complete context head " + kind, set(state["head"]) == head_keys and len(head_keys) == 2)
            for section in ("model", "head"):
                prefix = kind + ("." if section == "model" else ".context_head.")
                for name, value in sorted(state[section].items()):
                    logical = prefix + name
                    check(label + " tensor " + logical, logical not in flat and type(value) is torch.Tensor
                          and value.layout == torch.strided and value.device.type == "cpu"
                          and value.dtype == torch.float64 and not value.requires_grad)
                    flat[logical] = value
        check(label + " all expected keys", set(flat) == set(expected) and len(flat) == 48)
        identities = {n: tensor_identity(v) for n, v in sorted(flat.items())}
        check(label + " all tensor identities", identities == expected)
        return flat, identities

    loaded = {phase: torch.load(io.BytesIO(data), map_location="cpu", weights_only=True)
              for phase, data in source_bytes.items()}
    current, point = loaded["final"], loaded["initial"]
    check("final checkpoint envelope", type(current) is dict and set(current) == {"models", "accepted_steps", "generation"}
          and current["accepted_steps"] == 1 and current["generation"] == arm["updates"][0]["final_generation"])
    check("pre-update point envelope", type(point) is dict and set(point) == {"models", "generation"}
          and point["generation"] == arm["updates"][0]["generation"])
    source_flat, source_ids = {}, {}
    for phase in ("initial", "final"):
        source_flat[phase], source_ids[phase] = flatten(loaded[phase]["models"],
            arm[phase + "_parameter_identities"], phase)
    check("same full parameter schema", set(source_ids["initial"]) == set(source_ids["final"]))
    selected_ids = {n: pin for n, pin in source_ids["final"].items() if n.startswith("image.")}
    selected_ids.update({n: pin for n, pin in source_ids["initial"].items() if n.startswith("speech.")})
    models = dict(image=current["models"]["image"], speech=point["models"]["speech"])
    selected_flat, selected_ids = flatten(models, selected_ids, "selected")
    generation_basis = dict(schema="hepta.saved-route-checkpoint-generation.v1",
        selection=config["selection_identity"], parent_checkpoints=config["checkpoints"],
        route=dict(image="final", speech="initial"), parameter_identities=selected_ids,
        scientific_freeze=config["scientific_freeze"])
    generation = hashlib.sha256(canonical(generation_basis)).hexdigest()
    check("new artifact generation", generation not in (current["generation"], point["generation"]))
    checkpoint = dict(schema="hepta.saved-route-checkpoint.v1", architecture="context",
        models=models, generation=generation, generation_kind="content-route-checkpoint; not an episode Fence",
        generation_basis=generation_basis, original_metadata=arm["original_metadata"],
        accepted_steps_by_modality=dict(image=1, speech=0), production_activation=False,
        selected_before_test=True, test_reselection=False)
    REPORT["phase"] = "bounded_serialize_reload"
    buffer = BoundedBuffer()
    try:
        torch.save(checkpoint, buffer)
    except BaseException as exc:
        if buffer.failure is not None and buffer.failure is not exc:
            secondary(exc, "checkpoint_serialize_after_first_write_failure")
            raise buffer.failure
        raise
    if buffer.failure is not None:
        raise buffer.failure
    data = buffer.getvalue()
    check("one bounded checkpoint", 0 < len(data) <= CAP)
    output = ROOT / "ROUTED.context_ndu.image_final_speech_initial.pt"
    output_pin = write_new(output, data, CAP)
    returned = read_exact(output, output_pin, CAP)
    check("whole saved checkpoint bytes", returned == data)
    reloaded = torch.load(io.BytesIO(returned), map_location="cpu", weights_only=True)
    check("new schema and generation preserved", reloaded["schema"] == checkpoint["schema"]
          and reloaded["generation"] == generation and reloaded["generation_basis"] == generation_basis)
    again, again_ids = flatten(reloaded["models"], selected_ids, "reloaded")
    layouts = {}
    for name, value in selected_flat.items():
        other = again[name]
        check("reload value and layout " + name, torch.equal(value, other)
              and value.stride() == other.stride() and value.storage_offset() == other.storage_offset())
        layouts[name] = dict(stride=list(other.stride()), storage_offset=other.storage_offset())
    check("RNG unchanged", torch.equal(rng, torch.get_rng_state()))
    REPORT["phase"] = "source_after"
    after = {name: read_exact(INPUT / name, expected, 65536, False)
             for name, expected in config["source_contracts"].items()}
    check("source contracts unchanged", before == after)
    read_exact(INPUT / "results/RESULT.json", config["result_identity"], 262144, False)
    for name, expected in config["checkpoints"].items():
        read_exact(INPUT / "results/private" / name, expected, CAP, False)
    read_exact(archive, config["archive_identity"], 33554432, False)
    sync_root()
    REPORT.update(passed=True, sources_after=after, checkpoint=output_pin,
        checkpoint_path=str(output), generation=generation, generation_basis=generation_basis,
        selected_parameter_identities=again_ids, reloaded_layouts=layouts,
        all_original_48_per_checkpoint_verified=True, all_composed_48_verified=True,
        complete_model_and_head=True, checkpoints_unchanged=True,
        selected_before_test=True, test_reselection=False, load_state_dict_or_forward_executed=False,
        serving_cost_measured=False, source_fixed_private_archive=config["archive_identity"],
        source_selection=config["selection_identity"], python=sys.version.split()[0],
        torch=str(torch.__version__), cpu_threads=torch.get_num_threads(),
        torch_interop_threads=torch.get_num_interop_threads())


exit_code = 1
try:
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(110)
    resource.setrlimit(resource.RLIMIT_CPU, (110, 115))
    resource.setrlimit(resource.RLIMIT_AS, (16 << 30, 16 << 30))
    available = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {available[0]})
    raw = sys.stdin.buffer.read(262145)
    if len(raw) > 262144 or identity(raw) != dict(bytes=int(sys.argv[1]), sha256=sys.argv[2]):
        raise ValueError("exact bounded request")
    run(json.loads(raw))
    exit_code = 0
except BaseException as exc:
    REPORT["passed"] = False
    REPORT["first_error"] = error_record(exc, REPORT["phase"])
finally:
    signal.alarm(0)
    REPORT["elapsed_seconds"] = time.monotonic() - START
    REPORT["affinity"] = sorted(os.sched_getaffinity(0))
    REPORT["H_receipt_required"] = True
    result_pin = None
    if CREATED:
        try:
            result_pin = write_new(ROOT / "RESULT.json", canonical(REPORT), 262144)
            sync_root()
        except BaseException as exc:
            if REPORT["first_error"] is None:
                REPORT["first_error"] = error_record(exc, "result_retention")
            else:
                secondary(exc, "result_retention")
            REPORT["passed"] = False
            exit_code = 1
    summary = dict(passed=REPORT["passed"], first_error=REPORT["first_error"],
        secondary_errors=REPORT["secondary_errors"], result=result_pin,
        root_created=CREATED, checkpoint=REPORT.get("checkpoint"),
        generation=REPORT.get("generation"), model_forwards=0, model_backwards=0,
        new_training=0, production_activation=False)
    print(json.dumps(summary, sort_keys=True, allow_nan=False))
raise SystemExit(exit_code)
