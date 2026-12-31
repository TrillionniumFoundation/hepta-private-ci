"""Lossless transport for actual TemporalTrace objects; no numeric oracle."""
import struct

INPUT_MAGIC = b"HTT1\0\0\0\x01"
OUTPUT_MAGIC = b"HTO1\0\0\0\x01"


def word(value):
    return struct.pack("<Q", value)


def values(items):
    return word(len(items)) + b"".join(struct.pack("<q", x) for x in items)


def config(item):
    return (item["model"] + item["normalization"]
            + b"".join(word(item[x]) for x in ("generation", "width", "tau")))


def checkpoint(item):
    if item is None:
        return word(0)
    return (word(1)
            + b"".join(item[x] for x in ("config", "scope", "objective", "body",
                                        "predecessor", "input"))
            + word(item["sequence"]) + word(item["time"])
            + values(item["trace"]) + item["digest"])


def tick(item):
    return (b"".join(item[x] for x in ("scope", "objective", "ndu", "body", "input"))
            + word(item["sequence"]) + word(item["time"])
            + values(item["drive"]) + values(item["prediction"]))


def scenario(index, item):
    return (word(index) + config(item["config"]) + word(item["seed_flags"])
            + checkpoint(item["prior"]) + word(len(item["ticks"]))
            + b"".join(tick(value) for value in item["ticks"]))


def write_scenarios(path, items):
    with path.open("xb") as stream:
        stream.write(INPUT_MAGIC)
        stream.write(word(len(items)))
        for index, item in enumerate(items):
            raw = scenario(index, item)
            stream.write(word(len(raw)))
            stream.write(raw)


def read_word(stream):
    raw = stream.read(8)
    if len(raw) != 8:
        raise AssertionError("truncated original-owner transport word")
    return struct.unpack("<Q", raw)[0]


def read_frame(stream):
    size = read_word(stream)
    raw = stream.read(size)
    assert len(raw) == size, "truncated original-owner transport frame"
    return raw


def read_results(path, expected_scenarios):
    import io

    with path.open("rb") as stream:
        assert stream.read(8) == OUTPUT_MAGIC
        assert read_word(stream) == expected_scenarios
        for scenario_index in range(expected_scenarios):
            raw = io.BytesIO(read_frame(stream))
            assert read_word(raw) == scenario_index
            steps = read_word(raw)
            for step_index in range(steps):
                record = io.BytesIO(read_frame(raw))
                before, after, outcome, request, reply, state = [
                    read_frame(record) for _ in range(6)
                ]
                assert record.read() == b"" and before == after
                result = io.BytesIO(outcome)
                frontier = read_frame(result)
                status = read_word(result)
                assert status in (0, 1)
                if status == 0:
                    error = read_frame(result).decode("utf-8")
                    assert result.read() == b"" and not request and not reply
                else:
                    error = None
                    assert request and reply
                yield {
                    "scenario": scenario_index, "step": step_index,
                    "before": before, "after": after, "outcome": outcome,
                    "frontier": frontier, "status": status, "error": error,
                    "request": request, "reply": reply, "state": state,
                }
            assert raw.read() == b""
        assert stream.read() == b""
