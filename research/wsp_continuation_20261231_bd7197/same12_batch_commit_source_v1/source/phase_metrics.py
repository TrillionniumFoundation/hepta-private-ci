"""Bounded observational counters, never algorithmic inputs.
Intervals are inclusive. Scheduler counters are rusage events, not wait time.
"""
import resource
import time

PHASES = (
    "fixtures", "shared_construct", "shared_prepare", "shared_anchor_objective",
    "direct_solve", "direct_kkt", "direct_endpoint_objective",
    "bp_run", "bp_constant_views", "bp_parameter_views",
    "bp_graph_forward", "bp_graph_backward", "bp_gradient_decode",
    "bp_error_reference", "bp_projection_target", "bp_projection_solve",
    "bp_kkt", "bp_projection_save", "bp_warm_capture", "bp_diagnostic",
    "direct_realize", "bp_realize", "direct_final_objective", "bp_final_objective",
)
IO_KINDS = (
    "token_write", "token_fsync", "token_dir_fsync",
    "token_close_readback", "token_reference_read", "token_serialize",
    "token_encode_restore", "named_write", "named_fsync",
    "named_dir_fsync", "named_readback", "journal_write",
    "journal_fsync", "journal_close_fsync", "journal_dir_fsync",
    "journal_readback", "journal_record_readback",
    "batch_commit_readback", "batch_directory_fsync",
)
COUNTER_KEYS = ("voluntary_context_switches", "involuntary_context_switches",
                "block_input_operations", "block_output_operations")
MAX_PHASE_CALLS = 4096
MAX_IO_CALLS = 1 << 31
MAX_RECENT_PHASES = 16
MAX_NESTING = 8

def _need(ok, code):
    if not ok:
        raise RuntimeError(code)

def _sample():
    wall = time.monotonic_ns()
    cpu = time.process_time_ns()
    wall_after_cpu = time.monotonic_ns()
    used = resource.getrusage(resource.RUSAGE_SELF)
    counters = (int(used.ru_nvcsw), int(used.ru_nivcsw),
                int(used.ru_inblock), int(used.ru_oublock))
    return wall, cpu, counters, wall_after_cpu

def _blank():
    return {"attempts": 0, "returns": 0, "exceptions": 0,
            "wall_ns": 0, "cpu_ns": 0, "max_wall_ns": 0, "max_cpu_ns": 0,
            "cpu_sample_wall_lower_ns": 0, "cpu_sample_wall_upper_ns": 0,
            "cpu_exceeds_nominal_wall_count": 0,
            **{key: 0 for key in COUNTER_KEYS}}

class _Span:
    def __init__(self, owner, name, step):
        self.owner, self.name, self.step = owner, name, step
        self.started = None
        self.ordinal = None

    def __enter__(self):
        owner = self.owner
        if owner is None:
            return self
        _need(self.name in PHASES, "FIXED_OBSERVATION_PHASE")
        _need(self.step is None or type(self.step) is int and 1 <= self.step <= 128,
              "FIXED_OBSERVATION_STEP")
        _need(owner.phase_calls < MAX_PHASE_CALLS and len(owner.active) < MAX_NESTING,
              "BOUNDED_OBSERVATION_PHASE_CALLS")
        owner.phase_calls += 1
        self.ordinal = owner.phase_calls
        owner.phases[self.name]["attempts"] += 1
        self.started = _sample()
        owner.active.append((self.ordinal, self.name, self.step))
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.owner is None:
            return False
        owner = self.owner
        stopped = _sample()
        _need(owner.active and owner.active[-1][0] == self.ordinal,
              "OBSERVATION_STACK_ORDER")
        owner.active.pop()
        change = owner._finish(owner.phases[self.name], self.started, stopped,
                               exc_type is None)
        owner.recent.append({"phase_ordinal": self.ordinal, "phase": self.name,
                             "step": self.step, "returned": exc_type is None,
                             "error_type": None if exc_type is None else exc_type.__name__[:80],
                             **change})
        del owner.recent[:-MAX_RECENT_PHASES]
        return False

def phase(observer, name, step=None):
    return _Span(observer, name, step)

class PhaseMetrics:
    def __init__(self):
        self.started = _sample()
        self.phases = {name: _blank() for name in PHASES}
        self.io = {name: _blank() for name in IO_KINDS}
        self.phase_calls = self.io_calls = 0
        self.active, self.recent = [], []

    def _finish(self, stats, start, stop, returned):
        wall, cpu = stop[0]-start[0], stop[1]-start[1]
        lower, upper = max(0, stop[0]-start[3]), stop[3]-start[0]
        _need(start[0] <= start[3] <= stop[0] <= stop[3], "ORDERED_CPU_WALL_BRACKETS")
        deltas = tuple(b-a for a, b in zip(start[2], stop[2]))
        _need(wall >= 0 and cpu >= 0 and all(v >= 0 for v in deltas),
              "MONOTONE_OBSERVATION_COUNTERS")
        stats["returns" if returned else "exceptions"] += 1
        stats["wall_ns"] += wall
        stats["cpu_ns"] += cpu
        stats["cpu_sample_wall_lower_ns"] += lower
        stats["cpu_sample_wall_upper_ns"] += upper
        stats["cpu_exceeds_nominal_wall_count"] += int(cpu > wall)
        stats["max_wall_ns"] = max(stats["max_wall_ns"], wall)
        stats["max_cpu_ns"] = max(stats["max_cpu_ns"], cpu)
        for key, value in zip(COUNTER_KEYS, deltas):
            stats[key] += value
        _need(all(type(value) is int and 0 <= value < (1 << 63)
                  for value in stats.values()), "OBSERVATION_COUNTER_INTEGER_CAP")
        return {"wall_ns": wall, "cpu_ns": cpu,
                "cpu_sample_wall_lower_ns": lower, "cpu_sample_wall_upper_ns": upper,
                **dict(zip(COUNTER_KEYS, deltas))}

    def run_io(self, name, operation, *args, **kwargs):
        _need(name in IO_KINDS and self.io_calls < MAX_IO_CALLS,
              "FIXED_BOUNDED_IO_OBSERVATION")
        self.io_calls += 1
        stats = self.io[name]
        stats["attempts"] += 1
        started = _sample()
        returned = False
        try:
            result = operation(*args, **kwargs)
            returned = True
            return result
        finally:
            self._finish(stats, started, _sample(), returned)

    def snapshot(self):
        stopped = _sample()
        return {
            "schema": "hepta.same12.phase-io-observation.v2",
            "phase_attempts": self.phase_calls, "io_attempts": self.io_calls,
            "wall_since_observer_creation_ns": stopped[0]-self.started[0],
            "cpu_since_observer_creation_ns": stopped[1]-self.started[1],
            "creation_cpu_sample_wall_lower_ns": max(0, stopped[0]-self.started[3]),
            "creation_cpu_sample_wall_upper_ns": stopped[3]-self.started[0],
            "clock_sample_order": ["wall_before_cpu", "process_cpu", "wall_after_cpu", "rusage"],
            "cpu_is_process_wide_not_single_thread_wall_time": True,
            "nominal_wall_and_cpu_are_not_simultaneously_sampled": True,
            "cpu_sample_wall_brackets_do_not_assert_cpu_less_than_wall": True,
            "rusage_since_creation": dict(zip(
                COUNTER_KEYS, (b-a for a, b in zip(self.started[2], stopped[2])))),
            "phase_intervals": {key: dict(value) for key, value in self.phases.items()},
            "io_intervals": {key: dict(value) for key, value in self.io.items()},
            "active_phase_prefix": list(self.active),
            "last_completed_or_exception_phase_scopes": list(self.recent),
            "retained_recent_phase_scopes_limit": MAX_RECENT_PHASES,
            "all_phase_aggregate_counts_retained": True,
            "inclusive_nested_intervals_must_not_be_summed": True,
            "rusage_block_operations_are_not_bytes": True,
            "scheduler_wait_time_directly_measured": False,
            "not_separately_instrumented": ["owner", "runtime_binding", "source_input_hashing",
                              "archive_creation", "provider", "library_upload",
                              "individual_open_close_calls"],
            "window_elapsed_includes_unclassified_gaps": True,
            "hard_exit_may_omit_unsaved_observation_tail": True,
            "observations_never_select_points_or_change_math": True,
        }
