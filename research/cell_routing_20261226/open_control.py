"""A duplicate-source control. Uses no model responses or weight files."""
import asyncio

from open_decoder import body,require
from open_school import execute,fit,import_fixture
from open_tasks import examples,features
from test_open import synthetic


async def trial():
    f = import_fixture()
    items = list(examples())
    trace = synthetic(items)
    v,plans = fit(items,features(items)[1],dict(s=trace,q=trace),False)
    runs = {}
    for k,choices in plans.items():
        out = await execute(f,items,choices)
        require(out==v["outputs"][k]["coverage"]["test"][:3],"practice")
        runs[k] = out
    return dict(sdk=runs,train=v["census"]["train"],restored=v["withdrawals"]["first"]["s"]["restored"])


if __name__=="__main__":
    print(body(asyncio.run(trial())).decode())
