"""Semantic roles in their original order, five cyclic letter assignments, two closing clauses."""
from hashlib import sha256
import asyncio
import sys

import numpy as np

from open_admit import read
from open_decoder import Engine,body,require
from open_source import Checkpoint
from open_tasks import LETTERS,SYSTEM,examples,features,render
from open_teacher import import_fixture,report,run


def codes(j):
    require(type(j) is int and 0<=j<5,"rotation")
    return LETTERS[j:]+LETTERS[:j]


def prompt(key,text,history,j,explicit):
    letters = codes(j)
    system = SYSTEM.splitlines()
    for i,v in enumerate(letters):
        require(system[1+i].startswith(LETTERS[i]+" = "),"definition")
        system[1+i] = v+system[1+i][1:]
    end = letters[-1] if explicit else "the finish option"
    system[-1] = system[-1].removesuffix("choose E.")+"choose "+end+"."
    base = render(key,text,history)
    prior = ", ".join(history) or "none"
    mapped = ", ".join(letters[LETTERS.index(a)] for a in history) or "none"
    lock = "\nCompleted letters: "+prior+"\nNext letter?"
    require(base.count(lock)==base.count(SYSTEM)==1,"closed templates")
    return base.replace(SYSTEM,"\n".join(system)).replace(
        lock,"\nCompleted letters: "+mapped+"\nNext letter?")


def scores(raw,j,force=False):
    require(raw.shape==(5,) and np.isfinite(raw).all(),"choice")
    v = np.roll(raw,-j).tolist()
    if force:
        v[-1] = min(v)-1.
        require(v[-1]<min(v[:4]),"exclude finish")
    return v


def summarize(mode,rows,j):
    total = {}
    for k,v in report({mode:rows}).items():
        group = k.split("_")[1]
        total[group] = [x+y for x,y in zip(total.get(group,[0]*7),v,strict=True)]
    initial = [int(np.argmax(r[3][0][1])) for r in rows]
    hist = [initial.count(i) for i in range(5)]
    return initial,dict(by_split=total,first=hist,printed=np.roll(hist,j).tolist(),
                        actions=sha256(body(rows)).hexdigest())


def same(matrix):
    a = np.array(matrix,dtype=np.int64)
    require(a.shape==(5,142) and np.all((a>=0)&(a<5)),"full rotation")
    def counts(m):
        yes = (m==m[0]).all(axis=0)
        return [int(yes[:64].sum()),int(yes[64:].sum())]
    return dict(semantic=counts(a),printed=counts((a+np.arange(5)[:,None])%5))


async def study(f,bank,engine,items,baseline):
    runs = {}
    queries = tokens = 0

    async def arm(j,explicit,force):
        mode = "once" if force else "free"
        rows = []
        for index,(_,text,goal) in enumerate(items):
            def predict(history):
                nonlocal queries,tokens
                ids = bank.encode(prompt(bank.key,text,history,j,explicit))
                z = engine.prefill(bank.embeds(ids))[-1].copy()
                queries += 1
                tokens += len(ids)
                return scores(bank.letters@z,j,force and not history)
            rows.append(await run(f,index,mode,predict,goal))
        if not force and not j and explicit:
            require(body(rows)==body(baseline),"original execution")
        if force:
            require(all(r[0] and len(set(r[0]))==len(r[0]) for r in rows),"nonempty once")
        return summarize(mode,rows,j)

    for name,explicit in (("named",True),("neutral",False)):
        first = []
        out = []
        for j in range(5):
            choices,totals = await arm(j,explicit,False)
            first.append(choices)
            out.append(totals)
        runs[name] = dict(rotation=out,stable=same(first))
    runs["nonempty_once"] = (await arm(0,True,True))[1]
    return dict(key=bank.key,runs=runs,episodes=11*len(items),queries=queries,tokens=tokens)


def main(key,folder,previous,library):
    items = list(examples())
    _,x = features(items)
    rows,_,lock = read(previous,key,items,x)
    bank = Checkpoint(folder,key)
    f = import_fixture()
    with Engine(library,bank.shape,bank) as gpu:
        result = asyncio.run(study(f,bank,gpu,items,rows["free"]))
    return dict(trace=lock["traces"],**result)


if __name__=="__main__":
    print(body(main(*sys.argv[1:])).decode())
