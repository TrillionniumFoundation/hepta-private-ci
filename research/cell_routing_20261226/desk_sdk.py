"""Deliver typed arguments and fresh observations with offline, serial Agents SDK calls."""
import asyncio

from desk_panel import ACTION,LOOKUP,PANELS,VISIBLE,episodes,require,stamp
from desk_engine import INITIAL,advance,engine
from open_teacher import import_fixture

packet,history,actor,world,replay,run = engine(VISIBLE,ACTION)


async def probe():
    f = import_fixture()
    n = 0
    for panel in PANELS:
        t = list(episodes(panel))
        for p in (t[0],t[len(t)//2],t[-1]):
            for offset in range(len(p)+1):
                table = dict(zip(p,[ACTION[j] for j in p],strict=True))
                if offset<len(p):
                    j = p[offset]
                    table[j] = (ACTION[j]+1)%5
                ans = await run(f,p,lambda card:table[LOOKUP[card]])
                require(ans[3]==(offset==len(p)),"forced branch")
                n += 1
            require(not (await run(f,p,lambda card:4))[3],"early stop")
    print(stamp(),n,"forced cuts plus nine immediate stops")


if __name__=="__main__":
    asyncio.run(probe())
