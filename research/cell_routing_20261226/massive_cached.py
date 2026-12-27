"""SDK event control. Local dictionary replay, no forward pass and no network."""
import asyncio
from hashlib import sha256
from pathlib import Path
import sys
from massive_online import KEYS,PANEL,SECOND,TEXT,body,checked,digest,fixed,pipeline,rollback
from massive_session import cached


async def control(folder):
    from open_teacher import import_fixture
    f = import_fixture()
    task,bank,learner = fixed(folder,False)
    texts = checked(folder/"local_text93.json",TEXT)
    runs = []
    for j,k in enumerate(KEYS):
        learner.grant(1<<j,learn=True,steps=True)
        cap = bank[k]
        policy = cached(texts,cap.choices[:,1],task.owner)
        obs = await pipeline(f,task,cap,learner,1<<j,texts,policy)
        obs["forwards"] = [0,0,0]
        runs.append(obs)
        print(k,obs["elapsed"],flush=True)
    masks = [digest([l.bits.tolist(),l.target.tolist()]) for l in (learner.route,learner.leaf)]
    return dict(panel=PANEL,prior=SECOND,results=runs,states=masks,revoked=rollback(learner),
                control="cached_actions")


if __name__=="__main__":
    root = Path(sys.argv[1])
    data = body(asyncio.run(control(root)))+b"\n"
    with (root/"massive_cached.json").open("xb") as f:
        f.write(data)
    print("massive_cached.json",len(data),sha256(data).hexdigest(),flush=True)
