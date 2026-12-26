"""Frozen proposals for D. This process reads no D judge or group channel."""
import json
import os
from pathlib import Path
import sys

from follow_source import PLAN, SOURCES
from intent_pack import ARMS
from mixed_head import LOCK, issue
from quarter_bare import mapped
from sense_prepare import HERE, check, digest, dump, pin, put
from stack_live import Stack
from trace_source import rows

PREV = "97630cb84bcb197bf7c95f2050d46fc168517fcf7f5adc422acdea5e183cfc39"
SPEC = "6536cf48a739b3f6eada74fa6aa89fcbb345bf04c6586cc44e0b58757b864bdd"


def restored():
    check(digest(HERE/"intent_live.json")==PREV,"C")
    result = json.loads((HERE/"intent_live.json").read_bytes())["result"]
    file = HERE/"follow_cold.json"
    state = json.loads(file.read_bytes())
    cold = (json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    check(state==dict(prior=PREV,witness=result["witness"],selected=result["validation"]["selected"],
                      digest=pin(cold)),"post-C reconstruction")
    return state


def run(stack, old, prior, free, domain, target):
    state = restored()
    check(digest(HERE/"FOLLOW_PLAN.md")==PLAN and digest(HERE/"follow_source.json")==SPEC,"D")
    table = json.loads((HERE/"follow_source.json").read_bytes())["domains"][domain]
    check(digest(free/"items")==table["free"],"features")
    check(digest(HERE/"mixed_head.py")=="922abed9314e81b33acabe1559cc48ea0cee3cba2b3d0768014e2f35839aabe2","unchanged head")
    index = state["selected"][list(SOURCES).index(domain)]
    arm = ARMS[index]
    target.mkdir(mode=0o700)
    api = Stack(stack)
    owned = []
    try:
        gate = mapped(old/"guard",LOCK,"mixed",owned)["set_wide"]
        # "B" is the frozen proposal-only API. No tuning or threshold selection.
        audit = issue(api,gate,domain,"B",old/domain/"fit",prior,free,target/"all")
    finally:
        api.close()
        for fd in owned:
            os.close(fd)
    check(audit["n"]==table["n"] and audit["features"]==table["free"],"complete")
    emitted = b"".join(dump([i,a[arm]]) for i,_,a,_,_ in rows(target/"all"))
    put(target/"chosen",emitted)
    return dict(phase="D",cold=digest(HERE/"follow_cold.json"),plan=PLAN,inputs=SPEC,
                code=digest(Path(__file__)),proposal_api=audit,arm=arm,index=index,emitted=pin(emitted))


if __name__=="__main__":
    result = run(*map(Path,sys.argv[1:5]),sys.argv[5],Path(sys.argv[6]))
    print(json.dumps(result,sort_keys=True,indent=2))
