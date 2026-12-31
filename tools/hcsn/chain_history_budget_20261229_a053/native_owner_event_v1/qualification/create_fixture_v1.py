"""Create an explicit NumPy software fixture from fixed original parameter bytes."""
from pathlib import Path
import hashlib
import io
import json
import os
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "actual-v1" / "fixture"
RAW_PIN = (156746, "a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e")


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def write(name, raw):
    with (OUT / name).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    import numpy as np
    source_raw = (ROOT / "source-baseline/hepta_hcsn_leased_stem_v1.npz").read_bytes()
    assert pin(source_raw) == RAW_PIN
    sys.path.insert(0, str(ROOT / "runtime-source"))
    from tools.hcsn.leased_stem_20261230.model import Stem, HCSNConfig, runtime_id
    from tools.hcsn.leased_stem_20261230.owner import Owner
    with np.load(io.BytesIO(source_raw), allow_pickle=False, max_header_size=4096) as archive:
        old_meta = json.loads(archive["metadata"].tobytes())
        old_arrays = {k: archive[k].copy() for k in archive.files if k != "metadata"}
    assert old_meta["runtime"] != runtime_id()
    try:
        Stem.loads(source_raw)
    except ValueError as error:
        assert str(error) == "model schema/runtime changed"
        original_refusal = str(error)
    else:
        raise AssertionError("original environment-bound payload unexpectedly accepted")
    # One constructor, using all original parameters without solving or training.
    fixture = Stem(
        HCSNConfig(**json.loads(old_meta["config"])),
        {k: v for k, v in old_arrays.items()
         if k not in ("readout", "rates", "memory_weights")},
        old_arrays["readout"], old_arrays["rates"], old_arrays["memory_weights"],
        encoder=old_meta["encoder"], backend="numpy",
        parent=old_meta["parent"], contract=old_meta["contract"],
        exact_receipt=old_meta["exact_receipt"],
    )
    fixture_raw = fixture.dumps()
    with np.load(io.BytesIO(fixture_raw), allow_pickle=False) as archive:
        new_meta = json.loads(archive["metadata"].tobytes())
        new_arrays = {k: archive[k].copy() for k in archive.files if k != "metadata"}
    assert set(old_arrays) == set(new_arrays)
    array_checks = []
    for name in sorted(old_arrays):
        before, after = old_arrays[name], new_arrays[name]
        equal = (before.dtype.str == after.dtype.str and before.shape == after.shape
                 and before.tobytes() == after.tobytes())
        assert equal and np.isfinite(after).all()
        array_checks.append(dict(name=name, dtype=before.dtype.str,
                                 shape=list(before.shape), bytes=before.nbytes,
                                 sha256=hashlib.sha256(before.tobytes()).hexdigest(),
                                 unchanged=equal))
    assert set(old_meta) == set(new_meta)
    changed = [k for k in sorted(old_meta) if old_meta[k] != new_meta[k]]
    assert old_meta["backend"] == "hia-f64"
    assert new_meta["backend"] == "numpy"
    assert changed == ["backend", "core_id", "identity", "runtime"]
    assert new_meta["runtime"] == runtime_id()
    assert Stem.loads(fixture_raw).identity == fixture.identity
    write("CURRENT_NUMPY_FIXTURE.npz", fixture_raw)
    database = OUT / "BASE_OWNER.sqlite"
    assert not database.exists()
    owner = Owner(database)
    try:
        owner.register("fixture-cell", "native-event-software-fixture", fixture)
        owner.begin("fixture-cell", "fixture-lease")
        counts = {table: owner.db.execute("SELECT count(*) FROM " + table).fetchone()[0]
                  for table in ("models", "cells", "lineage", "sessions", "events")}
        assert counts == dict(models=1, cells=1, lineage=1, sessions=1, events=0)
        assert owner.db.execute("SELECT cursor,closed FROM sessions").fetchone() == (0, 0)
    finally:
        owner.close()
    assert not database.with_name(database.name + "-wal").exists()
    assert not database.with_name(database.name + "-shm").exists()
    assert (ROOT / "source-baseline/hepta_hcsn_leased_stem_v1.npz").read_bytes() == source_raw
    result = dict(
        schema="a053.owner-native-event.fixture.v1", success=True,
        source_commit="ce74c9f0c8a7d09748f91271f39b8fe4f5457853",
        original_payload=dict(bytes=RAW_PIN[0], sha256=RAW_PIN[1]),
        original_metadata=old_meta, original_load_refusal=original_refusal,
        derived_metadata=new_meta, changed_metadata_keys=changed,
        array_checks=array_checks, arrays_unchanged=True,
        fixture_payload=dict(zip(("bytes", "sha256"), pin(fixture_raw))),
        database=dict(zip(("bytes", "sha256"), pin(database.read_bytes()))),
        table_counts=counts,
        original_payload_modified=False, original_payload_currently_loadable=False,
        current_runtime_software_fixture_only=True,
        explicit_backend_change="hia-f64-to-numpy",
        original_HIA_execution_qualified=False,
        explicit_rebinding_constructors=1, fresh_weight_generation=0,
        Stem_step_calls=0, history_readout_calls=0, training_calls=0, solver_calls=0,
        inference_trajectories=0, model_adoption_calls=0, existing_Owner_databases_touched=0,
    )
    write("RESULTS.json", (json.dumps(result, indent=2, allow_nan=False) + "\n").encode())
    print(json.dumps({"fixture_created": True, "arrays_unchanged": True,
                      "changed_metadata_keys": changed, "Stem_step_calls": 0}))


if __name__ == "__main__":
    main()
