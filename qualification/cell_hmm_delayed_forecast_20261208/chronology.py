"""Control-layer label release and immutable forecast records; no Model import."""
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

from records import canonical, packed, sha, write_json


class ChronologyRefusal(ValueError):
    pass


@dataclass(frozen=True)
class ObservedEpisode:
    episode: int
    evidence_id: str
    history: np.ndarray
    history_digest: str


@dataclass(frozen=True)
class ReleasedLabel:
    episode: int
    evidence_id: str
    history_digest: str
    value: int
    released_tick: int


class ReleaseSchedule:
    """A simulated visibility boundary, not external custody or data authorization."""

    def __init__(self, repeat, dataset, delay, arms, directory):
        self.repeat, self._data, self.delay = repeat, dataset, delay
        self.arms, self.directory = tuple(arms), Path(directory)
        self.directory.mkdir(parents=True, exist_ok=False)
        self.clock, self.events, self.forecasts, self._released = -1, [], {}, set()
        self.views, self._view_commitments, self._released_labels = {}, {}, {}

    def event(self, kind, **fields):
        row = {"order": len(self.events), "tick": self.clock, "kind": kind, **fields}
        self.events.append(row)
        write_json(self.directory / "events" / (str(row["order"]).zfill(5) + ".json"), row)

    def tick(self, value):
        if type(value) is not int or value != self.clock + 1:
            raise ChronologyRefusal("TICK_ORDER")
        self.clock = value
        self.event("tick")

    def observe(self, episode):
        if episode != self.clock or episode >= len(self._data["target"]):
            raise ChronologyRefusal("OBSERVATION_NOT_AVAILABLE")
        if episode not in self.views:
            history = self._data["observed"][episode:episode+1].copy()
            history.setflags(write=False)
            value = ObservedEpisode(episode, "hmm:" + str(self.repeat) + ":train:" + str(episode),
                                    history, sha(canonical(packed(history))))
            self.views[episode] = value
            self._view_commitments[episode] = (value.evidence_id, value.history_digest, history.shape[1])
            self.event("observation_available", episode=episode, history_digest=value.history_digest,
                       observations=history.shape[1], target_body_disclosed=False)
        return self.views[episode]

    def commit(self, arm, view, logits, checkpoint, state_digest):
        if arm not in self.arms or view.episode != self.clock or view.episode not in self._view_commitments:
            raise ChronologyRefusal("FORECAST_IDENTITY")
        expected_id, expected_history, expected_length = self._view_commitments[view.episode]
        if view.evidence_id != expected_id or view.history_digest != expected_history:
            raise ChronologyRefusal("FORECAST_IDENTITY")
        if view.history.shape[1] != expected_length or sha(canonical(packed(view.history))) != expected_history:
            raise ChronologyRefusal("FORECAST_HISTORY")
        key = (arm, view.episode)
        if key in self.forecasts:
            raise ChronologyRefusal("FORECAST_EXISTS")
        assert logits.shape == (1, 2) and np.isfinite(logits).all()
        # Intentionally no label, allowed mask or target-body commitment.
        record = {"schema": "hepta.hmm-observed-forecast.v1", "arm": arm,
                  "episode": view.episode, "evidence_id": view.evidence_id,
                  "history": packed(view.history), "history_digest": view.history_digest,
                  "observation_cutoff": view.history.shape[1], "target_time": view.history.shape[1] + 1,
                  "logits": packed(logits), "checkpoint": checkpoint, "checkpoint_digest": state_digest}
        raw = canonical(record)
        path = self.directory / "forecasts" / arm / (str(view.episode).zfill(3) + ".json")
        from records import write_bytes
        write_bytes(path, raw)
        self.forecasts[key] = {"sha256": sha(raw), "logits": logits.copy(), "path": str(path)}
        self.event("forecast_committed", arm=arm, episode=view.episode, forecast_sha256=sha(raw))
        return self.forecasts[key]["sha256"]

    def release(self, episode):
        if episode + self.delay != self.clock or not (0 <= episode < len(self._data["target"])):
            raise ChronologyRefusal("LABEL_NOT_DUE")
        if self.clock < len(self._data["target"]) and any((arm, self.clock) not in self.forecasts for arm in self.arms):
            raise ChronologyRefusal("FORECASTS_NOT_COMMITTED")
        if any((arm, episode) not in self.forecasts for arm in self.arms) or episode in self._released:
            raise ChronologyRefusal("LABEL_RELEASE_STATE")
        view = self.views[episode]
        # latent[:, 0] is Z_1; latent[:, T] is Z_(T+1).
        value = int(self._data["latent"][episode, view.history.shape[1]])
        assert value == int(self._data["target"][episode])
        label = ReleasedLabel(episode, view.evidence_id, view.history_digest, value, self.clock)
        self._released.add(episode)
        self._released_labels[episode] = canonical(vars(label))
        self.event("label_released", episode=episode, value=value, target_time=view.history.shape[1]+1,
                   original_forecasts={arm: self.forecasts[(arm, episode)]["sha256"] for arm in self.arms})
        return label

    def verify_replay(self, view, label):
        if type(label) is not ReleasedLabel:
            raise ChronologyRefusal("RELEASED_LABEL_IDENTITY")
        if label.episode not in self._released or label.released_tick > self.clock:
            raise ChronologyRefusal("LABEL_UNRELEASED")
        if canonical(vars(label)) != self._released_labels[label.episode]:
            raise ChronologyRefusal("RELEASED_LABEL_IDENTITY")
        original = self.views.get(label.episode)
        if original is None or view.episode != label.episode or view.evidence_id != label.evidence_id:
            raise ChronologyRefusal("REPLAY_IDENTITY")
        actual = sha(canonical(packed(view.history)))
        if actual != label.history_digest or actual != original.history_digest:
            raise ChronologyRefusal("REPLAY_HISTORY")
        return original

    def finish(self):
        assert len(self._released) == len(self._data["target"])
        for episode in self._released:
            releases = [row for row in self.events if row["kind"] == "label_released" and row["episode"] == episode]
            forecasts = [row for row in self.events if row["kind"] == "forecast_committed" and row["episode"] == episode]
            assert len(releases) == 1 and len(forecasts) == len(self.arms)
            assert max(row["order"] for row in forecasts) < releases[0]["order"]
        return {"episodes": len(self._released), "forecasts": len(self.forecasts),
                "events": len(self.events), "future_target_bodies_before_release": 0}


class EvaluationArchive:
    """Expose observations first; return labels only after all arm logits are saved."""

    def __init__(self, dataset, arms, directory):
        self._data, self.arms, self.directory = dataset, tuple(arms), Path(directory)
        self.directory.mkdir(parents=True, exist_ok=False)
        self._predictions = {}

    def observations(self):
        observed = self._data["observed"].copy()
        observed.setflags(write=False)
        return observed

    def commit(self, arm, logits, checkpoint):
        assert arm in self.arms and arm not in self._predictions
        assert logits.shape == (len(self._data["target"]), 2) and np.isfinite(logits).all()
        record = {"arm": arm, "logits": packed(logits), "checkpoint": checkpoint,
                  "history_digest": sha(canonical(packed(self._data["observed"]))),
                  "target_body_disclosed": False}
        write_json(self.directory / (arm + ".json"), record)
        self._predictions[arm] = logits.copy()

    def labels_for_scoring(self):
        if set(self._predictions) != set(self.arms):
            raise ChronologyRefusal("EVALUATION_PREDICTIONS_UNSEALED")
        write_json(self.directory / "SEALED.json", {"arms": list(self.arms), "prediction_files_complete": True})
        return self._data["target"].copy()
