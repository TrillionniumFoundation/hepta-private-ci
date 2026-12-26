"""Bounded CPython event observer; no model hook or function replacement."""
import sys
import time


class Observer:
    def __init__(self, max_events=5000000):
        self.max_events = max_events
        self.targets, self.c_rules = {}, {}
        self.active, self.stack, self.stats = {}, [], {}
        self.c_frames, self.c_sequence = {}, 0
        self.events = self.callback_wall_ns = 0
        self.errors = []
        self.disabled = False
        self.load_code = self.discovery = None
        self.function = self._callback

    def register(self, name, function, owner=None):
        code = getattr(function, "__func__", function).__code__
        self.targets.setdefault(code, []).append((name, owner))

    def register_c(self, function, classifier):
        self.c_rules[function.__code__] = classifier

    def after_load(self, function, discover):
        self.load_code, self.discovery = function.__code__, discover

    def fail(self, message):
        if len(self.errors) < 16:
            self.errors.append(str(message)[:512])
        self.disabled = True
        sys.setprofile(None)

    def _start(self, token, name, now):
        if token in self.active:
            raise RuntimeError("duplicate observed frame")
        stat = self.stats.setdefault(name, {"calls_started": 0, "return_events": 0,
            "c_exception_events": 0, "inclusive_wall_ns": 0,
            "measured_child_wall_ns": 0, "self_wall_ns": 0})
        stat["calls_started"] += 1
        self.active[token] = {"name": name, "start": now, "child": 0,
                              "parent": self.stack[-1] if self.stack else None}
        self.stack.append(token)

    def _finish(self, token, now, exception=False):
        entry = self.active.pop(token)
        if not self.stack or self.stack.pop() != token:
            raise RuntimeError("observed call nesting differs")
        elapsed = now-entry["start"]
        if elapsed < entry["child"]:
            raise RuntimeError("observed child time exceeds parent")
        stat = self.stats[entry["name"]]
        stat["return_events"] += 1
        stat["c_exception_events"] += int(exception)
        stat["inclusive_wall_ns"] += elapsed
        stat["measured_child_wall_ns"] += entry["child"]
        stat["self_wall_ns"] += elapsed-entry["child"]
        if entry["parent"] in self.active:
            self.active[entry["parent"]]["child"] += elapsed

    def _callback(self, frame, event, arg):
        entered = time.perf_counter_ns()
        try:
            self.events += 1
            if self.events > self.max_events:
                self.fail("predeclared profile event limit exceeded")
                return
            code, frame_id = frame.f_code, id(frame)
            if event == "call":
                for name, owner in self.targets.get(code, ()):
                    if owner is None or frame.f_locals.get("self") is owner:
                        self._start(("python", frame_id), name, entered)
                        break
            elif event == "return":
                if self.c_frames.get(frame_id):
                    raise RuntimeError("Python frame returned with an open C call")
                token = ("python", frame_id)
                if token in self.active:
                    self._finish(token, entered)
                if code is self.load_code and arg is not None:
                    self.discovery(arg)
            elif event == "c_call" and code in self.c_rules:
                name = self.c_rules[code](arg)
                token = None
                if name is not None:
                    self.c_sequence += 1
                    token = ("c", frame_id, self.c_sequence)
                    self._start(token, name, entered)
                # CPython may expose a different bound-method object at return.
                # Pair every C event by its calling frame and LIFO order instead.
                self.c_frames.setdefault(frame_id, []).append(token)
            elif event in ("c_return", "c_exception") and code in self.c_rules:
                pending = self.c_frames.get(frame_id)
                if not pending:
                    raise RuntimeError("C return without a corresponding call")
                token = pending.pop()
                if not pending:
                    del self.c_frames[frame_id]
                if token is not None:
                    self._finish(token, entered, event == "c_exception")
        except Exception as error:
            self.fail(type(error).__name__+": "+str(error))
        finally:
            self.callback_wall_ns += time.perf_counter_ns()-entered

    def start(self):
        if sys.getprofile() is not None:
            raise RuntimeError("an existing profiler must not be replaced")
        sys.setprofile(self.function)

    def stop(self):
        current = sys.getprofile()
        if current is not self.function and not (self.disabled and current is None):
            self.errors.append("profile identity changed during execution")
        sys.setprofile(None)

    def report(self):
        return {"schema": "pft.operator-profile.events.v1", "events": self.events,
            "event_limit": self.max_events, "callback_self_wall_ns": self.callback_wall_ns,
            "callback_time_is_not_complete_observer_overhead": True,
            "unprofiled_latency_estimated_by_subtraction": False,
            "current_python_thread_only": True, "native_worker_time_included_in_call_wall": True,
            "python_return_event_does_not_prove_success": True,
            "python_success_is_checked_by_original_scientific_receipts": True,
            "stats": self.stats, "open_observed_calls": len(self.active),
            "open_c_calls": sum(len(v) for v in self.c_frames.values()),
            "errors": self.errors, "complete": not self.errors and not self.active and not self.c_frames,
            "profile_restored_to_none": sys.getprofile() is None,
            "model_hooks_installed": 0, "scientific_functions_replaced": 0}
