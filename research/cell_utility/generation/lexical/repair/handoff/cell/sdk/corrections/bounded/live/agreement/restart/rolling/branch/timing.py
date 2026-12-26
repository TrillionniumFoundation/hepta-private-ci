"""One caller-local continuation, conditional on the original approval and receipt status."""
from contextlib import closing, ExitStack
from time import perf_counter_ns as now
from unittest.mock import patch

from ...durable import Refused
from ..budget.trace import CASE, TARGET
from ..deadline.custody import CTX
from ..deadline.timed import Attempt
from ..direct.confirm import Grant, admission, confirm, must, HEADER
from ..direct.fixtures import SIDES
from ..direct.replay import MeasuredWorker, Meter
from ..host import storage
from ..sole import authority
from ..startup import start, workers

DIRECT = ("consumed", "done")
PHASES = ("unseen", "admitted", *DIRECT)
ROUTES = ("regular", "split")


def checked(root, grant, stage):
    must(stage in PHASES and isinstance(grant, Grant) and grant.approved is True
         and type(grant.scope) is int and grant.index == TARGET and grant.command == b"E"
         and type(grant.index) is int and type(grant.command) is bytes
         and grant.version == authority.NEW and grant.host_version == authority.HOST_VERSION,
         "requires approval for the precise trial end")
    if stage != "unseen":
        return admission(root, grant)
    with closing(storage.host_db(root)) as db:
        must(db.execute("SELECT scope FROM meta").fetchall() == [(grant.scope,)], "different scope")
    must(HEADER(root) == TARGET-1, "wrong predecessor")
    with closing(storage.host_db(root)) as db:
        # Exact synthetic predecessor R(1). Never publish a new input over a pending one.
        must(db.execute("SELECT i,op,result FROM last").fetchall() == [(TARGET-1, b"R\x01", None)],
             "unexpected predecessor")
    return TARGET-1


def launch(root, grant, stage, deadline, counts):
    with ExitStack() as stack:
        stack.enter_context(patch.object(start, "header", lambda folder: checked(folder, grant, stage)))
        for side in SIDES:
            stack.enter_context(patch.object(workers, side, MeasuredWorker(side, counts)))
        return Attempt(root, CASE, budget=max(0, deadline-now()))


def recover(root, grant, stage, route, available):
    must(route in ROUTES and stage in PHASES, "unknown recovery")
    begin = now()
    deadline = begin+available
    answer = None
    startup = sent = reused = False
    detail = mode = "skipped"
    started = ready = wire = shutdown = 0
    counts = app = timeout = None
    try:
        if available > 0 and route == "split" and stage in DIRECT:
            mode = "direct"
            must(grant is not None and grant.index == TARGET, "incorrect simulation grant")
            answer, detail, _ = confirm(root, grant)
            must(detail == stage, "state differs from audited progress")
        elif available > 0:
            mode = "restart"
            counts = CTX.RawArray("Q", 7)
            app = launch(root, grant, stage, deadline, counts)
            startup = app.open
            started = len(app.group.running)
            if startup:
                channel = app.channel
                expected = (int(stage in ("admitted", "consumed")), 0, int(stage == "consumed"))
                must(channel.prefix == expected, "progress changed")
                channel.tx = Meter(channel.tx, counts, 6)
                ready = channel.stats["ready_bytes"]
                left = deadline-now()
                if left > 0:
                    sent = True
                    answer = app.step(TARGET, grant.command if stage == "unseen" else None, left)
                    if answer:
                        reused = bool(channel.detail[-1])
                        assert reused == (stage == "consumed")
                else:
                    app.expired("start", begin, available)
            timeout = app.timeout
            detail = "ok" if answer else timeout["phase"]
    except Refused:
        detail = "refused"
    finally:
        end = now()
        if app is not None:
            wire = sum(counts)
            app.close()
            shutdown = sum(counts)-wire
            assert not app.group.alive()
    if answer:
        assert answer == b"K"
    return dict(mode=mode, outcome=detail, started=started, startup=startup, sent=sent, reused=reused,
                seen=bool(answer), ready_bytes=ready, observed_bytes=wire, closing_bytes=shutdown,
                timeout=timeout, elapsed_ns=end-begin, late_ns=max(0, end-deadline),
                close_ns=now()-end)
