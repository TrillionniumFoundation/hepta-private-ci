"""Recover an existing ordered public action table from fresh processes at every boundary."""
from itertools import permutations
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from massive_cached_check import PIN, independent, verify_store
from massive_cell import SOURCES
from massive_data import N,ROOT,checked
from massive_online import fixed
from massive_panel import body, digest, require
from massive_projection import Projection, Head, advance, genesis
from massive_step import records


def messages(task, log, who, order, epoch):
    yield ("enable",who,True,True)
    for i in order:
        offer = int(log.proposed[i,who.bit_length()-1])
        yield ("observed",who,epoch,i,int(task.owner[offer]),offer,
               bool(log.prefixes[i]&who),bool(log.actions[i]&who))


def restart(directory, parent, head, mask, request):
    cmd = [sys.executable,"-B",str(Path(__file__).resolve()),"check",str(directory)]
    payload = body([vars(parent),vars(head),mask,request])
    r = subprocess.run(cmd,input=payload,stdout=subprocess.PIPE,check=True,timeout=90)
    return json.loads(r.stdout)


def recover(directory):
    previous, target, mask, request = json.load(sys.stdin)
    parent, head = Head(**previous), Head(**target)
    task,bank,base = fixed(ROOT,True)
    log = records(task,bank)
    view = Projection(directory,base)
    try:
        require(view.head()==head,"recovered head")
        with view._transaction():
            s,residual = view._rebuild()
            support = verify_store(s,log,mask)
            compare = independent(task,base.x,base.leaf.fit.base,log,mask)
            max_delta = max(float(np.max(abs(ledger.fit.w-w))) for ledger,w in
                            zip((s.route,s.leaf),compare,strict=True))
            require(max_delta < 1e-10,"cold parameters")
        try:
            view.predict_once(parent,request,request%N)
        except ValueError as e:
            require(str(e)=="stale view","wrong stale reason")
        else:
            raise AssertionError("outdated input accepted")
        action = None
        if mask:
            action = view.predict_once(head,request,request%N)
            try:
                view.predict_once(head,request,request%N)
            except sqlite3.IntegrityError:
                pass
            else:
                raise AssertionError("repeated request")
        else:
            try:
                view.predict_once(head,request,request%N)
            except ValueError as e:
                require(str(e)=="no learned leaf","wrong empty reason")
            else:
                raise AssertionError("served after full withdrawal")
        return dict(active=mask, support=support, version=head.version, action=action,
                    residual=residual, dual=max_delta)
    finally:
        view.close()


def run():
    task,bank,base = fixed(ROOT,True)
    log = records(task,bank)
    order = {r["source"]:r["order"] for r in checked(ROOT/"massive_cached.json",PIN)["results"]}
    require(all(sorted(order[k])==list(range(N)) for k in SOURCES),"full published order")
    sessions = []
    for add in permutations(SOURCES):
        with TemporaryDirectory() as path:
            view = Projection(path,base,create=True)
            view.close()
            mask = 0
            epochs = {}
            cursor = genesis(base)
            history = []
            for j,who in enumerate((*add,2,1,4)):
                if j<3:
                    mask |= who
                    epochs[who] = cursor.version+1
                    chunk = list(messages(task,log,who,order[who],epochs[who]))
                else:
                    mask &= ~who
                    chunk = [("withdraw",who,epochs[who])]
                before = cursor
                for ev in chunk:
                    cursor = advance(cursor,ev)
                view = Projection(path,base)
                try:
                    view.project(before,chunk,cursor)
                finally:
                    view.close()
                history.append(restart(path,before,cursor,mask,j))
            view = Projection(path,base)
            try:
                require(view.inspect(cursor)==(0,0,0.,5),"cleanup")
                require(view.db.execute("SELECT COUNT(*) FROM seen").fetchone()==(0,),"no labels")
            finally:
                view.close()
            sessions.append(dict(add=add,head=cursor.digest,rows=history))
    rows = [r for s in sessions for r in s["rows"]]
    return dict(source=PIN, input_events_once=N*3, sessions=sessions, restarts=len(rows),
                cold_probes=sum(r["action"] is not None for r in rows), maximum_dual=max(r["dual"] for r in rows),
                maximum_residual=max(r["residual"] for r in rows), runs_digest=digest(sessions))


if __name__=="__main__":
    if sys.argv[1:2] == ["check"]:
        print(json.dumps(recover(sys.argv[2])))
    else:
        print(json.dumps(run(),sort_keys=True,indent=2))
