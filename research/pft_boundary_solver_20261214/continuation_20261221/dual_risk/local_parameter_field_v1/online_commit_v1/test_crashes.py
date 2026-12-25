"""Owned child os._exit boundaries and a reader during an uncommitted write."""
import json
import multiprocessing
from pathlib import Path
import time

from test_cases import fresh
from test_support import cell, finish, identities, plan, plan_hash, worker

FINISH_STAGES = ("after_begin", "after_snapshot_insert", "after_head_update",
                 "after_terminal_update", "after_commit_before_ack")
REGISTER_STAGES = ("register_after_budget_update", "register_after_operation_insert",
                   "register_after_commit_before_ack")


def one_child(bank, job, directory, stage):
    ctx = multiprocessing.get_context("spawn")
    ready, go = ctx.Queue(), ctx.Event()
    output = Path(directory)/"child.json"
    child = ctx.Process(target=worker, args=(str(bank.path),job,ready,go,str(output),stage))
    start=time.monotonic()
    try:
        child.start()
        if ready.get(timeout=10)!="ready":
            raise AssertionError("BAD_CHILD_READY")
        go.set()
        child.join(15)
        if child.is_alive():
            raise TimeoutError("CRASH_CHILD_TIMEOUT")
        marker=Path(str(output)+".crash.json")
        return {"stage":stage,"exit_code":child.exitcode,"pid":child.pid,
                "marker":json.loads(marker.read_text()) if marker.exists() else None,
                "wall_seconds":time.monotonic()-start,
                "unexpected_output":json.loads(output.read_text()) if output.exists() else None}
    finally:
        if child.is_alive():
            child.terminate()
            child.join(5)
        ready.close()
        ready.join_thread()


def crash_boundaries(root,a):
    for index,stage in enumerate(FINISH_STAGES):
        bank,directory=fresh(root,"crash_finish_"+str(index))
        c,b=cell("a",0)
        p=plan(bank,"unknown_finish",[c])
        bank.register(p)
        job={"action":"commit","plan":p,"payloads":{c["coefficients_sha256"]:b}}
        event=one_child(bank,job,directory,stage)
        a.processes.append(event)
        a.check("crash reached:"+stage,event["exit_code"]==71
                and event["marker"]=={"reached":stage,"exit_code":71})
        status=bank.lookup(p["operation_id"],plan_hash(p))
        if stage=="after_commit_before_ack":
            a.check("lost commit acknowledgement:query committed",status["state"]=="COMMITTED")
            again=finish(bank,p,job["payloads"])
            a.check("known committed identity:receipt read",again==status["receipt"])
        else:
            a.check("precommit crash:query pending:"+stage,status["state"]=="PENDING")
            state=a.inspect("before_abort_"+stage,bank)
            a.check("precommit crash:whole rollback:"+stage,state["head"]["revision"]==0
                    and state["payloads"]==[] and state["budget"]["reserved_risk"]=="1/10")
            stopped=bank.finish(p["operation_id"],plan_hash(p),"abort")
            delayed=finish(bank,p,job["payloads"])
            a.check("precommit crash:explicit fence:"+stage,stopped==delayed
                    and stopped["state"]=="ABORTED")
        a.inspect("crash_finish_"+str(index),bank)
    for index,stage in enumerate(REGISTER_STAGES):
        bank,directory=fresh(root,"crash_register_"+str(index))
        c,_=cell("a",0)
        p=plan(bank,"unknown_reserve",[c])
        event=one_child(bank,{"action":"register","plan":p},directory,stage)
        a.processes.append(event)
        a.check("reserve crash reached:"+stage,event["exit_code"]==71
                and event["marker"]=={"reached":stage,"exit_code":71})
        status=bank.lookup(p["operation_id"],plan_hash(p))
        if stage=="register_after_commit_before_ack":
            a.check("lost reserve acknowledgement:query pending",status["state"]=="PENDING")
            bank.finish(p["operation_id"],plan_hash(p),"abort")
            state=a.inspect("crash_register_"+str(index),bank)
            a.check("lost reserve acknowledgement:no refund",state["budget"]["reserved_risk"]=="1/10")
        else:
            a.check("reserve rollback:query absent:"+stage,status["state"]=="ABSENT")
            state=a.inspect("crash_register_"+str(index),bank)
            a.check("reserve rollback:no partial charge:"+stage,
                    state["budget"]["reserved_risk"]=="0/1" and state["operations"]==[])


def reader_visibility(root,a):
    bank,directory=fresh(root,"reader_visibility")
    original=bank.view(identities())["bank"]
    c,b=cell("a",0)
    p=plan(bank,"reader_commit",[c])
    bank.register(p)
    ctx=multiprocessing.get_context("spawn")
    ready,go,release=ctx.Queue(),ctx.Event(),ctx.Event()
    output=directory/"writer.json"
    job={"action":"commit","plan":p,"payloads":{c["coefficients_sha256"]:b}}
    child=ctx.Process(target=worker,args=(str(bank.path),job,ready,go,str(output),
                                        None,"after_head_update",release))
    try:
        child.start()
        a.check("reader:writer ready",ready.get(timeout=10)=="ready")
        go.set()
        a.check("reader:writer at uncommitted head",ready.get(timeout=10)=="paused")
        middle=bank.view(identities())
        a.check("reader:old whole bank",middle["bank"]==original
                and middle["budget"]["reservation_revision"]==1)
        release.set()
        child.join(15)
        a.check("reader:writer terminates",not child.is_alive() and child.exitcode==0)
        record=json.loads(output.read_text())
        record["pid"]=child.pid
        a.processes.append(record)
        a.check("reader:writer committed",record["ok"] and record["result"]["state"]=="COMMITTED")
        after=bank.view(identities())
        a.check("reader:new whole bank",after["bank"]["revision"]==1
                and len(after["bank"]["cells"])==1)
        pinned=bank.view(identities(),revision=0,expected_bank_sha256=original["bank_sha256"])
        a.check("reader:pinned immutable old revision",pinned["bank"]==original)
        a.inspect("reader_visibility",bank)
    finally:
        release.set()
        if child.is_alive():
            child.terminate()
            child.join(5)
        ready.close()
        ready.join_thread()
