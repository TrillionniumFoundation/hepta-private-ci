"""Input-history checks on original event bytes; no model import or steps."""
from pathlib import Path
import json
import time

import numpy as np

from event_stream import EventHistoryV1, EventStreamV1, PERIOD_NS, sha


def rejects(action, expected):
    try:
        action()
    except ValueError as error:
        if str(error) != expected:
            raise AssertionError((str(error), expected)) from error
    else:
        raise AssertionError("accepted:" + expected)


def run():
    began = time.perf_counter()
    root = Path(__file__).resolve().parents[4]
    fixture = root / "codex-rs/hepta-neuron/fixtures/population-capsule-v1/EVENTS.npz"
    if sha(fixture.read_bytes()) != "0b1d58cccbfe873bee41676f03a7e1ee26b63c85417bece87902317d87ebee7e":
        raise ValueError("original_fixture_changed")
    with np.load(fixture, allow_pickle=False) as data:
        raw = data["raw"]
    members = tuple(f"original-row-{i}" for i in range(len(raw)))
    stream = EventStreamV1.from_array("1" * 64, members, raw[:, :40])
    packed = stream.to_bytes()
    assert EventStreamV1.from_bytes(packed, sha(packed)) == stream
    assert np.array_equal(stream.raw(), raw[:, :40]) and not stream.raw().flags.writeable
    history = EventHistoryV1.bind("2" * 64, stream, 40 * PERIOD_NS)
    extended = raw[:, :42].copy()
    extended[:, 40:, :] = np.asarray((.25, 1, -.5, 1, 0), dtype=np.float64)
    next_stream = EventStreamV1.from_array(stream.episode, members, extended)
    assert next_stream.prefix(40) == stream.prefix(40)
    history.admit("2" * 64, next_stream, 40 * PERIOD_NS, 42 * PERIOD_NS)
    mutated = extended.copy()
    mutated[0, 39, 0] += .01
    changed = EventStreamV1.from_array(stream.episode, members, mutated)
    rejects(lambda: history.admit("2" * 64, changed, 40 * PERIOD_NS, 42 * PERIOD_NS), "consumed_event_history_changed")
    rejects(lambda: history.admit("2" * 64, next_stream, 39 * PERIOD_NS, 42 * PERIOD_NS), "history_start_clock")
    rejects(lambda: history.admit("2" * 64, next_stream, 40 * PERIOD_NS, 41 * PERIOD_NS + 1), "history_target_clock")
    rejects(lambda: history.admit("2" * 64, next_stream, 40 * PERIOD_NS, 43 * PERIOD_NS), "history_target_extent")
    other = EventStreamV1.from_array("3" * 64, members, extended)
    rejects(lambda: history.admit("2" * 64, other, 40 * PERIOD_NS, 42 * PERIOD_NS), "history_episode_or_schema_changed")
    rejects(lambda: EventStreamV1.from_bytes(packed[:-1], sha(packed[:-1])), "event_full_payload_extent")
    mutated = extended.copy()
    mutated[0, 40, 1] = .5
    rejects(lambda: EventStreamV1.from_array(stream.episode, members, mutated), "event_payload_domain")
    rejects(lambda: EventHistoryV1.bind("2" * 64, stream, True), "history_clock_boundary")
    print(json.dumps({"full_roundtrip": True, "prefix_preserved_on_append": True,
                      "negative_cases": 8, "model_steps": 0, "new_fits": 0,
                      "seconds": time.perf_counter() - began}))


if __name__ == "__main__":
    run()
