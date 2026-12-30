"""Fixed 24 rejection cases. Each mutation is a retained negative fixture."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import shutil

import numpy as np
import torch

from ...foundation_20261227.artifacts import ArtifactError, read_manifest
from .. import source_profiles
from ..consumer import forward_checked, inspect_direct_stem_manifest, verify_direct_stem_archive
from ..session_state_v1 import load_snapshot
from .evidence import canonical, digest
from .model_checks import observe, need


def run_rejections(model, meter, evidence, checkpoint, inputs, initial, snapshot, binding):
    original = read_manifest(checkpoint)
    records = []
    root = evidence.root / "private" / "rejections"
    root.mkdir(parents=True, exist_ok=False)

    def expect(label, operation):
        evidence.remaining()
        evidence.live["current_rejection"] = label
        before = observe(model, meter, evidence)
        evidence.live["rejection_before"] = before
        error = None
        try:
            operation()
        except BaseException as caught:
            error = caught
        after = observe(model, meter, evidence)
        row = dict(name=label, before=before, after=after,
                   exception=None if error is None else dict(type=type(error).__name__, message=str(error)[:512]),
                   passed=isinstance(error, ValueError) and before == after)
        records.append(row)
        evidence.event("rejection", row)
        if not row["passed"]:
            if error is not None:
                raise error
            raise AssertionError("invalid input accepted: " + label)

    def metadata_case(label, mutate):
        value = deepcopy(original)
        mutate(value)
        path = root / label
        path.mkdir()
        data = canonical(value)
        evidence.put("private/rejections/" + label + "/manifest.json", data)
        expect(label, lambda: inspect_direct_stem_manifest(path))

    metadata_case("unknown_schema", lambda v: v["metadata"].update(schema="unknown"))
    metadata_case("wrong_profile", lambda v: v["metadata"].update(
        source_profile_id=source_profiles.LEGACY_PROFILE))
    metadata_case("wrong_profile_definition", lambda v: v["metadata"].update(source_profile_sha256="0"*64))
    metadata_case("wrong_compiler", lambda v: v["metadata"].update(compiler_source_sha256="0"*64))
    metadata_case("wrong_upstream", lambda v: v["metadata"]["source"]["normalized_sha256"].update(
        **{"model.py": "0"*64}))
    metadata_case("extra_metadata", lambda v: v["metadata"].update(unrecognized=True))
    metadata_case("wrong_typed_contract", lambda v: v["metadata"]["typed_contract"].update(unrecognized=True))
    metadata_case("wrong_config", lambda v: v["metadata"]["config"].update(width=65))
    metadata_case("wrong_construction", lambda v: v["metadata"]["construction"].update(random_weight_values=True))
    metadata_case("wrong_tensor_name", lambda v: v["tensors"][0].update(name="unexpected.weight"))
    metadata_case("wrong_tensor_shape", lambda v: v["tensors"][0].update(shape=[1, 1]))
    metadata_case("wrong_tensor_dtype", lambda v: v["tensors"][0].update(dtype="<f8"))

    x = torch.from_numpy(inputs.copy())
    bad_x = x.clone()
    bad_x[0, 0, 0] = 1.25
    short_state = [(pair[0][:, :-1], pair[1]) if i == 0 else pair
                   for i, pair in enumerate(initial)]
    bad_state = [(torch.full_like(pair[0], 1.25), pair[1]) if i == 0 else pair
                 for i, pair in enumerate(initial)]
    evidence.arrays("rejection_ports.npz", dict(
        input=x.numpy(), outside=bad_x.numpy(), wrong_state=bad_state[0][0].numpy()))
    expect("input_dtype", lambda: forward_checked(model, x.double(), state=initial))
    expect("input_box", lambda: forward_checked(model, bad_x, state=initial))
    expect("state_shape", lambda: forward_checked(model, x, state=short_state))
    expect("state_box", lambda: forward_checked(model, x, state=bad_state))

    profile_source = Path(source_profiles.__file__).read_bytes()
    upstream = Path(source_profiles.__file__).parent / "upstream"
    for changed in ("config.py", "model.py"):
        path = root / ("source_" + changed.removesuffix(".py"))
        (path / "upstream").mkdir(parents=True)
        evidence.put(str((path / "source_profiles.py").relative_to(evidence.root)), profile_source)
        for name in ("config.py", "model.py"):
            data = bytearray((upstream / name).read_bytes())
            if name == changed:
                data[0] ^= 1
            evidence.put(str((path / "upstream" / name).relative_to(evidence.root)), bytes(data))
        namespace = runpy.run_path(str(path / "source_profiles.py"))
        expect("source_" + changed, namespace["check_upstream_files"])
    evidence.json("private/rejections/unknown_source_profile.json", dict(profile="unknown"))
    expect("unknown_source_profile", lambda: source_profiles.check_upstream_files("unknown"))

    for field in ("consumer_source_sha256", "base_manifest_sha256", "generation"):
        changed = deepcopy(binding)
        changed[field] = changed[field]+1 if field == "generation" else "0"*64
        evidence.json("private/rejections/state_binding_" + field + ".json", changed)
        expect("snapshot_" + field, lambda b=changed: load_snapshot(
            snapshot, expected_binding=b, expected_next_event_index=2))
    evidence.json("private/rejections/state_cursor.json", dict(expected_next_event_index=3))
    expect("snapshot_cursor", lambda: load_snapshot(
        snapshot, expected_binding=binding, expected_next_event_index=3))

    bad_archive = root / "corrupt_payload"
    shutil.copytree(checkpoint, bad_archive)
    row = original["tensors"][0]["chunks"][0]
    path = bad_archive / row["file"]
    data = bytearray(path.read_bytes())
    data[-4] ^= 1
    import os
    with path.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    for member in bad_archive.iterdir():
        with member.open("r+b") as stream:
            os.fsync(stream.fileno())
    evidence.json("private/rejections/corrupt_payload_identity.json",
                  dict(file=row["file"], bytes=len(data), sha256=digest(data),
                       original_sha256=row["sha256"], fixture_not_historical=True))
    expect("payload_integrity", lambda: verify_direct_stem_archive(bad_archive))
    need(len(records) == 24, "fixed rejection count")
    return dict(passed=True, expected_count=24, records=records,
                additional_model_forward_calls=sum(row["after"]["meter"]["totals"]["root_entries"] -
                                                  row["before"]["meter"]["totals"]["root_entries"]
                                                  for row in records), pure_profile_module_loads=2,
                historical_checkpoint_constructed=False)
