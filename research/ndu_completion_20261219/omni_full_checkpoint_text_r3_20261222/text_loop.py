"""SOURCE ONLY. Fixed real text requests on one fully verified resident checkpoint."""
import math
from pathlib import Path
import resource
import time
from checkpoint_http import SHARDS

PROMPT = ("<|im_start|>user\nWrite one short sentence about a quiet park."
          "<|im_end|>\n<|im_start|>assistant\n")
REQUEST_STEPS = (32, 8, 8, 32)
NEW_TOKENS, MASK, SEED = 32, 151666, 20261220
LINEARS_PER_FORWARD, LINEAR_ROW_BYTES, REQUEST_OTHER_BYTES = 197, 320, 262144


def require(ok, code):
    if not ok:
        raise ValueError(code)


def resources(torch):
    values = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        parts = line.split()
        if parts and parts[0] in ("VmRSS:", "VmHWM:"):
            values[parts[0][:-1] + "_bytes"] = int(parts[1]) * 1024
    values.update(cuda_allocated=torch.cuda.memory_allocated(0),
                  cuda_reserved=torch.cuda.memory_reserved(0),
                  cuda_peak_allocated=torch.cuda.max_memory_allocated(0),
                  cuda_peak_reserved=torch.cuda.max_memory_reserved(0),
                  ru_maxrss_process_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    require(all(values.get(name, 1 << 63) <= 8 << 30 for name in
                ("VmRSS_bytes", "VmHWM_bytes", "ru_maxrss_process_bytes")), "cpu_rss_and_peak_budget")
    require(values["cuda_peak_reserved"] <= 13 << 30, "cuda_reserved_budget")
    return values


def rng_state(torch):
    return {"cpu_hex": bytes(torch.get_rng_state().tolist()).hex(),
            "cuda0_hex": bytes(torch.cuda.get_rng_state(0).cpu().tolist()).hex()}


class ObservedForward:
    """Observes the original method; no alternate sampler, branch or extra forward."""
    def __init__(self, model, torch, installer, steps, deadline):
        self.model, self.torch, self.installer = model, torch, installer
        self.steps, self.deadline = steps, deadline
        self.forwards, self.linear, self.events, self.handles = [], [], [], []
        self.original = model.forward_dream

    def enter(self):
        torch = self.torch
        for name, module in self.model.named_modules():
            if isinstance(module, torch.nn.Linear):
                def hook(layer, args, output, layer_name=name):
                    value = args[0]
                    shape = list(value.shape)
                    require(layer_name.isascii() and len(layer_name) <= 96 and
                            type(layer).__name__.isascii() and len(type(layer).__name__) <= 32 and
                            len(self.linear) < self.steps * LINEARS_PER_FORWARD,
                            "bounded_actual_linear_inventory")
                    require(shape and shape[-1] == layer.in_features, "actual_linear_input")
                    require(list(output.shape) == shape[:-1] + [layer.out_features], "actual_linear_output")
                    macs = math.prod(shape[:-1]) * layer.in_features * layer.out_features
                    require(len(shape) == 3 and shape[0] == 1 and 32 < shape[1] <= 160 and
                            0 < shape[2] <= 176264 and 0 < layer.out_features <= 176264 and
                            macs < 10**13, "bounded_linear_record_extent")
                    self.linear.append({"name": layer_name, "class": type(layer).__name__,
                        "input_shape": shape, "output_shape": list(output.shape), "macs": macs})
                self.handles.append(module.register_forward_hook(hook))
        require(self.handles, "actual_linear_observers_present")
        self.model.forward_dream = self.call
        return self

    def call(self, *args, **kwargs):
        torch = self.torch
        require(self.installer.ready, "ready_before_forward_dream")
        require(len(self.forwards) < self.steps, "predeclared_forward_cap")
        require(time.monotonic() < self.deadline, "generation_deadline")
        value = kwargs.get("inputs_embeds")
        require(value is not None and value.ndim == 3 and list(value.shape[:1]) == [1]
                and 32 < value.shape[1] <= 160 and value.shape[2] == 3584,
                "batch_one_full_canvas_extent")
        item = {"index": len(self.forwards), "inputs_embeds_shape": list(value.shape),
                "linear_begin": len(self.linear), "completed": False}
        self.forwards.append(item)
        begin, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        begin.record()
        started = time.perf_counter()
        result = self.original(*args, **kwargs)
        item["host_dispatch_seconds"] = time.perf_counter() - started
        end.record()
        self.events.append((item, begin, end))
        logits = result.logits
        require(list(logits.shape) == [1, value.shape[1], 176264], "real_model_logits_shape")
        require(torch.isfinite(logits).all().item(), "real_model_logits_finite")
        require(len(self.linear) - item["linear_begin"] == LINEARS_PER_FORWARD,
                "fixed_decoder_and_lm_head_call_inventory")
        item.update(completed=True, logits_shape=list(logits.shape), linear_end=len(self.linear))
        item["resource_observation"] = resources(torch)
        require(time.monotonic() < self.deadline, "generation_deadline")
        return result

    def close(self):
        self.model.forward_dream = self.original
        for handle in self.handles:
            handle.remove()
        self.handles.clear()

    def finish_timing(self):
        self.torch.cuda.synchronize()
        for item, begin, end in self.events:
            item["cuda_forward_event_ms"] = begin.elapsed_time(end)


def one_request(model, tokenizer, torch, installer, index, steps, deadline, record):
    started, cpu_started = time.perf_counter(), time.process_time()
    observer = ObservedForward(model, torch, installer, steps, deadline)
    report = {"request_id": index, "steps": steps, "passed": False,
              "input_text": PROMPT, "new_slots": NEW_TOKENS, "seed": SEED,
              "linear_calls": observer.linear, "forwards": observer.forwards,
              "linear_mac_scope": "actual nn.Linear including Linear4bit; excludes attention/norm/softmax/quantization",
              "timing_scope": "instrumented complete request; CUDA events only enclose original forward_dream"}
    try:
        require(installer.ready and time.monotonic() < deadline, "ready_request_admission")
        torch.manual_seed(SEED)
        torch.cuda.manual_seed_all(SEED)
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats(0)
        report["rng_before"] = rng_state(torch)
        ids = tokenizer.encode(PROMPT, add_special_tokens=False)
        require(0 < len(ids) <= 128 and MASK not in ids, "fixed_prompt_extent")
        require(all(type(n) is int and 0 <= n < 176264 for n in ids), "fixed_prompt_ids")
        report["input_ids"] = ids
        input_ids = torch.tensor([ids], dtype=torch.long, device="cuda:0")
        report["resources_before"] = resources(torch)
        observer.enter()
        generation_started = time.perf_counter()
        with torch.inference_mode():
            output = model.generate(input_ids=input_ids, audios=None, audio_indices=None,
                max_new_tokens=NEW_TOKENS, steps=steps, temperature=0.0, top_p=None,
                top_k=None, alg="entropy", alg_temp=0.0, output_history=True,
                device="cuda:0", block_size=NEW_TOKENS, step_ratio=None,
                add_boa_token=False, cfg=0.0, max_position_penalty=1.0, repeat_penalty=1.0)
        observer.finish_timing()
        report["generation_seconds"] = time.perf_counter() - generation_started
        require(isinstance(output, tuple) and len(output) == 2, "original_sampler_tuple")
        canvas, history = output
        require(list(canvas.shape) == [1, len(ids) + NEW_TOKENS], "returned_canvas_extent")
        require(isinstance(history, list) and len(history) == len(observer.forwards), "complete_original_history")
        raw = canvas[0].detach().cpu().tolist()
        generated = raw[-NEW_TOKENS:]
        report.update(canvas=raw, generated_token_ids=generated,
            history=[value[0].detach().cpu().tolist() for value in history],
            generated_token_strings=tokenizer.convert_ids_to_tokens(generated),
            decoded_text=tokenizer.decode(generated, skip_special_tokens=True),
            decoded_with_special_tokens=tokenizer.decode(generated, skip_special_tokens=False),
            eos_positions=[i for i, value in enumerate(generated) if value == tokenizer.eos_token_id],
            remaining_masks=generated.count(MASK))
        report["complete"] = report["remaining_masks"] == 0 and bool(report["decoded_text"].strip())
        report["rng_after"] = rng_state(torch)
        report["resources_after"] = resources(torch)
        require(len(observer.forwards) > 0 and observer.linear, "actual_model_execution_required")
        require(time.monotonic() < deadline, "generation_deadline")
        report["passed"] = report["complete"]
    except BaseException as exc:
        report["failure_type"] = type(exc).__name__
        report["failure_message"] = str(exc)
        raise
    finally:
        observer.close()
        report["linear_macs"] = sum(item["macs"] for item in observer.linear)
        report["request_seconds"] = time.perf_counter() - started
        report["request_cpu_seconds"] = time.process_time() - cpu_started
        report["artifact_disk_io_outside_request_window"] = True
        record({"event": "real_text_request", "result": report})
    require(report["passed"], "incomplete_text_payload_preserved")
    return report


def run_text_loop(model, tokenizer, torch, installer, deadline, record):
    commit = getattr(model, "ndu_stream_loading_report", None)
    require(installer.model is model and installer.ready and isinstance(commit, dict)
            and commit["all_shards_verified"]
            and commit["tensor_keys"] == 1260 and commit["audio_keys"] == 921
            and commit["original_shard_bytes"] == 16075690238
            and commit["shards"] == [{"name": n, "bytes": size, "sha256": sha}
                                     for n, size, sha in SHARDS],
            "full_checkpoint_commit_before_generation")
    require(not model.training and all(not p.requires_grad for p in model.parameters()), "frozen_eval_model")
    require(callable(getattr(record, "reserve_text_budget", None)), "bounded_text_journal_required")
    record.reserve_text_budget(sum(REQUEST_STEPS) * LINEARS_PER_FORWARD * LINEAR_ROW_BYTES +
                               len(REQUEST_STEPS) * REQUEST_OTHER_BYTES)
    record({"event": "generating_started", "cold_resident_resources": resources(torch)})
    results = []
    for index, steps in enumerate(REQUEST_STEPS):
        results.append(one_request(model, tokenizer, torch, installer, index, steps, deadline, record))
    require(sum(len(r["forwards"]) for r in results) <= 80, "whole_loop_forward_cap")
    comparisons = []
    for left, right in ((0, 3), (1, 2), (0, 1), (3, 2)):
        a, b = results[left], results[right]
        comparisons.append({"left": left, "right": right,
            "tokens_equal": a["generated_token_ids"] == b["generated_token_ids"],
            "left_seconds": a["request_seconds"], "right_seconds": b["request_seconds"],
            "left_linear_macs": a["linear_macs"], "right_linear_macs": b["linear_macs"]})
    summary = {"passed": True, "actual_requests": len(results),
               "actual_backbone_forwards": sum(len(r["forwards"]) for r in results),
               "comparisons": comparisons, "training_updates": 0,
               "quality_or_ndu_improvement_claimed": False, "four_modality_completion_claimed": False}
    record({"event": "real_text_loop_finished", **summary})
    return summary
