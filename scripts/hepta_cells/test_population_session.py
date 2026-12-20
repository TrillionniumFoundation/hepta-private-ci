"""Real artifacts and SQLite owners exercise request version pinning."""

from dataclasses import asdict
import json
from pathlib import Path
import tempfile
import threading
import unittest

import numpy as np

from .bundle import Bundle
from .component_types import (
    CellError,
    OwnerLimits,
    Qualification,
    RequestConflict,
    digest,
)
from .deterministic import NumericAlgorithm
from .lifecycle import CellOwner
from .population_closure import load_model, save_model
from .population_session import PopulationSessions
from .temporal import TemporalConfig, TemporalKernel
from .temporal_component import TemporalComponent
from .test_group_adoption import fixture, request, snapshot


class ArtifactRegistry:
    """Load immutable on-disk MEM/GRU artifacts by identity, never by latest tag."""

    def __init__(self, root, sources=None, candidates=None):
        self.root = root
        if sources is not None:
            root.mkdir()
            index = {}
            for tag, components in (("parent", sources), ("candidate", candidates)):
                for name in ("mem", "pred"):
                    save_model(root, name, tag, components[name])
                    index[components[name].identity.digest] = dict(
                        cell_id=name,
                        tag=tag,
                        config=asdict(components[name].kernel.config)
                        if name == "pred"
                        else None,
                    )
            (root / "index.json").write_text(json.dumps(index))
        self.index = json.loads((root / "index.json").read_text())

    def __call__(self, part, binding):
        if part.cell_id in ("mem", "pred"):
            entry = self.index[binding["identity_digest"]]
            name, tag = entry["cell_id"], entry["tag"]
            if name == "pred":
                record = json.loads((self.root / f"{name}-{tag}.json").read_text())
                kernel, _ = TemporalKernel.restore_checkpoint(
                    self.root / f"{name}-{tag}.npz",
                    expected_sha256=record["checkpoint_sha256"],
                    cell_id=name,
                    config=TemporalConfig(**entry["config"]),
                )
                return TemporalComponent(
                    kernel, Bundle(**record["bundle"]), part.run_id
                )
            return load_model(self.root, name, tag, part.run_id)
        return NumericAlgorithm("dot", binding["identity"]["bundle_digest"])


def complete_prediction(session):
    cue = session.payload["cue"]
    for cursor, observation in enumerate(([cue, 0.0], [0.0, 1.0])):
        session.step(
            "pred",
            f"observe:{cursor}",
            dict(operation="observe", cursor=cursor, observation=observation),
        )
    return session.step("pred", "predict", dict(operation="predict", action=[0.0]))


def expected_prediction(component, episode):
    state = component.kernel.initial_state(episode)
    for cursor, observation in enumerate(([1.0, 0.0], [0.0, 1.0])):
        state = component.kernel.observe(
            state, observation, episode_id=episode, cursor=cursor
        )
    return component.kernel.predict(state, [0.0], episode_id=episode).tolist()


def full_snapshot(owner):
    value = snapshot(owner)
    for name in (
        "group_rollbacks",
        "population_sessions",
        "population_session_members",
    ):
        value[name] = [
            list(row)
            for row in owner.db.execute(f"SELECT * FROM {name} ORDER BY rowid")
        ]
    return value


class PopulationSessionTests(unittest.TestCase):
    def test_request_resumes_old_components_after_other_owner_adopts_new_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, sources, candidates = fixture(root)
            registry = ArtifactRegistry(root / "artifacts", sources, candidates)
            sessions = PopulationSessions(owner, registry)
            old = sessions.open(
                "request:old", {"protocol": "paired-test-v1", "cue": 1.0}
            )
            pinned = old.snapshot
            mem = old.step("mem", "classify", {"inputs": [[1.0, 0.0]]})
            members, qualified = request(owner, sources, candidates)
            owner.close()
            writer = CellOwner(
                root / "owner.sqlite", qualify_group=lambda q: q == qualified
            )
            writer.adopt_group(members, qualified)
            writer.close()
            resumed_owner = CellOwner(root / "owner.sqlite")
            try:
                sessions = PopulationSessions(
                    resumed_owner, ArtifactRegistry(root / "artifacts")
                )
                resumed = sessions.resume("request:old")
                self.assertEqual(resumed.snapshot, pinned)
                before_replay = full_snapshot(resumed_owner)
                self.assertEqual(
                    resumed.step("mem", "classify", {"inputs": [[1.0, 0.0]]}), mem
                )
                self.assertEqual(full_snapshot(resumed_owner), before_replay)
                old_pred = complete_prediction(resumed)
                self.assertEqual(
                    old_pred["identity_digest"], sources["pred"].identity.digest
                )
                self.assertEqual(
                    old_pred["output"]["logits"],
                    expected_prediction(
                        sources["pred"], resumed.partition("pred").run_id
                    ),
                )
                fresh = sessions.open(
                    "request:new", {"protocol": "paired-test-v1", "cue": 1.0}
                )
                new_mem = fresh.step("mem", "classify", {"inputs": [[1.0, 0.0]]})
                new_pred = complete_prediction(fresh)
                self.assertEqual(
                    [new_mem["identity_digest"], new_pred["identity_digest"]],
                    [candidates[n].identity.digest for n in ("mem", "pred")],
                )
                self.assertEqual(
                    new_pred["output"]["logits"],
                    expected_prediction(
                        candidates["pred"], fresh.partition("pred").run_id
                    ),
                )
                self.assertNotEqual(
                    new_mem["output"]["logits"], mem["output"]["logits"]
                )
                self.assertNotEqual(
                    new_pred["output"]["logits"], old_pred["output"]["logits"]
                )
                self.assertEqual(
                    old_pred["session"],
                    dict(
                        request_id="request:old",
                        session_digest=pinned["session_digest"],
                    ),
                )
                self.assertEqual(
                    sessions.open("request:old", resumed.payload).snapshot, pinned
                )
            finally:
                resumed_owner.close()

    def test_concurrent_adoption_cannot_interleave_session_partition_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, sources, candidates = fixture(root)
            registry = ArtifactRegistry(root / "artifacts", sources, candidates)
            members, qualified = request(owner, sources, candidates)
            ready, loading, write_started = (
                threading.Event(),
                threading.Event(),
                threading.Event(),
            )
            failures = []

            def adopt():
                writer = CellOwner(
                    root / "owner.sqlite", qualify_group=lambda q: q == qualified
                )
                try:
                    writer.db.set_trace_callback(
                        lambda sql: (
                            write_started.set() if sql == "BEGIN IMMEDIATE" else None
                        )
                    )
                    ready.set()
                    if not loading.wait(10):
                        raise AssertionError("session did not reach artifact loading")
                    writer.adopt_group(members, qualified)
                except BaseException as error:
                    failures.append(error)
                finally:
                    writer.close()

            worker = threading.Thread(target=adopt)
            worker.start()
            try:
                self.assertTrue(ready.wait(10))

                def load(part, binding):
                    loading.set()
                    if not write_started.wait(10):
                        raise AssertionError(
                            "concurrent owner did not attempt its write transaction"
                        )
                    return registry(part, binding)

                current = PopulationSessions(owner, load).open(
                    "request:racing", {"cue": 1.0}
                )
                worker.join(10)
                self.assertFalse(worker.is_alive())
                self.assertEqual(failures, [])
                self.assertEqual(
                    [
                        current.snapshot["bindings"][n]["identity_digest"]
                        for n in ("mem", "pred")
                    ],
                    [sources[n].identity.digest for n in ("mem", "pred")],
                )
                self.assertEqual(
                    complete_prediction(current)["output"]["logits"],
                    expected_prediction(
                        sources["pred"], current.partition("pred").run_id
                    ),
                )
                following = PopulationSessions(owner, registry).open(
                    "request:following", {"cue": 1.0}
                )
                self.assertEqual(
                    [
                        following.snapshot["bindings"][n]["identity_digest"]
                        for n in ("mem", "pred")
                    ],
                    [candidates[n].identity.digest for n in ("mem", "pred")],
                )
            finally:
                loading.set()
                worker.join(10)
                owner.close()

    def test_failed_initialization_or_capacity_leaves_no_half_session(self):
        for mode in ("initialization", "capacity"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                owner, sources, candidates = fixture(
                    root,
                    limits=OwnerLimits(max_cells=12) if mode == "capacity" else None,
                )
                registry = ArtifactRegistry(root / "artifacts", sources, candidates)

                def load(part, binding):
                    component = registry(part, binding)
                    if mode == "initialization" and part.cell_id == "pred":

                        def fail():
                            raise RuntimeError(
                                "initialization interrupted after earlier partitions"
                            )

                        component.initial_state = fail
                    return component

                try:
                    before = full_snapshot(owner)
                    with self.assertRaises(
                        RuntimeError if mode == "initialization" else CellError
                    ):
                        PopulationSessions(owner, load).open(
                            "request:failed", {"cue": 1.0}
                        )
                    self.assertEqual(full_snapshot(owner), before)
                    self.assertFalse(owner.db.in_transaction)
                finally:
                    owner.close()

    def test_other_owner_cannot_transition_a_request_partition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, sources, candidates = fixture(root)
            registry = ArtifactRegistry(root / "artifacts", sources, candidates)
            session = PopulationSessions(owner, registry).open(
                "request:fixed", {"cue": 1.0}
            )
            part = session.partition("mem")
            component = registry(part, session.snapshot["bindings"]["mem"])
            checkpoint = owner.checkpoint(part)
            writer = CellOwner(root / "owner.sqlite", qualify=lambda _: True)
            try:
                before = full_snapshot(owner)
                for change in (
                    lambda: writer.reset(part, component, component.identity.digest),
                    lambda: writer.rollback(part, component, component.identity.digest),
                    lambda: writer.restore(
                        part, component, checkpoint["digest"], component.identity.digest
                    ),
                    lambda: writer.adopt(
                        part,
                        candidates["mem"],
                        Qualification(
                            component.identity.digest,
                            candidates["mem"].identity.digest,
                            digest("separate authorization"),
                        ),
                    ),
                ):
                    with self.assertRaisesRegex(
                        CellError, "request session partitions"
                    ):
                        change()
                    self.assertEqual(full_snapshot(owner), before)
            finally:
                writer.close()
                owner.close()

    def test_request_conflicts_wrong_or_missing_artifact_do_not_change_versions_or_budget(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner, sources, candidates = fixture(root)
            registry = ArtifactRegistry(root / "artifacts", sources, candidates)
            sessions = PopulationSessions(owner, registry)
            session = sessions.open("request:binding", {"cue": 1.0})
            try:
                before = full_snapshot(owner)
                for payload, views in (
                    ({"cue": -1.0}, None),
                    ({"cue": 1.0}, {"mem": {"keys": []}}),
                ):
                    with self.assertRaises(RequestConflict):
                        sessions.open("request:binding", payload, views)
                copied = session.snapshot
                copied["bindings"]["mem"]["identity_digest"] = "0" * 64
                self.assertEqual(
                    session.snapshot["bindings"]["mem"]["identity_digest"],
                    sources["mem"].identity.digest,
                )
                wrong = PopulationSessions(
                    owner, lambda part, binding: candidates["mem"]
                ).resume("request:binding")
                with self.assertRaisesRegex(CellError, "different pinned"):
                    wrong.step("mem", "read", {"inputs": [[1.0, 0.0]]})
                (root / "artifacts" / "mem-parent.npz").unlink()
                missing = sessions.resume("request:binding")
                with self.assertRaises(FileNotFoundError):
                    missing.step("mem", "read", {"inputs": [[1.0, 0.0]]})
                self.assertEqual(full_snapshot(owner), before)
            finally:
                owner.close()


if __name__ == "__main__":
    unittest.main()
