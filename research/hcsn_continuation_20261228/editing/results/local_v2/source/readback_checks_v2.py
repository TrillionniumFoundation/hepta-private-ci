"""Deterministic read-replacement controls; no new neural forward is run."""
import copy
import os
import shutil

import numpy as np
from . import session_v2 as runtime


def qualify_readback(checkpoint, adopted_directory, expected, output, live, check):
    for trigger in ("ADOPTED.json", "transition.json"):
        directory = output / ("read_swap_" + trigger.removesuffix(".json"))
        shutil.copytree(adopted_directory, directory)
        record = runtime.read_json(directory / "transition.json")
        b, a, _ = runtime.snapshots.load_snapshot(directory / "state.npz",
            expected_binding=expected["expected_binding"],
            expected_next_event_index=expected["expected_next_event_index"])
        b = np.minimum(b + np.float32(.01), np.float32(1.))
        replacement = directory / "replacement"
        replacement.mkdir()
        runtime.WORK["fault_snapshot_write_attempts"] += 1
        receipt = runtime.snapshots.save_snapshot(replacement / "state.npz", b, a,
            next_event_index=expected["expected_next_event_index"], binding=expected["expected_binding"])
        altered = copy.deepcopy(record)
        altered["state_sha256"] = receipt["snapshot_sha256"]
        raw = runtime.encoded(altered)
        (replacement / "transition.json").write_bytes(raw)
        (replacement / "ADOPTED.json").write_bytes(runtime.encoded(
            dict(schema=runtime.SCHEMA, transition_sha256=runtime.sha(raw))))
        original = runtime.read_bytes
        swaps = []
        before = live._token()

        def swapping_read(path, *args, **kwargs):
            raw = original(path, *args, **kwargs)
            if path == directory / trigger and not swaps:
                for name in ("state.npz", "transition.json", "ADOPTED.json"):
                    os.replace(replacement / name, directory / name)
                swaps.append(trigger)
            return raw

        runtime.read_bytes = swapping_read
        reason, rejected = "", False
        try:
            runtime.LocalSession.resume(checkpoint, directory, **expected)
        except ValueError as error:
            reason, rejected = str(error), True
        finally:
            runtime.read_bytes = original
        check("verified_byte_swap_" + trigger, rejected and swaps == [trigger] and before == live._token(),
              rejected=rejected, replacement_after_read=swaps, reason=reason)
