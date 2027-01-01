"""Explicit matched176 fork: one official-model call path, eight captures, no replay."""
import hashlib
import json
from pathlib import Path
from kl_io import ROWS, V, D, require, array_sha, save_npz
from kl_metrics import logits_metrics

STAGE_CAPS = {"parent_kl_teacher": 12, "kl_teacher": 12,
              "parent_kl_protect": 32, "kl_protect": 32,
              "parent_kl_new32": 32, "kl_new32": 32,
              "parent_kl_free": 12, "kl_free": 12}


def append_event(path, value, io):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":"))+"\n").encode()
    require(len(raw) <= 16384, "EVENT_LINE_CAP")
    io["event_write_attempted"] = io.get("event_write_attempted",0)+1
    with Path(path).open("ab") as stream:
        written = stream.write(raw)
        io["event_bytes_written"] = io.get("event_bytes_written",0)+written
        require(written == len(raw), "EVENT_SHORT_WRITE")
        stream.flush()
    io["event_write_completed"] = io.get("event_write_completed",0)+1


def parameter_state(model):
    from kl_io import array_record
    return {name: array_record(value.detach().cpu().contiguous().numpy())
            for name,value in model.state_dict().items()}


class NativeEvaluator:
    def __init__(self, model, torch, np, out, position_cap, io):
        require(type(position_cap) is int and 546 <= position_cap <= 6594, "ACTUAL_POSITION_CAP")
        self.model, self.torch, self.np, self.out = model, torch, np, Path(out)
        self.position_cap, self.io = position_cap, io
        self.attempted = self.completed = self.positions = self.invocations = self.validated = 0
        self.stage_counts = {s: {"attempted": 0, "returned": 0, "invocations": 0, "validated": 0}
                             for s in STAGE_CAPS}
        self.pending = {s: [] for s in STAGE_CAPS}
        self.records, self.artifacts, self.hook_values, self.cleanup_errors = [], {}, [], []
        self.flush_attempted, self.flush_errors = set(), {}
        self.head = model.get_output_embeddings()
        def capture(module, args):
            require(module is self.head and len(args) >= 1, "ACTUAL_HOOK_MODULE")
            value = args[0]
            require(value.ndim == 3 and value.shape[0] == 1 and value.shape[2] == D and
                    value.dtype == torch.float32, "ACTUAL_HEAD_INPUT")
            self.hook_values.append(value[0,-1].detach().cpu().contiguous().numpy().copy())
        self.hook = self.head.register_forward_pre_hook(capture)

    def call(self, ids, stage, label, target=None, expected_h=None):
        np, torch = self.np, self.torch
        require(stage in STAGE_CAPS and type(ids) is list and 1 <= len(ids) <= 64 and
                all(type(i) is int and 0 < i < V for i in ids), "NATIVE_INPUT")
        require(type(label) is str and 1 <= len(label) <= 64, "NATIVE_LABEL")
        require(self.attempted < 176 and self.positions+len(ids) <= self.position_cap and
                self.stage_counts[stage]["attempted"] < STAGE_CAPS[stage], "FORWARD_OR_POSITION_OR_STAGE_CAP")
        self.attempted += 1
        self.positions += len(ids)
        self.stage_counts[stage]["attempted"] += 1
        record = {"call_id": self.attempted, "stage": stage, "label": label, "input_ids": list(ids),
                  "input_length": len(ids), "returned": False, "invocation_attempted": False,
                  "validated": False, "expected_hidden_compared": expected_h is not None}
        self.records.append(record)
        self.hook_values = []
        try:
            append_event(self.out/"FORWARD_EVENTS.jsonl", {**record, "event": "started"}, self.io)
            x = torch.tensor([ids], dtype=torch.long, device="cpu")
            with torch.inference_mode():
                mask = torch.ones_like(x)
                positions = torch.arange(len(ids), device="cpu").unsqueeze(0)
                self.invocations += 1
                self.stage_counts[stage]["invocations"] += 1
                record["invocation_attempted"] = True
                output = self.model(input_ids=x, attention_mask=mask, position_ids=positions,
                                    use_cache=False, return_dict=True)
            self.completed += 1
            self.stage_counts[stage]["returned"] += 1
            record["returned"] = True
            require(len(self.hook_values) == 1 and output.logits.dtype == torch.float32 and
                    tuple(output.logits.shape) == (1, len(ids), V), "NATIVE_OUTPUT_OR_HOOK")
            record["nonnull_cache_fields"] = {k:getattr(output,k,None) is not None
                                              for k in ("past_key_values","cache")}
            require(not any(record["nonnull_cache_fields"].values()), "UNEXPECTED_CACHE")
            hidden = self.hook_values[0]
            logits = output.logits[0,-1].detach().cpu().contiguous().numpy().copy()
            self.pending[stage].append((record["call_id"], hidden, logits))
            record.update(hidden_sha256=array_sha(hidden), logits_sha256=array_sha(logits),
                          finite=bool(np.isfinite(hidden).all() and np.isfinite(logits).all()))
            require(record["finite"], "NONFINITE_NATIVE_OUTPUT")
            if expected_h is not None:
                require(expected_h.dtype == np.float32 and expected_h.shape == (D,), "EXPECTED_HIDDEN_FORMAT")
                record["hidden_bitwise_equal"] = bool(np.array_equal(hidden.view(np.uint32), expected_h.view(np.uint32)))
                require(record["hidden_bitwise_equal"], "CACHED_OR_NEW_PARENT_HIDDEN_CHANGED")
            if target is not None:
                record["metrics"] = logits_metrics(logits, target)
            record["validated"] = True
            self.validated += 1
            self.stage_counts[stage]["validated"] += 1
            append_event(self.out/"FORWARD_EVENTS.jsonl", {**record,"event":"returned"}, self.io)
            return {"call_id": record["call_id"], "hidden": hidden, "logits": logits, "record": record}
        except Exception as error:
            raw = str(error).encode("utf-8","backslashreplace")
            record["failure"] = {"type":type(error).__name__, "message_prefix":raw[:2048].decode("utf-8","replace"),
                                 "message_bytes":len(raw), "message_sha256":hashlib.sha256(raw).hexdigest(),
                                 "truncated":len(raw)>2048}
            try:
                append_event(self.out/"FORWARD_EVENTS.jsonl", {**record,"event":"failed"}, self.io)
            except Exception as event_error:
                record["failure_event_write_error"] = type(event_error).__name__
            raise

    def flush(self, stage):
        if stage in self.artifacts or not self.pending[stage]:
            return
        require(stage not in self.flush_attempted, "NO_CAPTURE_WRITE_RETRY")
        self.flush_attempted.add(stage)
        rows, np = self.pending[stage], self.np
        arrays = {"call_ids": np.array([r[0] for r in rows], dtype=np.int64),
                  "hidden": np.stack([r[1] for r in rows]), "logits": np.stack([r[2] for r in rows])}
        try:
            self.artifacts[stage] = save_npz(self.out/(stage.upper()+".npz"), arrays, self.io, "stage")
        except Exception as error:
            self.flush_errors[stage] = {"type":type(error).__name__, "message":str(error)}
            raise

    def counts(self):
        return {"attempted":self.attempted, "model_invocations":self.invocations,
                "returned_before_validation":self.completed, "validated":self.validated,
                "processed_token_positions":self.positions, "position_cap":self.position_cap,
                "by_stage":self.stage_counts}

    def close(self):
        try:
            self.hook.remove()
        except Exception as error:
            self.cleanup_errors.append({"phase":"hook_remove","type":type(error).__name__,"message":str(error)})
        for stage in STAGE_CAPS:
            if stage in self.flush_errors:
                self.cleanup_errors.append({"phase":"previous_flush_"+stage, **self.flush_errors[stage]})
                continue
            try:
                self.flush(stage)
            except Exception as error:
                self.cleanup_errors.append({"phase":"flush_"+stage,"type":type(error).__name__,"message":str(error)})
        if self.cleanup_errors:
            raise ValueError("NATIVE_CAPTURE_CLEANUP_FAILED")


def greedy_decode(predict, prompt, target, eos):
    require(type(prompt) is list and prompt and type(target) is list and len(target) == 3 and
            target[-1] == eos and eos not in prompt+target[:-1], "GREEDY_EOS_CONTRACT")
    prefix, generated, steps = list(prompt), [], []
    for step, wanted in enumerate(target):
        output = predict(list(prefix), step, wanted)
        metrics = output["record"]["metrics"]
        token = metrics["argmax"]
        steps.append({"step":step, "call_id":output["call_id"], "input_length":len(prefix),
                      "matched_target_prefix_before_step":generated == target[:step], **metrics})
        generated.append(token)
        prefix.append(token)
        if token == eos:
            break
    return {"generated_ids":generated, "target_ids":target, "steps":steps, "forward_calls":len(steps),
            "stopped_on_eos":bool(generated and generated[-1] == eos),
            "exact_sequence_including_eos":generated == target,
            "generation_cap":3, "other_early_stop_conditions_used":False}

