"""Local public projection under the same lease checks. No tool or worker invocation."""
from contextlib import ExitStack, closing
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from host import Controller
from host.adapter.receiver import Endpoint
from host.native_cell.owner import Native
from prefix import DOMAINS, root
from stream_owner import require
from ..reader import catalog
from .dataset import Approval, TEACHERS, ambiguity, load
from .transfer import SOURCES, SEEDS, fit, plans, ranked, select


def develop(archive, permits):
    data, summaries, fits, digests, rosters = {}, {}, {}, [], {}
    for d in DOMAINS:
        summaries[d] = {}
        for t in TEACHERS:
            rosters[d], groups, report, _ = load(archive,d,t,permits[d],roster=rosters.get(d))
            report["by_partition"] = {}
            for (h,e), rows in sorted(groups.items()):
                data[d,t,h,e] = rows
                report["by_partition"][f"{h}{e}"] = [len(rows.y),int(rows.parallel.sum())]
            summaries[d][t] = report
    for seed in SEEDS:
        order = ranked(data,seed)
        for d in DOMAINS:
            for h in (0,1):
                for e in (0,1):
                    group = plans(d,h,e)
                    require(tuple(group) == SOURCES,"source order")
                    models = {}
                    for k, plan in group.items():
                        selection = select(data,order,d,plan)
                        model = fit(d,selection)
                        digests.append([seed,d,h,e,k,model.digest()])
                        models[k] = model
                    require((models["replace"].coarse[[2,4]] == models["same"].coarse[[2,4]]).all(),
                            "parallel evidence changed")
                    fits[seed,d,h,e] = models
    for permit in permits.values():
        permit.check()
    return dict(inventory=summaries, model_count=len(digests), digest=root(digests)), fits, rosters


def run(phase, worker, archive):
    require(phase in ("develop","score"), "phase")
    with ExitStack() as stack:
        folder = Path(stack.enter_context(TemporaryDirectory()))
        permits = {}
        for d in DOMAINS:
            host = stack.enter_context(closing(Controller(folder/d,d,create=True)))
            owner = Native(Endpoint(host,catalog(d)),worker)
            permits[d] = Approval(owner,width=True,feedback=True)
        summary, fit, roster = develop(archive, permits)
        output = summary
        if phase == "score":
            lock = json.loads(Path(__file__).with_name("development.json").read_bytes())
            require(summary == lock, "development lock")
            from .results import analyze
            tests, inventory = {}, {}
            for d in DOMAINS:
                _, tests[d], inventory[d], history = load(archive,d,"gpt",permits[d],test=True,roster=roster[d])
                inventory[d]["parallel_ambiguity"] = ambiguity(history)
            output = dict(locked=root(lock), inventory=inventory, results=analyze(fit, tests),
                          sdk_runs=0, native_runs=0, withdrawals_checked=len(permits))
        for permit in permits.values():
            permit.check()
        for permit in permits.values():
            permit.close()
        return output


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=1, sort_keys=True, allow_nan=False))
