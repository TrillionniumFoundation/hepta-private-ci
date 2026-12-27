"""Replay four-cell plans through synthetic read-only tools. Never read an external service."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys

from open_decoder import body,require
from open_school import execute
from open_tasks import examples,LETTERS
from open_teacher import import_fixture


async def main(source):
    f = import_fixture()
    items = list(examples())
    data = json.loads(source.read_bytes())
    runs = {}
    for mode,groups in data.items():
        out = {}
        for stage in ("test","withdraw","erased"):
            nums = groups[stage]
            require(len(nums)==78 and all(type(v) is int and 0<=v<16 for v in nums),"selection")
            plans = ["".join(a for j,a in enumerate(LETTERS[:4]) if mask>>j&1) for mask in nums]
            out[stage] = await execute(f,items,plans)
        runs[mode] = out
    return dict(plans=sha256(body(data)).hexdigest(),runs=runs)


if __name__=="__main__":
    print(body(asyncio.run(main(Path(sys.argv[1])))).decode())
