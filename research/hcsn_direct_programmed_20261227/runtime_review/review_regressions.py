#!/usr/bin/env python3
"""Targeted independent checks of three session-contract corrections.

The numerical stand-ins do not load Torch or claim model/GPU qualification.
They exercise the actual StemSession boundary and checkpoint implementation.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import hashlib
import io
import json
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools/hcsn/direct_programmed_stem_20261227"))
import runtime as subject
from compile_weights import canonical, digest


class Tensor:
    def __init__(self, array):
        self.array = np.asarray(array)

    def to(self, *_):
        return self


class Torch:
    @staticmethod
    def from_numpy(array):
        return Tensor(array)


class UnexpectedModel:
    def __init__(self):
        self.calls = 0

    def __call__(self, *_args, **_kwargs):
        self.calls += 1
        raise AssertionError("invalid boolean features reached inference")


OWNER = {"principal": "local-review", "run": "fixture", "cell": "one"}


def host(source_hash):
    return SimpleNamespace(
        identity="a" * 64, runtime_sha256=source_hash,
        config=SimpleNamespace(layers=1, width=2), device="cpu",
        torch=Torch(), model=UnexpectedModel(),
    )


def snapshot(root, source_hash, generation=0):
    np.savez(root / "state.npz", layer_0_b=np.full((1, 2), .25, np.float32),
             layer_0_a=np.full((1, 2), .75, np.float32))
    value = {
        "schema": subject.PROFILE, "model_identity": "a" * 64,
        "runtime_sha256": source_hash, "owner_scope": OWNER,
        "generation": generation, "revision": 1, "steps": 1,
        "state_sha256": digest(root / "state.npz"), "state_path": "state.npz",
        "effect_authority": "none", "native_cell_port_adoption": False,
    }
    value["identity"] = hashlib.sha256(canonical(value)).hexdigest()
    (root / "manifest.json").write_bytes(canonical(value))
    return value


def fresh(session):
    return session.state is None and session.revision == 0 and session.steps == 0


def main():
    source_path = Path(subject.__file__).resolve()
    source_hash = digest(source_path)
    checks = {}

    runtime = host(source_hash)
    session = subject.StemSession(runtime, OWNER, 0)
    features = [[0.0] * 32]
    features[0][0] = True
    try:
        session.run(features, 0)
    except ValueError as exc:
        rejected, reason = True, str(exc)
    else:
        rejected, reason = False, None
    checks["mixed_boolean_features"] = {
        "rejected": rejected, "reason": reason,
        "model_calls": runtime.model.calls, "session_unchanged": fresh(session),
    }
    assert rejected and runtime.model.calls == 0 and fresh(session)

    with TemporaryDirectory(prefix="hcsn-runtime-generation-") as directory:
        root = Path(directory)
        snapshot(root, source_hash, False)
        session = subject.StemSession(host(source_hash), OWNER, 0)
        try:
            session.restore(root)
        except ValueError as exc:
            rejected, reason = True, str(exc)
        else:
            rejected, reason = False, None
        checks["boolean_generation"] = {
            "rejected": rejected, "reason": reason,
            "session_unchanged": fresh(session),
        }
        assert rejected and fresh(session)

    with TemporaryDirectory(prefix="hcsn-runtime-payload-") as directory:
        root = Path(directory)
        pinned = snapshot(root, source_hash)
        session = subject.StemSession(host(source_hash), OWNER, 0)
        original_load = subject.np.load
        observed = {}

        def overwrite_immediately_before_decode(file, *args, **kwargs):
            observed["decoder_received_bytes_buffer"] = isinstance(file, io.BytesIO)
            np.savez(root / "state.npz", layer_0_b=np.full((1, 2), .875, np.float32),
                     layer_0_a=np.full((1, 2), .75, np.float32))
            observed["in_place_overwrite_executed"] = True
            return original_load(file, *args, **kwargs)

        subject.np.load = overwrite_immediately_before_decode
        try:
            session.restore(root)
        finally:
            subject.np.load = original_load
        restored = float(session.state[0][0].array[0, 0])
        with original_load(root / "state.npz", allow_pickle=False) as archive:
            disk_value = float(archive["layer_0_b"][0, 0])
        observed.update({
            "restored_boundary": restored, "disk_boundary_after_overwrite": disk_value,
            "disk_digest_changed": digest(root / "state.npz") != pinned["state_sha256"],
            "restored_checked_bytes": restored == .25,
        })
        checks["checksum_decode_byte_binding"] = observed
        assert observed["decoder_received_bytes_buffer"]
        assert observed["in_place_overwrite_executed"] and observed["disk_digest_changed"]
        assert restored == .25 and disk_value == .875

    assert digest(source_path) == source_hash, "runtime changed during review"
    report = {
        "schema": "hcsn.runtime.targeted-contract-review.v2",
        "date": "2026-12-27", "runtime_sha256": source_hash,
        "previous_runtime_sha256": "2d9ec4abfe7312108ef4347a82b647f3c70eeedd5139be50722b7cd53a078049",
        "scope": "Three actual session-contract regressions; numerical stand-ins, no Torch/model/GPU qualification.",
        "runtime_source_unchanged_during_review": True,
        "all_three_defects_closed": True, "checks": checks,
    }
    destination = Path(__file__).with_name("review_v2.json")
    destination.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
