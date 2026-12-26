"""Decide only on the visible approval stage and ordinal of a local simulation."""
import json
import sys

STAGES = {"serve", "observe", "begin", "tool", "item", "terminal"}


def valid(stage, number):
    return stage in STAGES and type(number) is int and 1 <= number <= 5


def decide(stage, number, denied):
    if not valid(stage, number):
        raise ValueError("unknown phase")
    return (stage, number) != denied


def main():
    denied = (sys.argv[1], int(sys.argv[2]))
    print("ready", flush=True)
    for line in sys.stdin:
        phase, n = json.loads(line)
        print("yes" if decide(phase, n, denied) else "no", flush=True)


if __name__ == "__main__":
    main()
