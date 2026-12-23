"""Identity-checked loading without decoding labels, targets or held-out arrays."""
import importlib.util
import io
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import zipfile
import numpy as np

from records import header, sha

PROTOCOL_SHA256 = "73bbb0fb306533f41611148dbf82ec0bf87f4a529bcfc67f7aff7c3281c05976"
PARENT = {
    "bridge.py": "83af33e9b6bab95ea561d251c76ac47d0a5553f47ee8a477f52550df657c0e60",
    "source_loader.py": "45596f5fd6f026bc526d81472cdf2b42a51ffc75196f773030be8e6857a09be8",
    "SOURCE_MANIFEST.json": "edfb67fc7b4cf6bda9b4e30ed5688f732ddafd87e7d12c00e021329431a2ac98",
}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def checked_member(archive, manifest, name):
    raw = archive.read(name)
    entry = manifest[name]
    if len(raw) != entry["bytes"] or sha(raw) != entry["sha256"]:
        raise ValueError("Frozen archive member differs: "+name)
    return raw


def fingerprints(context):
    result = {"x": sha(header(context.x.dtype.str, context.x.shape)+context.x.tobytes()),
              "id": sha(header(context.ids.dtype.str, context.ids.shape)+context.ids.tobytes())}
    for key, (weights, body) in context.models.items():
        for kind, arrays in (("weights", weights), ("body", body)):
            for name, value in arrays.items():
                result["/".join(map(str, key))+"/"+kind+"/"+name] = sha(
                    header(value.dtype.str, value.shape)+value.tobytes())
    return result


def load_context(training_archive, original_archive, output):
    start = time.perf_counter()
    setup_started = start
    source = Path(__file__).parent
    raw_protocol = (source/"QUALIFICATION_PROTOCOL.json").read_bytes()
    if sha(raw_protocol) != PROTOCOL_SHA256:
        raise ValueError("Public qualification protocol differs")
    protocol = json.loads(raw_protocol)
    training_raw, original_raw = Path(training_archive).read_bytes(), Path(original_archive).read_bytes()
    if (len(training_raw) != protocol["training_archive_bytes"]
            or sha(training_raw) != protocol["training_archive_sha256"]
            or sha(original_raw) != protocol["original_archive_sha256"]):
        raise ValueError("Frozen input archive differs")
    parent, reference = output/"parent_source", output/"reference"
    parent.mkdir(); reference.mkdir()
    source_identities, checkpoint_identities, encoded = {}, {}, {}
    with zipfile.ZipFile(io.BytesIO(training_raw)) as archive:
        manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError("Duplicate training archive members")
        for name, expected in PARENT.items():
            raw = checked_member(archive, manifest, "source/"+name)
            if sha(raw) != expected:
                raise ValueError("Parent source pin differs: "+name)
            (parent/name).write_bytes(raw)
            source_identities["parent/"+name] = dict(bytes=len(raw), sha256=expected)
        for name, expected in protocol["reference_sha256"].items():
            raw = checked_member(archive, manifest, "reference/"+name)
            if sha(raw) != expected:
                raise ValueError("Physical source pin differs: "+name)
            path = reference/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            source_identities["reference/"+name] = dict(bytes=len(raw), sha256=expected)
        spec = protocol["checkpoints"]
        for seed in spec["seeds"]:
            for arm in spec["arms"]:
                for epoch in spec["epochs"]:
                    name = f"training_outputs/models/seed_{seed}/{arm}/epoch_{epoch}.npz"
                    raw = checked_member(archive, manifest, name)
                    encoded[seed, arm, epoch] = raw
                    checkpoint_identities[name] = manifest[name]
    with zipfile.ZipFile(io.BytesIO(original_raw)) as archive:
        manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
        name = protocol["real_inputs"]["member"]
        raw = checked_member(archive, manifest, name)
        train_identity = manifest[name]
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        x, ids = np.asarray(data["x"], np.float64), np.asarray(data["id"])
    if x.shape != (1078, 128) or ids.shape != (1078,):
        raise ValueError("Original training row shape differs")
    decode_wall = time.perf_counter()-start
    start = time.perf_counter()
    bridge = load_module("bridge", parent/"bridge.py")
    loader = load_module("ndu_vectorized_source_loader", parent/"source_loader.py")
    phase = loader.load_reference(reference)
    import_wall = time.perf_counter()-start
    start = time.perf_counter()
    scalar = bridge.PhaseBridge(phase)
    scalar_setup = time.perf_counter()-start
    start = time.perf_counter()
    module = load_module("ndu_vectorized_candidate", source/"vectorized.py")
    candidate = module.VectorizedPhaseBridge(phase)
    candidate_setup = time.perf_counter()-start
    checkpoint_started = time.perf_counter()
    models = {}
    for key, raw in encoded.items():
        with np.load(io.BytesIO(raw), allow_pickle=False) as data:
            expected = set(bridge.WEIGHT_SHAPES) | {"body/"+n for n in scalar.network.parameter_shapes()}
            if set(data.files) != expected:
                raise ValueError("Checkpoint arrays differ")
            weights = bridge.select_weights({n: data[n] for n in bridge.WEIGHT_SHAPES})
            body = scalar.check_body({n: data["body/"+n] for n in scalar.network.parameter_shapes()})
        models[key] = weights, body
    duplicates = []
    for seed in protocol["checkpoints"]["seeds"]:
        left, right = models[seed, "phase_fixed", 0], models[seed, "phase_trainable", 0]
        equal = all(a[n].dtype == b[n].dtype and a[n].shape == b[n].shape
                    and a[n].tobytes() == b[n].tobytes() for a, b in zip(left, right) for n in a)
        duplicates.append(dict(seed=seed, identical=equal))
        if not equal:
            raise ValueError("Frozen same-seed epoch-0 arrays differ")
    checkpoint_setup = time.perf_counter()-checkpoint_started
    context = SimpleNamespace(protocol=protocol, scalar=scalar, candidate=candidate,
        bridge=bridge, x=bridge.frozen(x[:128]),
        ids=np.frombuffer(ids[:128].tobytes(), ids.dtype).reshape(128), models=models,
        identities=dict(training_archive_sha256=sha(training_raw), original_archive_sha256=sha(original_raw),
            protocol_sha256=sha(raw_protocol), sources=source_identities, checkpoints=checkpoint_identities,
            train_member=train_identity, decoded_data_keys=["x", "id"], selected_ids=ids[:128].tolist(),
            epoch_zero_duplicates=duplicates),
        setup_seconds=dict(archive_source_and_input_decoding=decode_wall,
            parent_reference_import=import_wall, scalar_construction=scalar_setup,
            candidate_import_and_construction=candidate_setup,
            checkpoint_decode_and_validation=checkpoint_setup))
    context.before = fingerprints(context)
    context.setup_seconds["total_setup"] = time.perf_counter()-setup_started
    return context
