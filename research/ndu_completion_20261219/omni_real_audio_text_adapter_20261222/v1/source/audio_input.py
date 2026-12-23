"""SOURCE ONLY: one frozen public PCM sample into the original continuous-audio API."""
import hashlib
import io
from pathlib import Path
import sys
import time
import wave

WAV_BYTES = 48078
WAV_SHA256 = "504c3f2eeb5d25fc7a846aefd7f33b093d3aaf4a5f8dbcd01ee75bd8fe44860f"
PCM_SHA256 = "ac8fa95aa43cd70d947a7f7acdf729e85b5074abb8b88800ff35574b3d47eeea"
TAGS = ("<|audio|>", "<|begin_of_audio|>", "<|context_of_audio|>", "<|end_of_audio|>")
PROMPT = ("<|im_start|>system\nPlease response the input audio.<|im_end|>\n"
          "<|im_start|>user\n\n<|audio|><|im_end|>\n<|im_start|>assistant\n")


def need(ok, code):
    if not ok:
        raise ValueError(code)


def tensor_sha256(value):
    data = value.detach().contiguous().cpu().numpy().tobytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def prepare(path, model, tokenizer, torch, torchaudio, extract_fbank, deadline, report):
    started, cpu_started = time.monotonic_ns(), time.process_time_ns()
    report.update(pcm_decode_attempts=0, resample_attempts=0, frontend_attempts=0,
                  original_pcm_frame_range=[0, 24000], source_rate=24000, model_rate=16000)
    need(not torch.is_grad_enabled() and sys.byteorder == "little", "inference_little_endian_pcm")
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == WAV_BYTES,
         "one_original_regular_wav")
    before = path.stat()
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == WAV_SHA256, "original_official_wav_sha256")
    with wave.open(io.BytesIO(raw), "rb") as wav:
        header = (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(),
                  wav.getnframes(), wav.getcomptype())
        need(header == (1, 2, 24000, 24000, "NONE"), "fixed_mono_one_second_pcm")
        pcm = wav.readframes(24000)
        need(len(pcm) == 48000 and wav.readframes(1) == b"" and
             hashlib.sha256(pcm).hexdigest() == PCM_SHA256, "exact_fixed_pcm_segment")
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         "wav_unchanged_during_read")
    report.update(wav_sha256=WAV_SHA256, pcm_sha256=PCM_SHA256, wav_header=list(header))
    need(time.monotonic() < deadline, "audio_preprocessing_deadline")
    report["pcm_decode_attempts"] += 1
    waveform = torch.frombuffer(bytearray(pcm), dtype=torch.int16).to(torch.float32).div_(32768.0)
    need(list(waveform.shape) == [24000] and torch.isfinite(waveform).all().item(),
         "finite_actual_pcm_decode")
    report["normalized_pcm_f32"] = tensor_sha256(waveform)
    resampler = torchaudio.transforms.Resample(orig_freq=24000, new_freq=16000)
    resample_started, resample_cpu = time.monotonic_ns(), time.process_time_ns()
    report["resample_attempts"] += 1
    signal = resampler(waveform.unsqueeze(0))[0]
    report.update(resample_wall_ns=time.monotonic_ns() - resample_started,
                  resample_cpu_ns=time.process_time_ns() - resample_cpu,
                  resample_kernel_shape=list(resampler.kernel.shape),
                  resample_method="official torchaudio.transforms.Resample defaults",
                  resample_linear_macs=None)
    need(list(signal.shape) == [16000] and torch.isfinite(signal).all().item(),
         "finite_16khz_real_signal")
    report["resampled_f32"] = tensor_sha256(signal)
    frontend = model.model.audio_model.kwargs["frontend"]
    need(type(frontend).__name__ == "WavFrontend" and
         type(frontend).__module__ == "funasr.frontends.wav_frontend" and frontend.fs == 16000,
         "existing_verified_sensevoice_frontend")
    report["frontend_attempts"] += 1
    feature_started, feature_cpu = time.monotonic_ns(), time.process_time_ns()
    features, lengths = extract_fbank(signal, data_type="sound", frontend=frontend)
    report.update(frontend_wall_ns=time.monotonic_ns() - feature_started,
                  frontend_cpu_ns=time.process_time_ns() - feature_cpu)
    need(features.ndim == 3 and features.shape[0] == 1 and features.shape[2] == 560 and
         1 <= features.shape[1] <= 32 and list(lengths.shape) == [1] and
         int(lengths[0]) == features.shape[1] and torch.isfinite(features).all().item(),
         "actual_bounded_fbank_560")
    audio = features[0]
    token_count = int(audio.shape[0]) + 4
    special = [tokenizer.encode(tag, add_special_tokens=False) for tag in TAGS]
    need(all(len(ids) == 1 and type(ids[0]) is int and
             tokenizer.convert_ids_to_tokens(ids[0]) == tag for ids, tag in zip(special, TAGS)),
         "original_audio_tag_roundtrip")
    tag, begin, context, end = [ids[0] for ids in special]
    need(len({tag, begin, context, end}) == 4, "distinct_audio_tags")
    ids = tokenizer.encode(PROMPT, add_special_tokens=False)
    need(ids.count(tag) == 1 and 151666 not in ids, "one_audio_hole_no_mask")
    position = ids.index(tag)
    ids = ids[:position] + [begin] + [context] * token_count + [end] + ids[position + 1:]
    need(0 < len(ids) <= 128 and all(type(i) is int and 0 <= i < 176264 for i in ids),
         "fixed_audio_prompt_extent")
    indices = torch.stack((torch.zeros((1, token_count), dtype=torch.int64),
        torch.arange(position + 1, position + 1 + token_count, dtype=torch.int64).unsqueeze(0)))
    need(list(indices.shape) == [2, 1, token_count], "original_contiguous_audio_indices")
    report.update(input_ids=ids, audio_indices=indices.tolist(), feature_shape=list(audio.shape),
                  feature_lengths=lengths.tolist(), fbank_f32=tensor_sha256(audio),
                  context_tokens=token_count, prompt=PROMPT,
                  preprocessing_wall_ns=time.monotonic_ns() - started,
                  preprocessing_cpu_ns=time.process_time_ns() - cpu_started)
    need(time.monotonic() < deadline, "audio_preprocessing_return_deadline")
    return torch.tensor([ids], dtype=torch.long, device="cuda:0"), [audio], [indices]
