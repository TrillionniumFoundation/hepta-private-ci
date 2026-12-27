"""New actual-hard operation registry over the unchanged qualified recorder."""
from contextlib import AbstractContextManager
from types import SimpleNamespace
from n4_meter import Meter as GroupMeter
from a72g_contract import GENERATION_CALLS

EXTRA = ("input_gate_admission", "bank_postcheck", "forbidden_route")


class Meter(GroupMeter):
    def __init__(self, store):
        super().__init__(store, pure_operations=tuple(GENERATION_CALLS) + EXTRA)
        self.return_names = {}
        self.callbacks = {}
        self.major = []

    def call(self, label, function, *args, **kwargs):
        call_id = self.serial + 1
        value = super().call(label, function, *args, **kwargs)
        self.return_names.setdefault(label, []).append(self.returned_calls[call_id]["capture"])
        return value

    def keep(self, label, value):
        name = self.snapshot(label, value)
        self.major.append(name)
        return name

    def callback(self, label):
        def retain(row):
            # An actual return must be appended before any subsequent check.
            name = self.snapshot(label, row)
            self.callbacks.setdefault(label, []).append(name)
        return retain


class Patch(AbstractContextManager):
    """Observe these exact published functions; do not broaden old Bank/Tree APIs."""
    def __init__(self, meter):
        self.meter = meter
        self.saved = []

    def bind(self, module, name, role):
        original = getattr(module, name)
        def wrapped(*args, **kwargs):
            return self.meter.call(role, original, *args, **kwargs)
        self.saved.append((module, name, original))
        setattr(module, name, wrapped)

    def __enter__(self):
        import qvi_batch as q
        import natural400_input as inp
        import initial_walsh_field as initial
        import learned_mass_readout as readout
        import natural400_readout as legacy
        import natural400_learned_composed as composed
        import natural400_adaptive_actor_core as core
        import natural400_media as media
        import memory_codec as memory
        import neural_media_codecs as codec
        import natural400_terminal as terminal
        from natural400_kernel import FrozenInnovationKernel
        rows = ((core, "forward", "tree_forward"), (inp, "forward", "input_forward"),
            (initial, "forward", "initial_forward"), (initial, "project", "initial_project"),
            (composed, "forward", "composed_forward"), (readout, "forward", "readout_forward"),
            (legacy, "forward", "legacy_readout_forward"), (core, "actor", "actor"),
            (FrozenInnovationKernel, "evaluate", "kernel_forward"),
            (q, "rollout", "q_rollout"), (q, "step", "q_step"), (core, "emit_all", "emit_all"),
            (media, "compose", "compose"), (memory, "serialize_integers", "serialize"),
            (codec, "decode", "decode"), (terminal, "score_tree", "score_tree"),
            (terminal, "score_leaf", "score_leaf"), (media, "exact_reward", "exact_reward"),
            (terminal, "conditional_actual", "conditional_actual"))
        for row in rows:
            self.bind(*row)
        original_math = terminal.math
        def primitive(name):
            f = getattr(original_math, name)
            return lambda *args: self.meter.call("terminal_" + name, f, *args)
        # A private namespace; never monkeypatch the process-wide math module.
        terminal.math = SimpleNamespace(exp=primitive("exp"), log=primitive("log"),
            fsum=primitive("fsum"), isfinite=original_math.isfinite)
        self.saved.append((terminal, "math", original_math))
        for module, name in ((q, "pullback"), (q, "initial_pullback"),
                             (inp, "pullback"), (initial, "pullback"),
                             (readout, "pullback"), (memory, "admit")):
            original = getattr(module, name)
            label = module.__name__ + "." + name
            def denied(*args, _label=label, **kwargs):
                def fail(*a, **k):
                    raise RuntimeError("Outside frozen actual-hard producer: " + _label)
                return self.meter.call("forbidden_route", fail, *args, **kwargs)
            self.saved.append((module, name, original)); setattr(module, name, denied)
        return self

    def __exit__(self, *unused):
        for module, name, original in reversed(self.saved):
            setattr(module, name, original)
        self.saved.clear()
        return False


def check_complete_counts(meter):
    meter.store.flush("before_actual_hard_count_gate")
    row = meter.record()
    expected = dict(GENERATION_CALLS, input_gate_admission=1, bank_postcheck=1)
    actual = {k.split(":", 1)[1]: v for k, v in row["calls"].items()}
    if set(actual) != set(expected):
        raise ValueError("Actual operation set differs from the frozen producer")
    for name, n in expected.items():
        c = actual[name]
        if c != {"requested": n, "attempted": n, "returned": n, "failed": 0, "refused_before_call": 0}:
            raise ValueError("Actual successful operation count differs: " + name)
    total = sum(expected.values())
    if (row["actual_returned_calls"] != total or row["recorded_return_calls"] != total
            or row["durable_return_calls"] != total or row["pending_return_ids"]
            or row["actual_returned_without_complete_capture_ids"] or row["logging_errors"]):
        raise ValueError("Complete actual, recorded, durable return frontiers required")
    return row
