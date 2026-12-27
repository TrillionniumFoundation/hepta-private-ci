"""Offline tool replay of the fixed plans from all three panels."""
from hashlib import sha256
import asyncio
import json
from pathlib import Path
import sys

from circuit_panel import questions
from mix_panel import novel
from open_decoder import body,require
from open_school import execute
from open_tasks import LETTERS,examples
from open_teacher import import_fixture


async def run(path):
    f = import_fixture()
    items = list(examples())
    tasks = {"original":items[64:],"earlier":questions(),"fresh":novel()}
    plans = json.loads(path.read_bytes())
    require(sorted(plans) in (["script","single"],["free","once"]),"routes")
    results = {}
    for mode,sections in plans.items():
        require(set(sections)==set(tasks),"all panels")
        results[mode] = {}
        for tag,values in sections.items():
            catalog = tasks[tag]
            require(len(values)==len(catalog) and all(type(v) is int and 0<=v<16 for v in values),"outputs")
            commands = ["".join(t for j,t in enumerate(LETTERS[:4]) if v>>j&1) for v in values]
            results[mode][tag] = await execute(f,items[:64]+catalog,commands)
    return dict(plan=sha256(body(plans)).hexdigest(),catalog=sha256(body(tasks)).hexdigest(),results=results)


if __name__=="__main__":
    print(body(asyncio.run(run(Path(sys.argv[1])))).decode())
