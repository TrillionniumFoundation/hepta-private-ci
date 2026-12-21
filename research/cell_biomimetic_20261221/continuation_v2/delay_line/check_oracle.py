"""Pure integer preflight; never loads a native library or compiler."""

import argparse
import hashlib
import json
from pathlib import Path
import traceback

from cases import cases
from reference import LIMIT, PUSH, READ, RESET, checkpoint, command, decode, next_checkpoint, readout, transition


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.ring-delay-q24.oracle-preflight.v1", status="FAIL", native_calls=0)
    try:
        records = cases()
        labels = [record["label"] for record in records]
        require(len(labels) == len(set(labels)), "unique boundary labels")
        for record in records:
            status, result = transition(record["source"], record["output"], record["workspace"])
            require(status == record["expected"], record["label"])
            if status >= 0xFFFFFFFC:
                require(result == record["output"], "reject retains entire output")
            else:
                decode(next_checkpoint(result))
        index_checks = 0
        for capacity in range(1, 65):
            history = [31 * i - 1000 for i in range(capacity)]
            for head in range(capacity):
                slots = history[-head:] + history[:-head] if head else history[:]
                state = checkpoint(slots, head=head, count=capacity, revision=capacity + head, sequence=capacity + head)
                for lag in range(capacity):
                    raw = head + capacity - 1 - lag
                    index = raw - capacity if raw >= capacity else raw
                    require(0 <= raw <= 2 * capacity - 2 and 0 <= index < capacity, "one-subtraction address")
                    require(slots[index] == history[-1 - lag], "physical/chronological index agreement")
                    status, output = transition(state, b"\x6d" * (84 + 4 * capacity), command(state, READ, 200, lag=lag))
                    require(status == len(output) and readout(output) == (1, 1, history[-1 - lag]), "independent chronological read")
                    index_checks += 1
        transitions = 0
        for capacity in (1, 2, 5, 64):
            state, history = checkpoint([0] * capacity, generation=7), []
            sequence, epoch = 0, 1
            for step in range(257):
                if step == 128:
                    sequence += 1
                    _, output = transition(state, b"\x6d" * (84 + 4 * capacity), command(state, RESET, sequence))
                    state, history, epoch = next_checkpoint(output), [], epoch + 1
                    transitions += 1
                value = [0, 1, -1, LIMIT, -LIMIT][step % 5]
                sequence += 1
                _, output = transition(state, b"\x6d" * (84 + 4 * capacity), command(state, PUSH, sequence, value=value))
                state, history = next_checkpoint(output), (history + [value])[-capacity:]
                require(decode(state)["history"] == history, "logical queue after push")
                lag = 4 if capacity == 5 else (17 * step) % capacity
                sequence += 1
                _, output = transition(state, b"\x6d" * (84 + 4 * capacity), command(state, READ, sequence, lag=lag))
                expected = (1, epoch, history[-1 - lag]) if lag < len(history) else (0, epoch, 0)
                require(readout(output) == expected, "separate append/tail list")
                state = next_checkpoint(output)
                transitions += 2
        inputs = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                  for name in ("reference.py", "cases.py", "check_oracle.py")}
        report.update(status="PASS_ORACLE_ONLY", boundary_cases=len(records),
                      exhaustive_capacity_head_lag_checks=index_checks, trace_transitions=transitions,
                      source_files=inputs)
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        with (args.output / "ORACLE_PREFLIGHT.json").open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
