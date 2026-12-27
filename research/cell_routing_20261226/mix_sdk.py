"""Verify both native pooled decisions and their calibrated alternatives with local tools."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys

from mix_panel import novel
from open_decoder import body,require
from open_school import execute
from open_tasks import LETTERS,examples
from open_teacher import import_fixture


async def run(path):
    f = import_fixture()
    fresh = novel()
    entries = list(examples())[:64]+fresh
    plans = json.loads(path.read_bytes())
    require(set(plans)=={"corrected","direct"},"routes")
    results = {}
    for key,values in plans.items():
        require(len(values)==2048 and all(type(v) is int and 0<=v<16 for v in values),"outputs")
        items = ["".join(t for j,t in enumerate(LETTERS[:4]) if v>>j&1) for v in values]
        results[key] = await execute(f,entries,items)
    return dict(actions=sha256(body(plans)).hexdigest(),catalog=sha256(body(fresh)).hexdigest(),
                results=results)


if __name__=="__main__":
    print(body(asyncio.run(run(Path(sys.argv[1])))).decode())
