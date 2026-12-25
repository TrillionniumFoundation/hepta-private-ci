"""Drain both child pipes, retain actual wait status and use the original proven-PID owner."""
import json
import os
from pathlib import Path
import selectors
import subprocess
import time
import traceback
from e96_qual_owner_io import need
from ownership import Owner


def run(command,root,checkpoint,deadline):
    began,cpu = time.perf_counter_ns(),time.process_time_ns()
    state = dict(launched=False,passed=False,exit_code=None,failure=None,cleanup_failures=[],
        terminal_and_EOF_before_deadline=False,streams={},events=[],adopted=None)
    streams,sinks,selector,events_file = {},{},None,None
    owner = None
    event_bytes = 0
    def fail(error):
        value = dict(type=type(error).__name__,message=str(error),traceback="".join(
            traceback.format_exception(type(error),error,error.__traceback__)))
        state["passed"] = False
        if state["failure"] is None:
            state["failure"] = value
        else:
            state["cleanup_failures"].append(value)
    def emit(value):
        nonlocal event_bytes
        raw = (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(state["events"]) < 128 and event_bytes+len(raw) <= 256 << 10,"owner_event_cap")
        count = events_file.write(raw)
        event_bytes += count
        need(count == len(raw),"owner_event_complete_write")
        events_file.flush()
        os.fsync(events_file.fileno())
        state["events"].append(value)
    def receive(key):
        name = key.data
        row = state["streams"][name]
        remaining = (1 << 20)-row["returned_bytes"]
        need(remaining >= 0,"child_stream_already_over_cap")
        block = os.read(key.fd,min(65536,remaining+1))
        row["returned_bytes"] += len(block)
        if not block:
            row["eof"] = True
            selector.unregister(key.fileobj)
            key.fileobj.close()
            row["closed"] = True
            return
        count = sinks[name].write(block)
        row["written_bytes"] += count
        need(count == len(block),"complete_child_stream_write")
        need(row["returned_bytes"] <= 1 << 20,"child_stream_cap_one_returned_sentinel")
    try:
        checkpoint()
        events_file = (root/"OWNER_EVENTS.jsonl").open("xb")
        for name in ("stdout","stderr"):
            sinks[name] = (root/("CHILD_"+name.upper()+".bin")).open("xb")
            state["streams"][name] = dict(returned_bytes=0,written_bytes=0,eof=False,closed=False,
                data_cap=1 << 20,overflow_probe_cap=1)
        owner = Owner(emit)
        owner.prepare()
        checkpoint()
        need(time.monotonic() < deadline,"owner_before_child_absolute_deadline")
        owner.launch(command,subprocess.PIPE,subprocess.PIPE)
        state["launched"] = True
        state["leader_pid"] = owner.process.pid
        selector = selectors.DefaultSelector()
        for name in ("stdout","stderr"):
            stream = getattr(owner.process,name)
            streams[name] = stream
            os.set_blocking(stream.fileno(),False)
            selector.register(stream,selectors.EVENT_READ,name)
        while True:
            checkpoint()
            need(time.monotonic() < deadline,"owned_child_command_deadline")
            info = owner.observe_leader()
            if info is not None and not owner.group_attempted:
                owner.terminate_group_once()
            if info is not None and not selector.get_map():
                state["terminal_and_EOF_before_deadline"] = time.monotonic() < deadline
                need(state["terminal_and_EOF_before_deadline"],"final_child_command_deadline")
                break
            for key,_ in selector.select(min(0.05,max(0,deadline-time.monotonic()))):
                receive(key)
    except BaseException as error:
        fail(error)
    finally:
        if owner is not None and owner.process is not None:
            state["launched"] = True
            state["leader_pid"] = owner.process.pid
            if not owner.reaped:
                if not owner.group_attempted:
                    try:
                        owner.terminate_group_once()
                    except BaseException as error:
                        fail(error)
                try:
                    state["exit_code"] = owner.reap_leader()
                except BaseException as error:
                    fail(error)
            if owner.reaped:
                state["exit_code"] = owner.process.returncode
                try:
                    state["adopted"] = owner.drain_adopted()
                except BaseException as error:
                    fail(error)
            if selector is not None and selector.get_map():
                try:
                    until = min(deadline+15,time.monotonic()+5)
                    while selector.get_map() and time.monotonic() < until:
                        checkpoint()
                        for key,_ in selector.select(0.01):
                            receive(key)
                except BaseException as error:
                    fail(error)
            state["group_signal_attempted"] = owner.group_attempted
            state["leader_reaped"] = owner.reaped
        for name,stream in streams.items():
            if not stream.closed:
                try:
                    stream.close()
                    state["streams"][name]["closed"] = True
                except BaseException as error:
                    fail(error)
        if selector is not None:
            try:
                selector.close()
            except BaseException as error:
                fail(error)
        for stream in [*sinks.values(),events_file]:
            if stream is not None:
                for action in (stream.flush,lambda s=stream:os.fsync(s.fileno()),stream.close):
                    try:
                        action()
                    except BaseException as error:
                        fail(error)
    try:
        checkpoint()
        need(state["launched"] and state["leader_reaped"] and state["exit_code"] == 0
             and state["terminal_and_EOF_before_deadline"] is True
             and all(v["eof"] is True and v["closed"] is True
                     and v["returned_bytes"] == v["written_bytes"] <= 1 << 20
                     for v in state["streams"].values())
             and state["adopted"]["complete"] is True
             and state["adopted"]["final_waitid"] == "ECHILD"
             and state["failure"] is None,"owned_child_complete_success")
        state["passed"] = True
    except BaseException as error:
        fail(error)
    state.update(event_bytes=event_bytes,wall_ns=time.perf_counter_ns()-began,
        parent_cpu_ns=time.process_time_ns()-cpu,
        timing_scope="Parent wait/drain/cleanup; child CPU is separately recorded, total cgroup cost belongs to actual H.",
        output_scope="Complete stdout/stderr claimed only on EOF; at most one returned overflow byte per stream on failure.")
    return state
