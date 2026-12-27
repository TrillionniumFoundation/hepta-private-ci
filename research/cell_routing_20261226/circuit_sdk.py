"""Closed-loop execution of all complete native routes on read-only artificial books."""
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import sys

from circuit_panel import questions
from open_decoder import body,require
from open_school import execute
from open_tasks import examples,LETTERS
from open_teacher import import_fixture


async def run(path):
    f = import_fixture()
    tasks = questions()
    items = list(examples())[:64]+tasks
    plans = json.loads(path.read_bytes())
    require(set(plans)=={"script","single"},"admissions")
    result = {}
    for mode in sorted(plans):
        result[mode] = {}
        require(set(plans[mode])=={"primary","dense"},"policies")
        for name,masks in plans[mode].items():
            require(len(masks)==512 and all(type(v) is int and 0<=v<16 for v in masks),"masks")
            choices = ["".join(a for j,a in enumerate(LETTERS[:4]) if v>>j&1) for v in masks]
            result[mode][name] = await execute(f,items,choices)
    return dict(requests=sha256(body(tasks)).hexdigest(),plans=sha256(body(plans)).hexdigest(),runs=result)


if __name__=="__main__":
    print(body(asyncio.run(run(Path(sys.argv[1])))).decode())
