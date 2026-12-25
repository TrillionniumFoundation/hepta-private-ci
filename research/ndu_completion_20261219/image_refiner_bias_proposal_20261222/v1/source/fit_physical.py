"""Actual batch-one training logits; teacher targets never enter model operators."""
import time
import traceback
import numpy as np
import torch
from forward_ledger import Ledger, need, finite, raw
from row_ops import draft_row

FIT_MACS = 5792 + 10 * 4928
FIT_LAYERS = ("encoder.0", "encoder.2", "text_head", "image_head") + (
             "image_refiner.0", "image_refiner.2") * 10


class FitLedger(Ledger):
    def __init__(self, model, checkpoint, tag):
        super().__init__(model, checkpoint, 680992, tag)
        self.limit = FIT_MACS

    def call(self, kind, name, *args):
        need(kind == "generator" and len(self.calls) < len(FIT_LAYERS)
             and name == FIT_LAYERS[len(self.calls)], "fit_exact_linear_order")
        return super().call(kind, name, *args)


def attempt(model, inputs, target, index, accumulator, checkpoint, record):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    record.update(input_index=index, complete=False, contexts=[], role="offline_target_fit")
    ledger, primary, result, finished_row = None, None, None, False
    try:
        checkpoint()
        record["teacher"] = accumulator.start_row(index, target)
        result = np.full((10, 64), np.nan, dtype=np.float64)
        ledger = FitLedger(model, checkpoint, dict(phase="fit", input_index=index))
        ledger.install()
        with torch.inference_mode():
            initial = draft_row(model, inputs, ledger)
            for token in range(10):
                checkpoint()
                context = model.context(initial.h, torch.tensor([[token]], dtype=torch.int64), initial.image)
                finite(context, "fit_context")
                need(tuple(context.shape) == (1, 1, 90), "fit_context_shape")
                logits = initial.image_logits + model.mlp("image_refiner", context)
                finite(logits, "fit_logits")
                need(tuple(logits.shape) == (1, 1, 64), "fit_logits_shape")
                values = tuple(float(v) for v in logits.reshape(-1))
                event = dict(token=token, returned_logit_f64_le_hex=raw(logits).hex(),
                             accumulated=False)
                record["contexts"].append(event)
                accumulator.add_context(token, values)
                event["accumulated"] = True
                result[token] = logits.detach().numpy().reshape(64)
        accumulator.end_row()
        finished_row = True
        report = ledger.report()
        need(len(report["calls"]) == 24 and all(c["returned"] for c in report["calls"])
             and report["attempted_macs"] == report["returned_macs"] == FIT_MACS
             and report["generator_macs"] == FIT_MACS and report["actor_macs"] == 0,
             "actual_fit_linear_plan")
        checkpoint()
    except BaseException as error:
        primary = error
        record["failure"] = dict(type=type(error).__name__, message=str(error),
                                 traceback=traceback.format_exc())
    finally:
        if ledger is not None:
            try:
                ledger.restore()
            except BaseException as error:
                record["observer_restore_failure"] = dict(type=type(error).__name__, message=str(error))
                if primary is None:
                    primary = error
            record["dense"] = ledger.report()
        record.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu,
                      fit_work=dict(accumulator.work), complete=primary is None and finished_row
                      and ledger is not None and ledger.restore_observed is True)
    if primary is not None:
        raise primary
    need(record["complete"] and np.isfinite(result).all(), "fit_attempt_complete")
    return result
