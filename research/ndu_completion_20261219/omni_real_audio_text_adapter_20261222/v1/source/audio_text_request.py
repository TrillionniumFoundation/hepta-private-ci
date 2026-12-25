"""SOURCE ONLY: one real audio-to-text request after the original full checkpoint gate."""
import hashlib
import json
from pathlib import Path
import time
import traceback
from audio_input import prepare, need
from audio_observer import AudioObserver
from checkpoint_http import SHARDS
from text_loop import resources, rng_state

SEED, NEW_TOKENS, MASK = 20261220, 32, 151666
RECORD_CAP, REQUEST_SECONDS = 2 << 20, 60
MEDIA_TAGS = {"<|audio|>", "<|image|>", "<|video|>", "<|begin_of_audio|>", "<|end_of_audio|>",
              "<|context_of_audio|>", "<|begin_of_image|>", "<|end_of_image|>",
              "<|context_of_image|>", "<|begin_of_video|>", "<|end_of_video|>",
              "<|context_of_video|>"}


def write_record(path, report):
    import os
    raw = (json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")) + "\n").encode()
    need(len(raw) <= RECORD_CAP, "bounded_audio_evidence")
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    need(path.read_bytes() == raw, "audio_evidence_readback")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def run_audio_text(model, tokenizer, torch, torchaudio, extract_fbank, installer,
                   sample_path, worker_output, parent_deadline, record):
    commit = getattr(model, "ndu_stream_loading_report", None)
    need(installer.model is model and installer.ready and isinstance(commit, dict) and
         commit["all_shards_verified"] and commit["tensor_keys"] == 1260 and
         commit["audio_keys"] == 921 and commit["original_shard_bytes"] == 16075690238 and
         commit["shards"] == [{"name": name, "bytes": size, "sha256": sha} for name, size, sha in SHARDS],
         "full_original_checkpoint_before_real_audio")
    need(not model.training and all(not p.requires_grad for p in model.parameters()),
         "original_frozen_eval_model")
    started, cpu_started = time.monotonic_ns(), time.process_time_ns()
    deadline = min(parent_deadline, time.monotonic() + REQUEST_SECONDS)
    need(time.monotonic() < deadline, "audio_request_admission_deadline")
    output_dir = Path(worker_output) / "audio_request_v1"
    output_dir.mkdir(exist_ok=False)
    report = {"schema": "hepta.omni.real-audio-text-request.v1", "passed": False,
              "profile": "separate one-audio request; not a replay or extension of old four-text run",
              "model_revision": "2233ee1ae2aa2b63e00466197afdeea0ca9e0901",
              "seed": SEED, "max_new_tokens": NEW_TOKENS, "requested_denoising_steps": 8,
              "actual_generate_attempts": 0, "actual_optimizer_updates": 0,
              "actual_backward_calls": 0, "audio_input_is_continuous_sensevoice": True,
              "audio_output_decoder_called": False, "image_or_video_output_claimed": False,
              "linear_and_conv_macs_exclude_attention_norm_resample_fbank_softmax_and_quantization": True,
              "non_mac_model_and_preprocessing_operations_in_request_wall": True,
              "request_wall_excludes_final_evidence_write": True,
              "input_preparation": {}}
    observer = AudioObserver(model, torch, installer, deadline, report)
    record({"event": "one_audio_request_admitted", "request_seconds": REQUEST_SECONDS,
            "max_backbone_forwards": 8, "max_audio_encoder_calls": 1,
            "max_audio_projection_calls": 1, "max_linear_calls": 1858,
            "max_conv1d_calls": 70, "record_file_cap": RECORD_CAP})
    try:
        report["rng_before_seed"] = rng_state(torch)
        torch.manual_seed(SEED)
        torch.cuda.manual_seed_all(SEED)
        torch.cuda.synchronize()
        report["rng_before_preprocessing"] = rng_state(torch)
        report["resources_before"] = resources(torch)
        with torch.inference_mode():
            observer.enter()
            ids, audios, indices = prepare(sample_path, model, tokenizer, torch, torchaudio,
                extract_fbank, deadline, report["input_preparation"])
            observer.audio_tokens = report["input_preparation"]["context_tokens"]
            need(audios is not None and len(audios) == len(indices) == 1, "one_actual_audio_input")
            report["actual_generate_attempts"] += 1
            generated = model.generate(input_ids=ids, audios=audios, audio_indices=indices,
                max_new_tokens=NEW_TOKENS, steps=8, temperature=0.0, top_p=None, top_k=None,
                alg="entropy", alg_temp=0.0, output_history=True, device="cuda:0",
                block_size=NEW_TOKENS, step_ratio=None, add_boa_token=False, cfg=0.0,
                max_position_penalty=1.0, repeat_penalty=1.0)
            observer.finish()
        need(isinstance(generated, tuple) and len(generated) == 2, "original_sampler_pair")
        canvas, history = generated
        need(list(canvas.shape) == [1, ids.shape[1] + NEW_TOKENS] and
             isinstance(history, list) and len(history) == len(observer.body), "complete_actual_canvas_history")
        tokens = canvas[0, -NEW_TOKENS:].detach().cpu().tolist()
        need(all(type(value) is int and 0 <= value < 176264 for value in tokens), "actual_output_token_domain")
        report.update(canvas=canvas[0].detach().cpu().tolist(), generated_token_ids=tokens)
        strings = tokenizer.convert_ids_to_tokens(tokens)
        need(len(strings) == NEW_TOKENS and all(isinstance(t, str) for t in strings),
             "actual_output_token_strings")
        media = [i for i, token in enumerate(strings) if token in MEDIA_TAGS or
                 token.startswith(("<|audio_", "<|image_", "<|video_"))]
        text = tokenizer.decode(tokens, skip_special_tokens=True)
        report.update(canvas=canvas[0].detach().cpu().tolist(), generated_token_ids=tokens,
                      generated_token_strings=strings, decoded_text=text,
                      decoded_with_special_tokens=tokenizer.decode(tokens, skip_special_tokens=False),
                      history=[x[0].detach().cpu().tolist() for x in history],
                      remaining_masks=tokens.count(MASK), nontext_media_positions=media,
                      eos_positions=[i for i, value in enumerate(tokens) if value == tokenizer.eos_token_id])
        report["rng_after"] = rng_state(torch)
        report["resources_after"] = resources(torch)
        need(not model.training and all(not p.requires_grad for p in model.parameters()),
             "frozen_eval_mode_after_audio")
        need(not media and report["remaining_masks"] == 0 and bool(text.strip()),
             "nonempty_completed_text_payload_without_media_codes")
        need(time.monotonic() < deadline, "audio_request_return_deadline")
        report["passed"] = True
    except BaseException as error:
        report.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        try:
            observer.close()
        except BaseException:
            report["passed"] = False
            report["cleanup_traceback"] = traceback.format_exc()
        report.update(request_wall_ns=time.monotonic_ns() - started,
                      request_cpu_ns=time.process_time_ns() - cpu_started,
                      payload_completion_is_not_asr_accuracy=True)
        evidence_started, evidence_cpu = time.monotonic_ns(), time.process_time_ns()
        identity = write_record(output_dir / "AUDIO_REQUEST.json", report)
        record({"event": "real_audio_text_request_finished", "passed": report["passed"],
                "artifact": "audio_request_v1/AUDIO_REQUEST.json", "identity": identity,
                "actual_generate_attempts": report["actual_generate_attempts"],
                "actual_backbone_forwards": len(observer.body), "call_counts": observer.counts,
                "completed_linear_macs": report["completed_linear_macs"],
                "completed_conv1d_macs": report["completed_conv1d_macs"],
                "evidence_write_wall_ns": time.monotonic_ns() - evidence_started,
                "evidence_write_cpu_ns": time.process_time_ns() - evidence_cpu})
    need(report["passed"], "real_audio_request_failed_evidence_preserved")
    return {"passed": True, "artifact": "audio_request_v1/AUDIO_REQUEST.json", "identity": identity,
            "actual_requests": 1, "actual_backbone_forwards": len(observer.body),
            "audio_encoder_calls": observer.counts["audio_encoder"],
            "audio_projection_calls": observer.counts["audio_projection"],
            "quality_or_ndu_improvement_claimed": False}
