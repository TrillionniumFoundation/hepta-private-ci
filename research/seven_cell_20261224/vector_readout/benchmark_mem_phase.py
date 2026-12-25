"""Finite, synthetic MEM phase costs; no task data, learning, or quality claim.

Linux x86-64 only, using the existing sealed image owner. Each dimension has one
correctness pass, one warmup, and five timed repetitions per path. Output capture
and terminal state observation are timed; comparisons and hashing are not.
"""
from time import perf_counter_ns

MODULE_ENTRY_NS = perf_counter_ns()

import argparse
import base64
import ctypes as ct
from datetime import datetime, timezone
import gc
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
from statistics import median
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
EVENTS, PERIOD, GAP_AT, CAPACITY, Q = 2048, 3600, 1024, 168, 1 << 24
IMAGE_PIN = "11478bb4b93ea8f4632d94e9fa96fc4a4f69c9e583c72f6f78a2235d30f797ae"
CORE_PIN = "c4d9418ceb7820d3971bf9f8a46189e214d29b79560c692a31abea5657b52816"
METHODS = ("inplace_foreign_abi", "phase_ring_wrapper", "deque_reference")
SOURCES = ("benchmark_mem_phase.py", "mem_phase_ring.hepta", "mem_phase_adapter.py",
           "mem_phase_reference.py", "test_mem_phase.py", "build_mem_phase.py",
           "pinned_image.py", "adapter.py", "signed_adapter.py", "simplex_adapter.py",
           "build.py", "results/mem_phase_image_v1.json", "results/mem_phase_tests_v2.json")


def hashes():
    return {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES}


def pack(values):
    return struct.pack("<" + "Q" * len(values), *values)


def fixture(width):
    ticks, rows = [], []
    for index in range(EVENTS):
        ticks.append((index + int(index >= GAP_AT)) * PERIOD)
        row = [((index + 1) * 104729 + (column + 1) * 13007) % (2 * Q + 1)
               for column in range(width)]
        if index % 31 == 0:
            row[0] = 0
        if index % 37 == 0:
            row[-1] = 2 * Q
        rows.append(tuple(row))
    return ticks, rows


class InPlaceABI:
    """Preallocated buffers; no per-event Python guard scan or state copy."""

    def __init__(self, kernel, width, ticks, rows):
        from adapter import GUARD, _guarded
        self.guard, self.width, self.kernel = GUARD, width, kernel
        self.state_bytes = 8 * (8 + CAPACITY * width)
        self.row_bytes, self.output_bytes = 8 * width, 8 * (4 + 2 * width)
        self.state = _guarded(bytes(self.state_bytes))
        raw = pack([value for row in rows for value in row])
        self.inputs, self.outputs = _guarded(raw), _guarded(bytes(EVENTS * self.output_bytes))
        self.input_before = bytes(self.inputs)
        self.state_pointer = ct.byref(self.state, GUARD)
        self.output_pointer = ct.byref(self.outputs, GUARD)
        self.arguments = [(tick, ct.byref(self.inputs, GUARD + index * self.row_bytes),
                           ct.byref(self.outputs, GUARD + index * self.output_bytes))
                          for index, tick in enumerate(ticks)]
        self.calls = 0

    def run(self):
        ct.memset(self.state_pointer, 0, self.state_bytes)
        ct.memset(self.output_pointer, 0xa5, EVENTS * self.output_bytes)
        call, state = self.kernel._call, self.state_pointer
        for tick, current, output in self.arguments:
            status = call(tick, self.width, PERIOD, state, self.state_bytes,
                          current, self.row_bytes, output, self.output_bytes)
            if status != 0:
                raise RuntimeError(f"foreign ABI rejected: wrapper={status >> 32}, core={status & 0xffffffff}")
        self.calls += EVENTS
        return (ct.string_at(self.output_pointer, EVENTS * self.output_bytes),
                ct.string_at(self.state_pointer, self.state_bytes))

    def check_buffers(self):
        if bytes(self.inputs) != self.input_before:
            raise AssertionError("in-place path mutated its input storage")
        for buffer in (self.state, self.outputs):
            raw = bytes(buffer)
            if raw[:self.guard] != b"\xd3" * self.guard or raw[-self.guard:] != b"\x6b" * self.guard:
                raise AssertionError("in-place path changed an allocation guard")


def normalize(method, result):
    outputs, state = result
    if method == "inplace_foreign_abi":
        return outputs, state
    output_bytes = pack([value for row in outputs for value in row])
    if method == "phase_ring_wrapper":
        raw = base64.b64decode(state["state_base64"], validate=True)
        if sha256(raw).hexdigest() != state["state_sha256"]:
            raise AssertionError("wrapper snapshot digest mismatch")
        return output_bytes, raw
    return output_bytes, state


def measure(function):
    start, cpu = perf_counter_ns(), time.process_time_ns()
    result = function()
    cpu_ns, wall_ns = time.process_time_ns() - cpu, perf_counter_ns() - start
    return result, {"wall_ns": wall_ns, "process_cpu_ns": cpu_ns}


def dimension(kernel, width, PhaseRing, PhaseMemoryReference):
    prep_start = perf_counter_ns()
    ticks, rows = fixture(width)
    fixture_ns = perf_counter_ns() - prep_start
    prep_start = perf_counter_ns()
    direct = InPlaceABI(kernel, width, ticks, rows)
    preallocation_ns = perf_counter_ns() - prep_start

    def wrapped():
        ring = PhaseRing(kernel, width, PERIOD)
        outputs = [ring.step(tick, row) for tick, row in zip(ticks, rows)]
        return outputs, ring.snapshot()

    def reference():
        ring = PhaseMemoryReference(width, PERIOD)
        outputs = [ring.step(tick, row) for tick, row in zip(ticks, rows)]
        state = {"last_tick": ring.last_tick, "gaps": ring.gaps,
                 "accepted_in_segment": ring.accepted_in_segment,
                 "history": tuple(ring.history)}
        return outputs, state

    runners = dict(zip(METHODS, (direct.run, wrapped, reference)))
    validation_start = perf_counter_ns()
    expected = {method: normalize(method, runners[method]()) for method in METHODS}
    direct.check_buffers()
    abi_output, abi_state = expected["inplace_foreign_abi"]
    if not all(value[0] == abi_output for value in expected.values()):
        raise AssertionError("path outputs differ bit for bit")
    if abi_state != expected["phase_ring_wrapper"][1]:
        raise AssertionError("native paths have different complete terminal state")
    decoded = struct.unpack("<" + "Q" * (len(abi_output) // 8), abi_output)
    output_width = 4 + 2 * width
    for index in range(EVENTS):
        accepted = index + 1 - (GAP_AT if index >= GAP_AT else 0)
        ready = accepted >= CAPACITY
        lags = (*rows[index - 167], *rows[index - 162]) if ready else (Q,) * (2 * width)
        wanted = (int(ready), min(accepted, CAPACITY), accepted % CAPACITY,
                  int(index >= GAP_AT), *lags)
        if decoded[index * output_width:(index + 1) * output_width] != wanted:
            raise AssertionError(f"absolute-index phase oracle differs at event {index}")
    state_words = struct.unpack("<" + "Q" * (len(abi_state) // 8), abi_state)
    ref_state = expected["deque_reference"][1]
    header = (0x484D5031, width, PERIOD, ticks[-1], CAPACITY,
              (EVENTS - GAP_AT) % CAPACITY, 1, 0)
    if state_words[:8] != header or any(value > 2 * Q for value in state_words[8:]):
        raise AssertionError("native terminal header or body differs from the fixed timeline")
    head = header[5]
    history = tuple(tuple(state_words[8 + ((head + row) % CAPACITY) * width:
                                    8 + ((head + row) % CAPACITY + 1) * width])
                    for row in range(CAPACITY))
    if ref_state != {"last_tick": ticks[-1], "gaps": 1,
                     "accepted_in_segment": EVENTS - GAP_AT, "history": history}:
        raise AssertionError("reference time or valid chronological history differs")
    validation_ns = perf_counter_ns() - validation_start

    def verify(method, result):
        if normalize(method, result) != expected[method]:
            raise AssertionError(f"{method} changed outputs or terminal state during timing")
        if method == "inplace_foreign_abi":
            direct.check_buffers()

    warmup, samples = {}, {method: [] for method in METHODS}
    for method in METHODS:
        result, timing = measure(runners[method])
        verify(method, result)
        warmup[method] = timing
    orders = []
    for repeat in range(5):
        offset = repeat % len(METHODS)
        order = METHODS[offset:] + METHODS[:offset]
        orders.append(list(order))
        for method in order:
            result, timing = measure(runners[method])
            verify(method, result)
            samples[method].append(timing)
    summary = {}
    for method, timings in samples.items():
        wall = [entry["wall_ns"] for entry in timings]
        summary[method] = {"median_wall_ms": median(wall) / 1e6,
                           "median_wall_us_per_event": median(wall) / EVENTS / 1e3,
                           "minimum_wall_ms": min(wall) / 1e6,
                           "maximum_wall_ms": max(wall) / 1e6,
                           "median_process_cpu_ms": median(entry["process_cpu_ns"] for entry in timings) / 1e6}
    return {"features": width, "events": EVENTS, "period": PERIOD,
            "gap_at_zero_based_event": GAP_AT, "gap_delta": 2 * PERIOD,
            "ready_outputs": EVENTS - 2 * (CAPACITY - 1),
            "state_bytes": direct.state_bytes, "input_bytes_per_event": direct.row_bytes,
            "output_bytes_per_event": direct.output_bytes,
            "fixture_sha256": sha256(pack(ticks) + pack([v for row in rows for v in row])).hexdigest(),
            "fixture_generation_ns": fixture_ns, "abi_preallocation_and_input_packing_ns": preallocation_ns,
            "initial_three_path_verification_ns": validation_ns,
            "verification": {"all_outputs_bit_equal": True, "absolute_index_oracle": True,
                             "native_complete_terminal_states_equal": True,
                             "reference_time_and_valid_history_equal": True,
                             "all_warmup_and_timed_results_rechecked": True,
                             "output_sha256": sha256(abi_output).hexdigest(),
                             "native_terminal_state_sha256": sha256(abi_state).hexdigest()},
            "warmup": warmup, "timed_method_orders": orders, "samples": samples,
            "summary": summary, "direct_abi_calls": direct.calls}


def worker(args):
    before = hashes()
    image_before = sha256(args.image.read_bytes()).hexdigest()
    build = json.loads((ROOT / "results/mem_phase_image_v1.json").read_bytes())
    qualification = json.loads((ROOT / "results/mem_phase_tests_v2.json").read_bytes())
    if (args.image_sha256 != IMAGE_PIN or image_before != IMAGE_PIN
            or before["mem_phase_ring.hepta"] != CORE_PIN
            or build["image_sha256"] != IMAGE_PIN or build["source_sha256"] != CORE_PIN):
        raise ValueError("benchmark image or HIA source differs from the fixed build")
    if (qualification["exit_code"] != 0 or not qualification["summary"]["passed"]
            or qualification["summary"]["tests_run"] != 11
            or qualification["summary"]["failures"] != 0 or qualification["summary"]["errors"] != 0
            or not qualification["sources_stable"] or qualification["image_sha256"] != IMAGE_PIN
            or any(before[name] != value for name, value in qualification["source_sha256"].items())):
        raise ValueError("current source does not match the completed eleven-test native gate")
    start = perf_counter_ns()
    from mem_phase_adapter import PhaseKernel, PhaseRing
    from mem_phase_reference import PhaseMemoryReference
    import_ns = perf_counter_ns() - start
    start = perf_counter_ns()
    kernel = PhaseKernel(args.image, selected_image_sha256=args.image_sha256,
                         selected_process_image_sha256=args.process_sha256)
    bootstrap_ns = perf_counter_ns() - start
    cases = [dimension(kernel, width, PhaseRing, PhaseMemoryReference) for width in (4, 64)]
    after = hashes()
    image_after = sha256(args.image.read_bytes()).hexdigest()
    if before != after or image_before != image_after:
        raise RuntimeError("source or primary image pathname bytes changed during the benchmark")
    result = {"status": "completed", "worker_pid": os.getpid(), "python": sys.version,
              "platform": platform.platform(), "machine": platform.machine(),
              "cpu_affinity": sorted(os.sched_getaffinity(0)), "gc_enabled": gc.isenabled(),
              "source_sha256_before": before, "source_sha256_after": after,
              "image_sha256_before": image_before, "image_sha256_after": image_after,
              "process_image_sha256_after": sha256(Path("/proc/self/exe").read_bytes()).hexdigest(),
              "source_and_image_bytes_stable": True, "image_observation": kernel.image_observation,
              "qualification": {"file": "mem_phase_tests_v2.json", "tests_passed": 11,
                                "sha256": before["results/mem_phase_tests_v2.json"],
                                "current_adapter_sha256": before["mem_phase_adapter.py"]},
              "dependency_import_ns": import_ns, "sealed_primary_bootstrap_ns": bootstrap_ns,
              "cases": cases, "guarded_wrapper_native_calls": kernel.calls,
              "direct_abi_native_calls": sum(case["direct_abi_calls"] for case in cases),
              "real_task_data_used": False, "task_quality_measured": False,
              "ordinary_agentd_integration_measured": False,
              "child_entry_to_result_ready_ns": perf_counter_ns() - MODULE_ENTRY_NS}
    print(json.dumps(result, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--image-sha256", required=True)
    parser.add_argument("--process-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True, help="new output filename prefix")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args)
        return
    paths = {kind: Path(str(args.out) + suffix) for kind, suffix in
             (("json", ".json"), ("stdout", ".stdout.txt"), ("stderr", ".stderr.txt"), ("report", ".md"))}
    if any(path.exists() for path in paths.values()):
        raise FileExistsError("benchmark outputs already exist; do not overwrite a recorded run")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    started, before = datetime.now(timezone.utc).isoformat(), hashes()
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", "--image", str(args.image),
               "--image-sha256", args.image_sha256, "--process-sha256", args.process_sha256,
               "--out", str(args.out)]
    start = perf_counter_ns()
    with paths["stdout"].open("xb") as stdout, paths["stderr"].open("xb") as stderr:
        completed = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
    outer_ns = perf_counter_ns() - start
    result = {"schema": "hepta.mem-phase-finite-cost-benchmark.v1", "started_utc": started,
              "finished_utc": datetime.now(timezone.utc).isoformat(), "command": command,
              "worker_exit_code": completed.returncode, "fresh_worker_process_wall_ns": outer_ns,
              "source_sha256_before_spawn": before, "source_sha256_after_exit": hashes(),
              "scope": {
                  "events_per_run": EVENTS, "dimensions": [4, 64], "period": PERIOD,
                  "midpoint_gap": "event 1024 has delta 7200; all other deltas are 3600",
                  "runs_per_path_per_dimension": "1 correctness + 1 warmup + 5 timing samples",
                  "inplace_foreign_abi": "preallocated packed input/output and pointers; timed state/output reset, every foreign ABI/core full 168*d state validation, status checks, complete output and terminal state byte capture",
                  "phase_ring_wrapper": "fresh PhaseRing; per-event packing, guards, state/input/output copies, lock, foreign ABI/core checks, output decode and collection; terminal public snapshot including digest/base64",
                  "deque_reference": "fresh independent deque; current-row/time validation, update, complete decoded outputs and private valid-history observation; DOES NOT revalidate all 168*d stored words or foreign memory/guards each event",
                  "outside_path_timers": "fixture generation, ABI input packing/allocation, loader bootstrap, result comparisons/hashes, final serialization and later consumer deallocation",
                  "outer_residual": "subprocess wall minus child entry-to-result-ready; combines startup before first timestamp, final JSON/log transport, shutdown and scheduling; not a pure startup measurement",
                  "limits": "local synthetic state kernel only; no source/CURRENT/FinalUse, ordinary Agentd, neural quality, task benefit, full dynamic-runtime attestation or isolated-machine performance claim"}}
    if completed.returncode == 0:
        result["worker"] = json.loads(paths["stdout"].read_bytes())
        result["outer_process_residual_ns"] = outer_ns - result["worker"]["child_entry_to_result_ready_ns"]
        if before != result["source_sha256_after_exit"] or before != result["worker"]["source_sha256_before"]:
            raise RuntimeError("benchmark source bytes changed across the process boundary; logs retained")
    result["logs"] = {key: {"file": paths[key].name, "sha256": sha256(paths[key].read_bytes()).hexdigest()}
                      for key in ("stdout", "stderr")}
    with paths["json"].open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    lines = ["# MEM phase ring：固定有限成本基准", "",
             "这是本地合成状态核成本，不是任务收益或 ordinary Agentd 端到端性能。",
             "每路每维度先验证完整输出和末态，再进行一次 warmup、五次计时；无随机资格重跑。", ""]
    if completed.returncode == 0:
        observed = result["worker"]
        lines += ["当前资格绑定 `mem_phase_tests_v2.json` 的 11/11 原生门禁；未重跑随机资格。",
                  "修复前 V1 成本与脚本全文另存，不能替代当前包装版本的结果。", "",
                  "| 维度 | 路径 | 2048 事件中位数 ms | 每事件 µs | 五次完整样本 ms |",
                  "|---:|---|---:|---:|---|"]
        for case in observed["cases"]:
            for method in METHODS:
                summary = case["summary"][method]
                samples = ", ".join(f"{sample['wall_ns'] / 1e6:.6f}" for sample in case["samples"][method])
                lines.append(f"| {case['features']} | {method} | {summary['median_wall_ms']:.6f} | {summary['median_wall_us_per_event']:.6f} | {samples} |")
        lines += ["", f"首次 sealed image bootstrap：{observed['sealed_primary_bootstrap_ns'] / 1e6:.6f} ms；"
                  f"依赖导入：{observed['dependency_import_ns'] / 1e6:.6f} ms。",
                  f"整个新子进程：{outer_ns / 1e6:.6f} ms；外层残差：{result['outer_process_residual_ns'] / 1e6:.6f} ms。",
                  "外层残差混合启动、输出传输、退出和调度，不能解释为纯启动耗时。",
                  "", "所有输出逐位相同，两条原生路径完整末态相同；reference 的时钟、gap 和有效历史相同。",
                  "原生路径每事件扫描完整 168×d 状态；deque 的私有状态边界较弱，没有同等全状态重验。",
                  "预分配 ABI 路径没有逐事件 Python packing/guard scan；完整包装则包含这些成本及末态公开快照。",
                  "三路消费表示不同（ABI 为完整原始输出字节，其余为解码列表）；所有输出均保留，比较在计时外。",
                  "一次性输入生成、预打包/分配、bootstrap 和进程开销均在 JSON 单列，没有藏入‘免费’步骤。",
                  "Python/libc 动态依赖未完整 attest；主 ELF 与 /proc/self/exe pin 不提供任何源读取授权。"]
    else:
        lines += [f"子进程失败，exit={completed.returncode}；保留首次 stdout/stderr，不生成成功性能结论。"]
    lines += ["", f"原始记录：`{paths['json'].name}`；脚本 SHA256：`{before['benchmark_mem_phase.py']}`。", ""]
    with paths["report"].open("x", encoding="utf-8") as output:
        output.write("\n".join(lines))
    print(json.dumps({"exit_code": completed.returncode, "record": str(paths["json"]),
                      "report": str(paths["report"]), "outer_wall_ms": outer_ns / 1e6}))
    if completed.returncode:
        raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
