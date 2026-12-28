"""Test both binaries with the same ownerless template mechanism and resource limits."""
from pathlib import Path
import json,sys
from lineage_source import check,wire
from reg76_launch import ORDER,launch


def run(build,order):
    pin=json.loads(Path("reg90_build.json").read_bytes())
    data=[]
    for idx,mode in enumerate(order):
        variant=("pool","one")[mode]
        item=launch(build/variant/"meter",Path("sample"+str(idx)),[1])
        check(item["binary"]==pin[variant]["program"])
        data.append(dict(mode=mode,binary=item["binary"],reading=item["rows"][0]))
    return data


if __name__=="__main__":
    check(sys.argv[2] in ("pilot","full"))
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]),ORDER if sys.argv[2]=="full" else ORDER[:2])))
