"""Independent local MiniWoB++ arm runner. Imports neither the model nor its labels."""
import argparse
import ast
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path

from playwright.async_api import async_playwright

HERE=Path(__file__).resolve().parent
BASE=HERE if (HERE/"lab.py").is_file() else HERE/"tools/hcsn/grounded_stem_20261230"
FROZEN="241aa8d1ba50601de7b8b9acb0cfa1cfaee1b243bb8ed539e09666eea129780b"
TASKS=("click-button","click-link","click-test-2","click-test-transfer","click-tab")
CASES=tuple((task,s) for task in TASKS for s in range(8804510,8804520))
STOP=9
INIT='s=>{Math.seedrandom(String(s));core.setDataMode("test");core.startEpisodeReal()}'
OUTCOME='[WOB_DONE_GLOBAL,WOB_RAW_REWARD_GLOBAL,WOB_REWARD_REASON==="timed out"]'


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def validate(pages):
    manifest=(HERE/"DECISION_CF_FROZEN.sha256").read_bytes()
    require(sha256(manifest).hexdigest()==FROZEN,"protocol hash")
    for line in manifest.decode().splitlines():
        pin,name=line.split("  ",1)
        root=HERE if name=="DECISION_CF_PROTOCOL.md" else BASE
        require(sha256((root/name).read_bytes()).hexdigest()==pin,name)
    for line in (BASE/"mw.sha256").read_text().splitlines():
        pin,name=line.split("  ",1)
        require(sha256((pages/name).read_bytes()).hexdigest()==pin,name)
    require(set(TASKS)<=set((BASE/"TASKS").read_text().split()),"tasks")
    # Extract the unchanged two literals without importing Policy or a runtime.
    values={node.targets[0].id:ast.literal_eval(node.value)
            for node in ast.parse((BASE/"lab.py").read_text()).body
            if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name)
            and node.targets[0].id in ("VIEW","OBSERVE")}
    return values["VIEW"],values["OBSERVE"]


async def run(args):
    pages=args.html.resolve()
    view,observe=validate(pages)
    inputs=None
    selected=None
    if args.kind!="snapshot":
        inputs=json.loads(args.observations.read_bytes())
        require(len(inputs)==len(CASES),"snapshot count")
    if args.kind=="selected":
        selected=json.loads(args.slots.read_bytes())
        require(len(selected)==len(CASES),"sealed decisions")
    elif args.slots is not None:
        raise ValueError("exhaustive runner does not accept predictions")

    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=os.getenv("CHROMIUM") or None,headless=True,
                    args=["--disable-gpu","--disable-background-networking"])
        workers=asyncio.Semaphore(10)
        async def route(r):
            if r.request.url.startswith(pages.as_uri()+"/"):
                await r.continue_()
            else:
                await r.abort()

        async def arm(i,slot):
            task,seed=CASES[i]
            async with workers:
                ctx=await browser.new_context(viewport=view,has_touch=False,device_scale_factor=1,offline=True)
                try:
                    await ctx.route("**/*",route)
                    page=await ctx.new_page()
                    url=(pages/"miniwob"/(task+".html")).as_uri()
                    await page.goto(url)
                    await page.evaluate(INIT,seed)
                    data=await page.evaluate(observe)
                    require(page.url==url and await page.evaluate("WOB_DONE_GLOBAL===false"),"early terminal")
                    if slot is None:
                        return data
                    require(data==inputs[i],"initial observation changed")
                    if slot!=STOP:
                        require(type(slot) is int and 0<=slot<len(data["nodes"]),"unknown slot")
                        x,y=data["nodes"][slot]["xy"]
                        require(0<=x<165 and 50<=y<view["height"],"out of view")
                        await page.mouse.click(x,y)
                    # No action means real waiting. Never edit clocks, events or rewards.
                    await page.wait_for_function("WOB_DONE_GLOBAL===true",polling=100,timeout=18_000)
                    done,raw,timeout=await page.evaluate(OUTCOME)
                    require(page.url==url and done is True and type(raw) is int and raw in (-1,1),"invalid terminal")
                    require(slot!=STOP or (raw==-1 and timeout),"no-click terminal")
                    return dict(slot=slot,done=done,raw=raw,timeout=timeout,obs=digest(data))
                except Exception as exc:
                    return dict(error=type(exc).__name__,message=str(exc)[:160],slot=slot)
                finally:
                    await ctx.close()
        if args.kind=="snapshot":
            result=await asyncio.gather(*(arm(i,None) for i in range(len(CASES))))
        else:
            jobs=[]
            groups=[]
            for i,obs in enumerate(inputs):
                n=len(obs["nodes"])
                require(n<=STOP,"capacity")
                slots=list(range(n))+[STOP] if selected is None else [selected[i]]
                groups.append(len(slots))
                jobs.extend(arm(i,j) for j in slots)
            flat=iter(await asyncio.gather(*jobs))
            result=[[next(flat) for _ in range(k)] for k in groups]
        await browser.close()
        with args.output.open("x") as f:
            json.dump(result,f,sort_keys=True,separators=(",",":"),allow_nan=False)
        print(json.dumps(dict(kind=args.kind,version=browser.version,count=len(result),
                              calls=len(result) if inputs is None else len(jobs),digest=digest(result))))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("kind",choices=("snapshot","exhaustive","selected"))
    p.add_argument("html",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--observations",type=Path)
    p.add_argument("--slots",type=Path)
    asyncio.run(run(p.parse_args()))
