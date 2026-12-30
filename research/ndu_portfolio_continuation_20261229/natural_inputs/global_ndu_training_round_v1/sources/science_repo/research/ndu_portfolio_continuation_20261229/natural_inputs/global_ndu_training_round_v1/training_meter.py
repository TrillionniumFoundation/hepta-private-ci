"""Actual dense-forward hooks with bounded per-prediction summaries."""
import math
import time
import torch
from training_models import PER_EXAMPLE

CAPS = dict(prediction_attempts=3328, prediction_completed=3328,
            dense_macs=17114333184, block_events=2449408, output_bytes=519700480,
            model_backward_attempts=384, model_backward_completed=384)


class Budget:
    def __init__(self):
        self.actual = dict.fromkeys(CAPS, 0)

    def add(self, name, amount):
        if type(amount) is not int or amount < 0:
            raise ValueError("nonnegative actual work")
        self.actual[name] += amount
        if self.actual[name] > CAPS[name]:
            raise RuntimeError("frozen actual work cap exceeded: " + name)

    def admit(self, quote):
        if self.actual["prediction_attempts"] >= CAPS["prediction_attempts"]:
            raise RuntimeError("prediction attempt budget exhausted")
        for key, amount in zip(("dense_macs", "block_events", "output_bytes"), quote):
            if self.actual[key] + amount > CAPS[key]:
                raise RuntimeError("insufficient declared complete-prediction budget")
        self.add("prediction_attempts", 1)


class Meter:
    def __init__(self, predictors, budget, evidence):
        self.predictors, self.budget, self.evidence = predictors, budget, evidence
        self.handles, self.pending, self.current = [], {}, None
        for kind, predictor in predictors.items():
            for name, module in predictor.model.named_modules():
                if isinstance(module, torch.nn.Linear):
                    self._linear(kind + "." + name, module)
            if predictor.head is not None:
                for name, module in predictor.head.named_modules():
                    if isinstance(module, torch.nn.Linear):
                        self._linear(kind + ".context_head." + name, module)
                self.handles.append(predictor.head.register_forward_hook(
                    self._simple(kind + ".context_head", "head_completed")))
            for index, block in enumerate(predictor.model.stem.blocks):
                self._block(kind + ".block." + str(index), block)
            self.handles.append(predictor.model.decoder.register_forward_hook(
                self._decoder(kind + ".decoder")))

    def _row(self, name):
        if self.current is None:
            raise RuntimeError("neural call outside an admitted prediction")
        return self.current["modules"].setdefault(name, dict(
            entered=0, completed=0, dense_macs=0, block_events=0, output_bytes=0))

    def _linear(self, name, module):
        def before(layer, args):
            row = self._row(name)
            row["entered"] += 1
            if not args or not isinstance(args[0], torch.Tensor):
                raise ValueError("actual Linear input")
            x = args[0]
            if x.shape[-1] != layer.in_features or x.device.type != "cpu" or x.dtype != torch.float64:
                raise ValueError("actual FP64 Linear shape")
            count = math.prod(x.shape[:-1]) * layer.in_features * layer.out_features
            self.pending.setdefault(name, []).append((tuple(x.shape[:-1]), count))
        def after(layer, args, output):
            row = self._row(name)
            if not self.pending.get(name):
                raise ValueError("Linear completion without entry")
            shape, amount = self.pending[name].pop()
            if not isinstance(output, torch.Tensor) or tuple(output.shape) != shape + (layer.out_features,):
                raise ValueError("actual Linear output shape")
            row["completed"] += 1
            row["dense_macs"] += amount
            self.current["dense_macs"] += amount
            self.budget.add("dense_macs", amount)
        self.handles.extend([module.register_forward_pre_hook(before),
                             module.register_forward_hook(after)])

    def _block(self, name, module):
        def before(layer, args):
            row = self._row(name)
            row["entered"] += 1
            x = args[0]
            if x.ndim != 3 or x.shape[-1] != 32:
                raise ValueError("actual HCSN block input")
            self.pending.setdefault(name, []).append(int(x.shape[0] * x.shape[1]))
        def after(layer, args, output):
            row = self._row(name)
            if not self.pending.get(name):
                raise ValueError("block completion without entry")
            amount = self.pending[name].pop()
            row["completed"] += 1
            row["block_events"] += amount
            self.current["block_events"] += amount
            self.budget.add("block_events", amount)
        self.handles.extend([module.register_forward_pre_hook(before),
                             module.register_forward_hook(after)])

    def _simple(self, name, field):
        def after(module, args, output):
            self._row(name)["completed"] += 1
            self.current[field] += 1
        return after

    def _decoder(self, name):
        def after(module, args, output):
            if not isinstance(output, torch.Tensor) or output.dtype != torch.float64:
                raise ValueError("actual decoder Tensor")
            amount = output.numel() * output.element_size()
            row = self._row(name)
            row["completed"] += 1
            row["output_bytes"] += amount
            self.current["decoder_completed"] += 1
            self.current["output_bytes"] += amount
            self.budget.add("output_bytes", amount)
        return after

    def predict(self, kind, x, lengths, generation, label):
        if self.current is not None or any(self.pending.values()):
            raise RuntimeError("new prediction while an old attempt is incomplete")
        predictor = self.predictors[kind]
        batch = int(x.shape[0])
        if batch != 8:
            raise ValueError("frozen B8 layout")
        quote = tuple(batch * value for value in PER_EXAMPLE[predictor.architecture][kind])
        self.budget.admit(quote)
        self.current = dict(label=label, generation=generation, kind=kind,
            architecture=predictor.architecture, batch=batch, status="STARTED",
            modules={}, dense_macs=0, block_events=0, output_bytes=0,
            head_completed=0, decoder_completed=0, declared_quote=list(quote))
        self.evidence.emit("prediction.begin", dict(label=label, generation=generation,
            kind=kind, architecture=predictor.architecture, declared_quote=list(quote),
            actual_after_admission=dict(self.budget.actual)))
        began = time.monotonic()
        try:
            output = predictor.forward(x, lengths, generation)
            actual = tuple(self.current[key] for key in ("dense_macs", "block_events", "output_bytes"))
            if (actual != quote or any(self.pending.values())
                    or self.current["decoder_completed"] != 1
                    or self.current["head_completed"] != int(predictor.head is not None)):
                raise ValueError("actual complete prediction differs from frozen per-example costs")
            self.budget.add("prediction_completed", 1)
            self.current["status"] = "SUCCEEDED"
            return output
        except BaseException as error:
            self.current.update(status="FAILED", error_type=type(error).__name__,
                error=str(error)[:1024], outstanding_hooks={
                    name: len(rows) for name, rows in self.pending.items() if rows},
                failed_uncompleted_kernel_work_not_inferred_as_zero=True)
            raise
        finally:
            self.current["host_seconds"] = time.monotonic() - began
            self.current["actual_cumulative"] = dict(self.budget.actual)
            failed = self.current["status"] == "FAILED"
            try:
                self.evidence.emit("prediction.finish", self.current, allow_late=True)
            except BaseException as error:
                self.evidence.record_retention_failure("prediction.finish", error)
                if not failed:
                    raise
            finally:
                self.current = None

    def close(self):
        for handle in self.handles:
            handle.remove()
        self.handles.clear()
