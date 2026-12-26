"""Observe only the loader boundary; enable profiling after its normal return."""
import sys
import time


class LoadBoundary:
    def __init__(self, load_function, observer):
        self.load_code = load_function.__code__
        self.observer = observer
        self.tool_id = None
        self.tool_name = "pft-operator-profile-load-boundary-v2"
        self.registered = []
        self.local_enabled = False
        self.starts = self.normal_returns = self.boundary_callbacks = 0
        self.start_ns = self.load_wall_ns = None
        self.profile_events_before_activation = None
        self.profile_started = self.released = False
        self.errors = []

    def _error(self, error):
        if len(self.errors) < 8:
            self.errors.append(type(error).__name__ + ": " + str(error)[:400])
        if self.tool_id is not None and self.local_enabled:
            sys.monitoring.set_local_events(self.tool_id, self.load_code, 0)
            self.local_enabled = False

    def _started(self, code, offset):
        entered = time.perf_counter_ns()
        try:
            self.boundary_callbacks += 1
            if code is not self.load_code or self.starts != 0 or sys.getprofile() is not None:
                raise RuntimeError("loader boundary or pre-load profiler identity differs")
            self.starts = 1
            self.start_ns = entered
        except Exception as error:
            self._error(error)

    def _returned(self, code, offset, returned):
        ended = time.perf_counter_ns()
        try:
            self.boundary_callbacks += 1
            if code is not self.load_code or self.starts != 1 or self.normal_returns != 0:
                raise RuntimeError("loader returned without one unique start")
            if sys.getprofile() is not None:
                raise RuntimeError("global profiling appeared inside the loader")
            self.profile_events_before_activation = self.observer.events
            if self.profile_events_before_activation != 0:
                raise RuntimeError("observer events occurred before loader completion")
            self.normal_returns = 1
            self.load_wall_ns = ended - self.start_ns
            sys.monitoring.set_local_events(self.tool_id, self.load_code, 0)
            self.local_enabled = False
            # Discovery only registers targets; it does not replace any callable.
            self.observer.discovery(returned)
            # A profile return event for the loader may follow this local event.
            # Do not discover twice or count a call whose start was not observed.
            self.observer.load_code = None
            self.observer.start()
            self.profile_started = True
        except Exception as error:
            self._error(error)

    def start(self):
        if not hasattr(sys, "monitoring"):
            raise RuntimeError("this boundary requires pinned CPython 3.12 monitoring")
        if sys.getprofile() is not None:
            raise RuntimeError("an existing profiler must not be replaced")
        monitor = sys.monitoring
        for candidate in (3, 4):
            if monitor.get_tool(candidate) is None:
                self.tool_id = candidate
                break
        if self.tool_id is None:
            raise RuntimeError("no unowned local monitoring slot")
        monitor.use_tool_id(self.tool_id, self.tool_name)
        try:
            if monitor.get_events(self.tool_id) != 0 or monitor.get_local_events(
                    self.tool_id, self.load_code) != 0:
                raise RuntimeError("unowned monitoring slot has stale active events")
            for event, function in ((monitor.events.PY_START, self._started),
                                    (monitor.events.PY_RETURN, self._returned)):
                old = monitor.register_callback(self.tool_id, event, function)
                if old is not None:
                    monitor.register_callback(self.tool_id, event, old)
                    raise RuntimeError("unowned monitoring slot has a stale callback")
                self.registered.append(event)
            monitor.set_local_events(self.tool_id, self.load_code,
                                     monitor.events.PY_START | monitor.events.PY_RETURN)
            self.local_enabled = True
        except Exception:
            self.close()
            raise

    def close(self):
        if self.tool_id is None or self.released:
            return
        monitor = sys.monitoring
        if monitor.get_tool(self.tool_id) != self.tool_name:
            self.errors.append("monitoring slot ownership changed; not overwritten")
            return
        if self.local_enabled:
            monitor.set_local_events(self.tool_id, self.load_code, 0)
            self.local_enabled = False
        # free_tool_id alone does not unregister events or callbacks.
        for event in self.registered:
            monitor.register_callback(self.tool_id, event, None)
        monitor.free_tool_id(self.tool_id)
        self.released = True

    def report(self):
        return {
            "schema": "pft.operator-profile.load-boundary.v2",
            "mechanism": "local PY_START/PY_RETURN on the frozen loader code only",
            "global_monitoring_events_enabled": False,
            "observer_events_before_activation": self.profile_events_before_activation,
            "boundary_callbacks": self.boundary_callbacks,
            "load_starts": self.starts,
            "load_normal_returns": self.normal_returns,
            "load_wall_ns": self.load_wall_ns,
            "load_wall_is_boundary_timing_with_boundary_overhead": True,
            "load_wall_internal_components_resolved": False,
            "profile_started_after_normal_load_return": self.profile_started,
            "tool_id": self.tool_id,
            "owned_monitoring_slot_released": self.released,
            "errors": self.errors,
            "complete": bool(self.starts == 1 and self.normal_returns == 1
                             and self.boundary_callbacks == 2 and self.profile_started
                             and self.released and not self.errors),
        }

