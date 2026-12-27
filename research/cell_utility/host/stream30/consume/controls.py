"""New synthetic service requests after the timed panel. No new SDK or model training."""
from time import perf_counter_ns as now

from stream_owner import require
from .local import Approval
from .learn import create, stop


def control(pool, db, owner, host, task):
    # A separate connection, real staged readout, then a real one-source withdrawal.
    site = pool.submit(create, db, owner, "C", 1).result(10)

    def job(fn, *args):
        return pool.submit(fn, *args).result(10)

    ticket = Approval("test", 0, 1, True, True, now()+10**10)
    try:
        job(site.issue, ticket)
        job(site.propose, ticket, task.context)
        staged = len(site.cache)
        require(host.withdraw(owner.sources[0]) == 1, "source release")
        args = (ticket, task.context, task.key, 1, task.points, now())
        require(job(site.demand, *args) == task.expected, "wrong post-withdrawal outcome")
        require(not site.ready and not site.policy.table and site.meter["invalidated"] == staged,
                "old cards after loss")
        require(job(site.demand, *args) == task.expected, "wrong retry")
        job(site.revoke)
        try:
            job(site.demand, *args)
        except PermissionError:
            denied = 1
        else:
            raise ValueError("service read after withdrawal")
        require(site.meter["accepted"] == site.meter["replayed"] == 1, "duplicate service work")
        return dict(staged=staged, denied=denied, charges=dict(site.meter))
    finally:
        job(stop, site)
