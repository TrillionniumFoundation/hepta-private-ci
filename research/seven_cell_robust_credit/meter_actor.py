"""One phase per process. Each broadcast task carries only group, slot and cache."""
import json
import sys

from meter_rules import outputs


def run():
    models = json.loads(sys.stdin.readline())
    for line in sys.stdin:
        col,slot,x = map(int,line.split())
        codes = outputs(models[str(col)],slot,x)
        print("".join(map(str,codes)),flush=True)


if __name__=="__main__":
    run()
