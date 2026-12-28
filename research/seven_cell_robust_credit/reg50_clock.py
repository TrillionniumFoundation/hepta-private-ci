"""Use the remaining station list in its fixed order. Calendar queries carry no counts."""
import sys
from pathlib import Path

import nyc_clock
from lineage_source import check,wire


def choose(folder):
    remaining=nyc_clock.POOL[6:]
    check(len(remaining)==13 and len(set(k[0] for k in remaining))==13)
    check(set(k[0] for k in remaining).isdisjoint(k[0] for k in nyc_clock.POOL[:6]))
    original=nyc_clock.POOL
    try:
        nyc_clock.POOL=remaining
        return nyc_clock.choose(folder)
    finally:
        nyc_clock.POOL=original


if __name__=="__main__":
    sys.stdout.buffer.write(wire(choose(Path(sys.argv[1]))))
