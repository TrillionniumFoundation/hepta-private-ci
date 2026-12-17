#!/usr/bin/env python3
"""Narrow synthetic integration checks; never run preparation or scientific code."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import types
from unittest import mock

PINS = {
    "priority_common.py": "5d4a74a429bb453e4d863d6569c9cf762e70c3962c2e574e60fc08375ce01b4e",
    "priority_writer.py": "d0486a1e847da35e97f0100418b4df15e06ccd8d45a2d6b7c873432c1d08d46a",
    "provider_export_mirror.py": "222a86b7b484dc2e65304ba04f15893f759e19392c9cf10889e849b421c7f185",
    "priority_phase.py": "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71",
    "cloud_priority_wrapper_template.py": "dfeb21502554de2239d016250cd079e6c14a54e42e003588877e3d16bcdcbf03",
}
ROOT = Path(__file__).resolve().parent
ROWS = []


def need(value, message):
    if not value:
        raise AssertionError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load_sources():
    modules, before = {}, {}
    for filename, expected in PINS.items():
        raw = (ROOT / filename).read_bytes()
        need(identity(raw)["sha256"] == expected, "input source pin: " + filename)
        before[filename] = identity(raw)
        name = filename.removesuffix(".py")
        need(name not in sys.modules, "preexisting candidate module")
        module = types.ModuleType(name)
        module.__file__ = str(ROOT / filename)
        sys.modules[name] = module
        exec(compile(raw, module.__file__, "exec"), module.__dict__)
        module._admitted_raw = raw
        modules[name] = module
    return modules, before


def reject(fn, message):
    try:
        fn()
    except (OSError, ValueError, TimeoutError) as error:
        return {"type": type(error).__name__, "message": str(error)}
    raise AssertionError(message)


class Clock:
    def __init__(self, step=0.0):
        self.now, self.step = 0.0, step

    def monotonic(self):
        self.now += self.step
        return self.now

    def sleep(self, value):
        need(value >= 0, "negative wait")
        self.now += value


def small_budget(c):
    return c.Budget(total=2*1024*1024, part=65536, payload=49152,
                    aliases=65536, index=32768, delivery=8192,
                    stdout=8192, stderr=8192, optional_provider_manifest=4096)


def pair(c, w, mirror, parent):
    parent.mkdir()
    work = parent / "work"
    work.mkdir()
    prepared = w.PreparedExports(parent / "private",
        c.Identity("synthetic-integration-only", "1"*64), small_budget(c))
    owned = dict(prepared.owned)
    copied = mirror.CopyMirror(prepared, work, deadline=time.monotonic()+20)
    need(prepared.owned == owned, "mirror initialization changed writer ownership")
    copied.install()
    return prepared, copied, work


def mirror_checks(c, w, mirror, root):
    prepared, copied, work = pair(c, w, mirror, root / "mirror")
    need(len(c.NAMES) == 30 and {p.name for p in work.iterdir()} == set(c.NAMES),
         "all 30 work placeholders before any source preparation")
    for name in c.NAMES:
        a, b = prepared.directory/name, work/name
        need(a.read_bytes() == b.read_bytes() and a.stat().st_ino != b.stat().st_ino
             and a.stat().st_nlink == b.stat().st_nlink == 1, "ordinary independent copies")
    name = next(iter(c.ALIASES))
    body = b'{"synthetic_fixture":"changed_alias"}\n'
    prepared.write(name, body)
    copies = copied.io["copies"]
    owned = dict(prepared.owned)
    prepared.write(name, body)
    copied.update(name)
    need(copied.io["copies"] == copies == 1, "unchanged bytes copied again")
    need(all(prepared.owned[k] == owned[k] for k in owned if k != name),
         "mirror touched unrelated writer ownership")
    final = copied.finish()
    need(final["all_declared_files_verified"] and not final["prior_mirror_failure"]
         and final["logical_payload_envelope_bytes"] ==
         2*prepared.budget.total+2*max(prepared.budget.cap(n) for n in c.NAMES),
         "mirror completion or logical payload formula")
    ROWS.append({"group": "I1", "passed": True, "work_files": 30, "changed_copies": copies,
                 "all_file_inodes_independent": True, "mirror_report": final})

    prepared, copied, work = pair(c, w, mirror, root / "mirror_failure")
    old = (work/name).read_bytes()
    actual_replace = os.replace

    def fail_work_replace(src, dst):
        if Path(dst) == work/name:
            raise OSError(28, "synthetic mirror replacement failure")
        return actual_replace(src, dst)

    with mock.patch.object(mirror.os, "replace", fail_work_replace):
        observed = reject(lambda: prepared.write(name, body), "replacement fault was ignored")
    need((work/name).read_bytes() == old and (prepared.directory/name).read_bytes() == body,
         "failed mirror replaced prior published work bytes")
    need(len(copied.failures) == 1 and not list(work.glob(".priority-mirror-*")),
         "failure was not latched or own temporary remained")
    final_failure = reject(copied.finish, "private success concealed missing mirror bytes")
    ROWS.append({"group": "I2", "passed": True, "fault": observed,
                 "final_check_failure": final_failure, "old_work_bytes_retained": True})


def wrapper_case(c, w, mirror, template, root, mode):
    work = root / mode
    work.mkdir()
    inputs = {"inputs/mock/f%02d.bin" % i: ("fixture-%02d" % i).encode() for i in range(17)}
    expected = {name: identity(raw) for name, raw in inputs.items()}
    clock, summaries, phases, packs = Clock(), [], [], []
    module = types.ModuleType("_integration_template_" + mode)
    module.__file__ = template.__file__
    exec(compile(template._admitted_raw, module.__file__, "exec"), module.__dict__)
    common = types.SimpleNamespace(**{k: v for k, v in vars(c).items() if not k.startswith("__")})
    common.Science = lambda *_: types.SimpleNamespace(inputs=expected)
    state = {}

    def prepare_exports(directory, claimed_identity):
        prepared = w.PreparedExports(directory, claimed_identity, small_budget(c))
        state["prepared"] = prepared
        return prepared

    def copy_mirror(prepared, target, *, deadline):
        need(deadline == 600, "whole-wrapper mirror deadline drift")
        result = mirror.CopyMirror(prepared, target, deadline=time.monotonic()+20)
        state["mirror"] = result
        return result

    def phase(argv, *, environment, logs, deadline, cap):
        need(set(c.NAMES) <= {p.name for p in work.iterdir()}, "phase started before all exports")
        need(cap == 262144, "wrapper log cap drift")
        phases.append({"argv": argv, "deadline": deadline})
        for path in logs.values():
            path.write_bytes(b"")
        task = work/"hepta_step_projection_task"
        if len(phases) == 1:
            need(argv == [sys.executable, module.__file__, "_prepare", str(task)]
                 and deadline == 65, "prepare contract drift")
            if mode == "prepare_throw":
                raise OSError("synthetic unknown preparation state")
            if mode == "prepare_alive":
                return {"pid": 101, "group_absent": False, "complete": False}
            for name, raw in inputs.items():
                target = task/name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            (task/"input_provenance.json").write_bytes(c.encode({
                "commit": c.COMMIT, "files": [{"path": n, **v} for n, v in expected.items()]}))
            if mode == "input_changed":
                (task/next(iter(inputs))).write_bytes(b"changed")
        else:
            expected_argv = [sys.executable, str(task/"sources/run_generator_step_projection.py"),
                "--base-results", str(task/"inputs/original"),
                "--source-manifest", str(task/"sources/source_manifest.json"),
                "--source-manifest-sha256", "12710d79c2158bbd1a8c2fb129adcb83fd87a4f9410e8cfcc0153e48d3d66ea7",
                "--output", str(task/"outputs/step_projection"), "--request-id", c.SCIENCE,
                "--max-seconds", "480"]
            need(len(phases) == 2 and argv == expected_argv and deadline == 487,
                 "scientific argv/deadline/attempt count drift")
            if mode == "science_alive":
                return {"pid": 102, "group_absent": False, "complete": False}
            output = task/"outputs/step_projection"
            output.mkdir(parents=True)
            (output/"result.json").write_bytes(c.encode({"complete": True, "synthetic_fixture": True}))
        return {"pid": 100+len(phases), "group_absent": True, "complete": True}

    def pack(task, prepared, science, *, deadline):
        packs.append(str(task))
        need(deadline == 590, "packing deadline drift")
        if mode == "mirror_latched":
            state["mirror"].failures.append({"artifact": c.INDEX, "type": "SyntheticFailure"})
        return {"required_exit_code": 0, "complete": True}

    def emit(value, descriptor=1):
        summaries.append(value)
        if mode == "after_emit_deadline":
            clock.now = 601

    module.load_bundle = lambda: ({"inventory": b"", "base_manifest": b""}, {
        "priority_common": common,
        "priority_writer": types.SimpleNamespace(PreparedExports=prepare_exports, pack=pack),
        "provider_export_mirror": types.SimpleNamespace(CopyMirror=copy_mirror),
        "priority_phase": types.SimpleNamespace(run_phase=phase)})
    module.TRANSPORT_ID = "synthetic-integration-only"
    module.STARTED, module.time, module.emit = 0.0, clock, emit
    module.sys = types.SimpleNamespace(argv=[module.__file__], executable=sys.executable)
    previous = Path.cwd()
    try:
        os.chdir(work)
        exit_code = module.main()
    finally:
        os.chdir(previous)
    unknown = mode in ("prepare_throw", "prepare_alive", "science_alive")
    need(exit_code == (0 if mode == "success" else 1), "wrapper accepted failure: " + mode)
    need(len(phases) == (1 if mode.startswith("prepare_") or mode == "input_changed" else 2),
         "unexpected additional phase")
    need(len(packs) == (0 if unknown else 1), "archive on nonquiescent source")
    need(summaries and (not unknown or summaries[-1]["archive_skipped"] is True),
         "missing quiescence failure summary")
    if mode == "mirror_latched":
        need(summaries[-1]["delivery_reported_complete"] is True
             and summaries[-1]["complete"] is False, "pack success concealed mirror failure")
    return {"mode": mode, "exit_code": exit_code, "phase_calls": len(phases),
            "pack_calls": len(packs), "summary_before_final_return": summaries[-1],
            "all_preparation_and_scientific_calls_stubbed": True}


def wrapper_checks(c, w, mirror, template, root):
    rows = [wrapper_case(c, w, mirror, template, root, mode) for mode in
            ("success", "input_changed", "prepare_throw", "prepare_alive", "science_alive",
             "mirror_latched", "after_emit_deadline")]
    ROWS.append({"group": "I3", "passed": True, "cases": rows,
                 "science_runs": 0, "actual_input_pin_authentication_claimed": False})


def real_phase_checks(phase, root):
    results = []
    for mode in ("success", "stdout_overflow", "stderr_overflow"):
        folder = root/("phase_" + mode)
        folder.mkdir()
        code = "import os; os.write(1,b'ok'); os.write(2,b'err')"
        if mode.endswith("overflow"):
            descriptor = 1 if mode.startswith("stdout") else 2
            code = "import os; os.write(%d,b'x'*4096)" % descriptor
        result = phase.run_phase([sys.executable, "-I", "-B", "-c", code], environment=os.environ.copy(),
            logs={k: folder/(k+".txt") for k in ("stdout", "stderr")},
            deadline=time.monotonic()+2, cap=128)
        need(result["group_absent"] is True and all(v["bytes"] <= 128 for v in result["logs"].values()),
             "real short child did not become quiescent or logs exceeded cap")
        need(result["complete"] == (mode == "success"), "real short child completion mismatch")
        if mode.endswith("overflow"):
            stream = mode.removesuffix("_overflow")
            need(stream in result["log_overflow"] and result["logs"][stream]["bytes"] == 128
                 and (folder/(stream+".txt")).read_bytes() == b"x"*128,
                 "overflow did not preserve the exact bounded prefix")
        else:
            need((folder/"stdout.txt").read_bytes() == b"ok"
                 and (folder/"stderr.txt").read_bytes() == b"err", "successful child log bytes changed")
        results.append({"mode": mode, "record": result})
    ROWS.append({"group": "I4", "passed": True, "real_short_stdlib_children": 3, "cases": results})


def simulated_phase(phase, root, mode):
    root.mkdir()
    clock = Clock(0.5 if mode == "cleanup_overrun" else 0.0)
    alive = [mode != "late_hash"]
    kills, waits = [], []
    streams = []
    for _ in range(2):
        read_fd, write_fd = os.pipe()
        os.close(write_fd)
        streams.append(os.fdopen(read_fd, "rb", buffering=0))
    process = types.SimpleNamespace(pid=987654321, stdout=streams[0], stderr=streams[1], poll=lambda: 0)
    actual_selector, actual_read = phase.selectors.DefaultSelector, Path.read_bytes
    class Selector:
        def __init__(self):
            self.inner = actual_selector()
        def register(self, *args):
            return self.inner.register(*args)
        def unregister(self, *args):
            return self.inner.unregister(*args)
        def get_map(self):
            return self.inner.get_map()
        def close(self):
            self.inner.close()
        def select(self, timeout):
            waits.append({"clock": clock.now, "timeout": timeout})
            return self.inner.select(timeout=timeout)
    def kill(_):
        kills.append(clock.now)
        if mode != "cleanup_overrun":
            alive[0] = False
    def read(path):
        raw = actual_read(path)
        if mode == "late_hash" and path.parent == root:
            clock.now = 101
        return raw
    with contextlib.ExitStack() as stack:
        for obj, name, value in ((phase, "time", clock), (phase.subprocess, "Popen", lambda *a, **k: process),
             (phase, "group_exists", lambda _: alive[0]), (phase, "kill_group", kill),
             (phase.selectors, "DefaultSelector", Selector), (Path, "read_bytes", read)):
            stack.enter_context(mock.patch.object(obj, name, value))
        result = phase.run_phase(["synthetic-no-process"], environment={},
            logs={k: root/(k+".txt") for k in ("stdout", "stderr")}, deadline=100, cap=128)
    need(result["complete"] is False, "simulated fault accepted")
    if mode == "leader_left_group":
        need(kills and result["unexpected_group_after_leader"] and result["group_absent"],
             "leader exit concealed a live descendant group")
    elif mode == "cleanup_overrun":
        need(result["cleanup_deadline_exceeded"] and not result["group_absent"] and kills,
             "cleanup overrun was not observed")
        need(all(0 <= v["timeout"] <= min(0.02, max(0, kills[0]+2-v["clock"])) for v in waits),
             "wait extended the original cleanup deadline")
    else:
        need(result["timeout"] and result["exit_code"] == 0 and result["group_absent"],
             "hash/finalization overrun accepted as success")
    return {"mode": mode, "record": result, "kill_interceptions": kills, "waits": waits,
            "real_process_created": False}


def main():
    need(sys.flags.optimize == 0 and sys.flags.isolated == 1, "run under isolated assertion-enabled Python")
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    output = Path(parser.parse_args().output)
    need(not output.exists() and output.absolute() == output.resolve(), "new output path required")
    modules, before = load_sources()
    c, w, mirror, phase, template = [modules[n] for n in
        ("priority_common", "priority_writer", "provider_export_mirror", "priority_phase",
         "cloud_priority_wrapper_template")]
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="integration-fixture-", dir=output.parent) as folder:
        root = Path(folder)
        mirror_checks(c, w, mirror, root)
        wrapper_checks(c, w, mirror, template, root)
        real_phase_checks(phase, root)
        rows = [simulated_phase(phase, root/mode, mode) for mode in
                ("leader_left_group", "cleanup_overrun", "late_hash")]
        ROWS.append({"group": "I5", "passed": True, "cases": rows})
    after = {name: identity((ROOT/name).read_bytes()) for name in PINS}
    need(before == after and [v["group"] for v in ROWS] == ["I1", "I2", "I3", "I4", "I5"],
         "source changed or incomplete fixed cohort")
    result = {"schema": "hepta-priority-integration-synthetic-v1", "passed": True, "groups": ROWS,
              "source_before": before, "source_after": after, "elapsed_seconds": time.monotonic()-started,
              "scientific_runs": 0, "provider_calls": 0, "original_scientific_inputs_prepared": 0,
              "real_short_stdlib_children": 3, "temporary_fixture_trees_retained": False}
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": True, "groups": 5, "real_short_stdlib_children": 3, "science_runs": 0}))


if __name__ == "__main__":
    main()
