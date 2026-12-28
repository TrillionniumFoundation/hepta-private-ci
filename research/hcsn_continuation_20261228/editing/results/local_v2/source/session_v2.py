"""Verified-byte cold readback; the original v1 implementation stays frozen."""
import copy
import json
from pathlib import Path

from . import session as v1
from .session import (HERE, SCHEMA, WORK, encoded, fingerprint, read_bytes,
                      read_json, require, sha, snapshots)


def sources():
    result = v1.sources()
    for path in (Path(__file__), HERE / "READBACK_V2.json"):
        result[path.name] = sha(path.read_bytes())
    return result


def verified_json(path, expected_sha256):
    raw = read_bytes(path, 65536)
    require(sha(raw) == expected_sha256, "verified JSON identity: " + path.name)
    return json.loads(raw, object_pairs_hook=snapshots._unique,
                      parse_constant=lambda value: require(False, "nonfinite JSON"))


class LocalSession(v1.LocalSession):
    """Same body/head semantics, with separately bound v2 readback sources."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._sources = sources()

    def _check(self):
        self._ledger["source_checks"] += 1
        require(sources() == self._sources, "source changed")
        require(snapshots.numerical_profile(self._model, "sequential") == self._binding["numerical_profile"],
                "execution profile changed")
        require(fingerprint(self._model, self._ledger) == self._identity, "actual model bytes changed")

    @classmethod
    def resume(cls, checkpoint, directory, *, expected_marker_sha256, expected_binding,
               expected_next_event_index):
        directory = Path(directory)
        marker = verified_json(directory / "ADOPTED.json", expected_marker_sha256)
        require(type(marker) is dict and set(marker) == {"schema", "transition_sha256"}
                and marker["schema"] == SCHEMA, "adoption marker schema")
        record = verified_json(directory / "transition.json", marker["transition_sha256"])
        snapshots.validate_binding(expected_binding)
        require(record["schema"] == SCHEMA and record["after_binding"] == expected_binding
                and record["next_event_index"] == expected_next_event_index
                and record["source"] == sources(), "resume identity contract")
        previous = record["before_binding"]
        session = cls(checkpoint, **{key: previous[key] for key in
            ("session_id", "encoder_id", "preprocess_id", "projection_id", "generation")},
            batch=previous["state_shape"][1])
        require(session._binding == previous and session._identity == record["before_identity"],
                "resume baseline differs")
        expected = copy.deepcopy(previous)
        expected["generation"] += 1
        expected["head_edit"] = {"manifest_sha256": sha(read_bytes(directory / "head_edit.json")),
                                 "arrays_sha256": sha(read_bytes(directory / "head_edit.npz"))}
        require(expected == expected_binding, "resume migration or patch identity")
        candidate, identity, head = session._patch_view(directory)
        require(identity == record["after_identity"] and head == record["head"], "resume actual model differs")
        b, a, snapshot = snapshots.load_snapshot(directory / "state.npz", expected_binding=expected_binding,
                                                 expected_next_event_index=expected_next_event_index)
        require(snapshot["snapshot_sha256"] == record["state_sha256"], "resume snapshot identity")
        session._model = candidate
        session._binding, session._identity = copy.deepcopy(expected_binding), identity
        session._b, session._a, session._cursor = b, a, expected_next_event_index
        session._check()
        return session
