"""Create two public trial inputs for independent encoders. No held labels are sent."""
from dataclasses import asdict
from pathlib import Path
from hashlib import sha256
import sys

from histogram_link import partition,source
from massive_panel import body


def prepare(path):
    plan,pieces=partition(source(path),96,2)
    for i,events in enumerate(pieces):
        b=body(dict(**asdict(plan),node=i,events=events))
        with Path(f"node{i}.json").open("xb") as f:
            f.write(b)
        print(i,len(events),len(b),sha256(b).hexdigest())


if __name__=="__main__":
    prepare(sys.argv[1])
