"""CPU600 task entry after public-source extraction; private bytes remain inputs."""
import json
import os
from pathlib import Path
import stat
import sys
import time
from types import SimpleNamespace
import zipfile
from execution_binding import MAX_FILE, checked_json, identity, relative
from native_admission import admit, unique_json

BANK_CONTAINER_SHA = "173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5"
BANK_MANIFEST_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"


def write_new(path, raw):
    path = Path(path)
    if len(raw) > MAX_FILE:
        raise ValueError("An installed source/input/receipt exceeds the native per-file cap")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("Short create-only task write")
        stream.flush()
        os.fsync(stream.fileno())


def private_bytes(input_root, config, role):
    name = config["input_roles"][role]
    raw = (input_root/name).read_bytes()
    if identity(raw) != config["inputs"][name]:
        raise ValueError("A genuine private input changed after native admission")
    return raw


def install_bank(raw, destination):
    """Unpack opaque original records, without interpreting a media codec."""
    if identity(raw)["sha256"] != BANK_CONTAINER_SHA:
        raise ValueError("The original complete sixteen-context bank container differs")
    import io
    destination = Path(destination)
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    names, total, manifests = set(), 0, []
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        if not 1 <= len(members) <= 512:
            raise ValueError("Bounded original bank member count")
        for member in members:
            name = member.filename.rstrip("/") if member.is_dir() else member.filename
            path = relative(name)
            mode = member.external_attr >> 16
            if (name in names or member.flag_bits & 1 or stat.S_ISLNK(mode)
                    or (stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR))
                    or member.file_size > MAX_FILE):
                raise ValueError("Regular bounded original bank members required")
            names.add(name)
            if member.is_dir():
                (destination/path).mkdir(mode=0o700, parents=True, exist_ok=True)
                continue
            total += member.file_size
            if total > 4 << 20:
                raise ValueError("Original expanded bank extent exceeded")
            contents = archive.read(member)
            if len(contents) != member.file_size:
                raise ValueError("Original bank member length differs")
            write_new(destination/path, contents)
            if path.name == "BANK_MANIFEST.json":
                if identity(contents)["sha256"] != BANK_MANIFEST_SHA:
                    raise ValueError("Original complete bank manifest differs")
                manifests.append(destination/path)
    if len(manifests) != 1:
        raise ValueError("One complete original bank manifest required")
    return manifests[0].parent


def input_view(config, input_root, root, admission):
    role = config["role"]
    if role == "qualification":
        return {}
    view = root/"natural_memory_input_view"
    view.mkdir(mode=0o700, exist_ok=False)
    result = {}
    timing_raw = private_bytes(input_root, config, "time_admission")
    write_new(view/"TIME_ADMISSION.json", timing_raw)
    result.update(time_admission=str(view/"TIME_ADMISSION.json"),
                  time_admission_sha256=identity(timing_raw)["sha256"])
    if role == "prepare":
        for logical, name in (("head8", "head8.f32le"), ("head8_layout", "head8.layout.json")):
            write_new(view/name, private_bytes(input_root, config, logical))
            result[logical] = str(view/name)
    elif role == "candidate":
        data = unique_json(private_bytes(input_root, config, "slice_metadata"))
        if set(data) != {"original_utf8_records", "checkpoint_relative_name"}:
            raise ValueError("Exact bounded predecessor slice transport required")
        slice_root = view/"preparation_slice"
        slice_root.mkdir(mode=0o700)
        for name, text in data["original_utf8_records"].items():
            if not isinstance(text, str) or name.endswith(".words"):
                raise ValueError("Checkpoint binary words cannot be hidden in metadata")
            write_new(slice_root/relative(name), text.encode("utf-8"))
        checkpoint = relative(data["checkpoint_relative_name"])
        if checkpoint.suffix != ".words":
            raise ValueError("The complete checkpoint must have its separate binary input")
        write_new(slice_root/checkpoint, private_bytes(input_root, config, "checkpoint"))
        result.update(preparation_slice=str(slice_root),
            preparation_slice_sha256=config["preparation_slice_sha256"],
            candidate=config["candidate"], split=config["split"], training_seal_sha256=None,
            training_seal=None)
        if config["split"] == "eval":
            raw = private_bytes(input_root, config, "training_seal")
            if identity(raw)["sha256"] != config["training_seal_sha256"]:
                raise ValueError("The externally fixed training seal differs")
            write_new(view/"TRAINING_SEAL.json", raw)
            result.update(training_seal=str(view/"TRAINING_SEAL.json"),
                          training_seal_sha256=config["training_seal_sha256"])
        from checkpoint_slice import admit as admit_slice
        _, prepared, descriptor = admit_slice(slice_root, config["preparation_slice_sha256"],
                                              config["candidate"], admission)
        if config["split"] == "eval":
            from cohort_seal import admit_training_seal
            admit_training_seal(result["training_seal"], result["training_seal_sha256"],
                                descriptor["preparation_manifest_sha256"], prepared, admission)
    else:
        raise ValueError("Declared finite task role required")
    # Even opaque bank-member extraction is after the eval selection gate.
    result["bank_root"] = str(install_bank(private_bytes(input_root, config, "bank"), view/"bank"))
    return result


def main(config, source_root, entry_path, entry_started):
    root = Path.cwd().resolve()
    report = {"schema": "natural-memory-private-entry-execution-v1", "request_id": config["request_id"],
              "role": config["role"], "entry_reached_success": False, "automatic_retry": False}
    try:
        native, inputs = admit(config, entry_path)
        report["native_admission"] = native
        os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                          CUDA_VISIBLE_DEVICES="")
        arguments = {**config["scientific_arguments"],
            "core_root": str(source_root/"core"), "upstream_root": str(source_root/"upstream"),
            "environment_lock": str(source_root/"environment/ENVIRONMENT_LOCK.json"),
            "request_id": config["request_id"], "role": config["role"],
            "output": str(root/"natural_memory_science"), "archive_prefix": str(root/"natural_originals")}
        from run_task import run
        report["result"] = run(SimpleNamespace(**arguments), native, entry_started,
                               input_config=config, input_root=inputs)
        report["entry_reached_success"] = True
    except Exception as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)[:2000]}
        raise
    finally:
        report["entry_elapsed_seconds"] = time.perf_counter()-entry_started
        report["native_after_attestation_and_exit_are_collected_by_operator"] = True
        raw = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
        write_new(root/"ENTRY_EXECUTION.json", raw)
        print(json.dumps({"entry_reached_success": report["entry_reached_success"],
                          "role": config["role"], "execution_receipt": identity(raw)}, sort_keys=True), flush=True)
