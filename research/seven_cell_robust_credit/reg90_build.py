"""Compare the tested single checkout with the grouped catalog query on the same dependencies."""
from pathlib import Path
import sys
from reg86_build import build,HERE,digest
from lineage_source import check,wire


if __name__=="__main__":
    rs,target=[Path(t).resolve() for t in sys.argv[1:3]]
    check(digest(HERE/"candidate.rs")=="4cca6ba216672675d5552d54516c288e1680e2d2ae74222b4e892086ebfc782e")
    check(digest(HERE/"catalog.rs")=="6ba9a35e0a79502e6b21e98659ad7e230433129b3997d4c217ecd2f64ee11fa2")
    pin={k:build(rs,target,k,HERE/source) for k,source in
         (("pool","candidate.rs"),("one","catalog.rs"))}
    check(pin["pool"]["deps"]==pin["one"]["deps"] and pin["pool"]["fixture"]==pin["one"]["fixture"])
    sys.stdout.buffer.write(wire(pin))
