"""Rebuild development on public projections before opening the existing target split."""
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
from ..support.dataset import Approval, load
from .samples import CONDITIONS, DESIGNS, Training


def develop(archive, permits):
    store, summary, rosters = {}, {}, {}
    total = 0
    for d in DOMAINS:
        rosters[d], groups, report, _ = load(archive,d,"gpt",permits[d])
        sampler = Training(d,groups)
        summary[d] = dict(dataset=report, eligible=len(sampler.eligible))
        for design in DESIGNS:
            info, fits, records = sampler.build(design)
            store[design,d] = fits
            total += len(fits)*len(CONDITIONS)
            summary[d][design] = dict(info, models=root(records))
        permits[d].check()
    return dict(training=summary, total=total),store,rosters


def run(phase, worker, archive):
    require(phase in ("develop","score"),"phase")
    with ExitStack() as stack:
        permits = {}
        folder = Path(stack.enter_context(TemporaryDirectory()))
        for d in DOMAINS:
            host = stack.enter_context(closing(Controller(folder/d,d,create=True)))
            owner = Native(Endpoint(host,catalog(d)),worker)
            permits[d] = Approval(owner,width=True,feedback=True)
        output, fits, rosters = develop(archive,permits)
        if phase == "score":
            from .measure import evaluate
            lock = json.loads(Path(__file__).with_name("development.json").read_bytes())
            require(output == lock, "different development")
            tests, inventory = {}, {}
            for d in DOMAINS:
                _, tests[d], inventory[d], _ = load(archive,d,"gpt",permits[d],test=True,roster=rosters[d])
            output = dict(lock=root(lock),inventory=inventory,results=evaluate(fits,tests),
                          withdrawals_checked=2,original_verified=True)
        for p in permits.values():
            p.check()
        for p in permits.values():
            p.close()
        return output


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=1, sort_keys=True, allow_nan=False))
