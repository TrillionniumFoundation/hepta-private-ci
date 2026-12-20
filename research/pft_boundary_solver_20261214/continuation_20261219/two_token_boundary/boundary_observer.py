"""Canonical no-cache F32 observations and full-state checks around head edits."""
import hashlib
import time

import numpy as np

from boundary_math import require


class Observer:
    def __init__(self, model, protocol, writer):
        self.model, self.protocol, self.writer = model, protocol, writer
        self.counts = {"calls_started": 0, "calls_completed": 0, "prompts_started": 0,
                       "prompts_completed": 0, "input_token_visits_started": 0,
                       "input_token_visits_completed": 0, "model_invocations_started": 0,
                       "model_invocations_returned": 0, "stages": []}

    def observe(self, contexts, stage):
        import torch
        x = np.asarray(contexts)
        require(x.dtype == np.dtype("int64") and x.ndim == 2 and x.shape[0] in {1, 16}
                and x.shape[1] in {128, 129} and np.all((x >= 0) & (x < 50304)),
                "registered prompt/panel token schema required")
        require(self.counts["calls_started"] < self.protocol["maximum_normal_forwards"],
                "ordinary forward budget exhausted")
        record = {"stage": stage, "shape": list(x.shape), "started": True, "completed": False,
                  "model_invocation_started": False, "model_invocation_returned": False,
                  "input_raw_bytes_sha256": hashlib.sha256(x.tobytes()).hexdigest()}
        self.counts["stages"].append(record)
        self.counts["calls_started"] += 1
        self.counts["prompts_started"] += len(x)
        self.counts["input_token_visits_started"] += x.size
        self.writer.json("FORWARD_%02d_STARTED.json" % self.counts["calls_started"],
                         {"record": record, "totals": self.counts})
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            tokens = torch.from_numpy(x.copy())
            positions = torch.arange(x.shape[1], dtype=torch.long)
            arguments = {"input_ids": tokens, "attention_mask": torch.ones_like(tokens),
                "position_ids": positions.unsqueeze(0), "cache_position": positions,
                "past_key_values": None, "use_cache": False, "output_hidden_states": True,
                "logits_to_keep": 1, "return_dict": True}
            with torch.inference_mode():
                record["model_invocation_started"] = True
                self.counts["model_invocations_started"] += 1
                output = self.model(**arguments)
                record["model_invocation_returned"] = True
                self.counts["model_invocations_returned"] += 1
                hidden = output.hidden_states[-1][:, -1, :].detach().cpu().contiguous().numpy().copy()
                logits = output.logits[:, -1, :].detach().cpu().contiguous().numpy().copy()
            require(hidden.dtype == logits.dtype == np.dtype("float32") and
                    hidden.shape == (len(x), 128) and logits.shape == (len(x), 50304) and
                    np.isfinite(hidden).all() and np.isfinite(logits).all(), "finite canonical F32 outputs required")
            record["completed"] = True
            self.counts["calls_completed"] += 1
            self.counts["prompts_completed"] += len(x)
            self.counts["input_token_visits_completed"] += x.size
            return {"hidden": hidden, "logits": logits, "contexts": x.copy()}
        finally:
            record.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
            self.writer.json("FORWARD_%02d_FINISHED.json" % self.counts["calls_started"],
                             {"record": record, "totals": self.counts})


class CandidateGuard:
    def __init__(self, identity):
        self.identity = identity
        self.records = []

    def check(self, classes, expected_rows, stage):
        from parameter_identity import numpy_words
        wall, cpu = time.perf_counter(), time.process_time()
        identity, words = self.identity, 0
        actual_parameters = dict(identity.model.named_parameters())
        actual_buffers = dict(identity.model.named_buffers())
        for kind, actual, original in (("parameter", actual_parameters, identity.parameters),
                                      ("buffer", actual_buffers, identity.buffers)):
            require(list(actual) == list(original), "candidate tensor names/order differ")
            for name, tensor in actual.items():
                require(tensor is original[name], "candidate tensor object replaced")
                value, saved = numpy_words(tensor), identity.saved[kind][name]
                require(value.shape == saved.shape and value.dtype == saved.dtype, "candidate tensor schema changed")
                if kind == "parameter" and name == "embed_out.weight":
                    require(value[classes].tobytes() == expected_rows.tobytes(), "candidate head rows differ")
                    mask = np.ones(len(value), dtype=bool)
                    mask[classes] = False
                    require(value[mask].tobytes() == saved[mask].tobytes(), "untouched head row changed")
                else:
                    require(value.tobytes() == saved.tobytes(), "immutable candidate tensor changed: " + name)
                words += value.nbytes
        require(all(p.requires_grad == identity.flags[name] and p.grad is None
                    for name, p in identity.parameters.items()), "candidate gradient flags/slots changed")
        require(all(module.training == mode for module, mode in identity.modes), "candidate training mode changed")
        record = {"stage": stage, "verified": True, "checked_tensor_bytes": words,
                  "full_parameter_buffer_sha256": identity.state_sha(),
                  "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu}
        self.records.append(record)
        return record
