"""SDK transport controls. No learned teacher is used for these checks."""
import asyncio
import json
from pathlib import Path

import numpy as np

from open_decoder import BASE,body,require
from open_teacher import MODES,import_fixture,replay,run
from open_tasks import LETTERS,examples


def scripted(index):
    def predict(history):
        v = [0]*5
        v[index(history)] = 1
        return v
    return predict


async def trial(f):
    exact = repeated = covered = excess = 0
    for index,(panel,text,goal) in enumerate(examples()):
        for mode in MODES:
            # The expected set is used only to construct this positive control.
            fixed = scripted(lambda h:LETTERS.index(goal[len(h)]) if len(h)<len(goal) else 4)
            out,end,ok,_ = await run(f,index,mode,fixed,goal)
            require(ok and out==goal and end=="finish","correct oracle")
            exact += 1
        always = scripted(lambda h:0)
        out,end,ok,v = await run(f,index,"free",always,goal)
        require(out=="AAAA" and end=="limit" and not ok,"over budget")
        excess += 1
        out,end,ok,v = await run(f,index,"once",always,goal)
        require(out=="ABCD" and end=="finish" and ok==(goal=="ABCD"),"masked")
        repeated += int(ok)
        covered += 1
        if index==4:
            try:
                replay("free",v+[v[-1]])
            except ValueError:
                pass
            else:
                raise ValueError("wrong protocol")
    return dict(exact=exact,refused=excess,all_tools=[repeated,covered])


if __name__=="__main__":
    print(body(asyncio.run(trial(import_fixture()))).decode())
