"""Original observed-payload arguments; no media decoder or target access."""


def processor_arguments(mode, raw, codec, np, Image, VideoMetadata):
    valid, values, _ = codec.decode(mode, raw)
    codec.need(valid, "Canonical observed payload")
    if mode == 0:
        return {"text": [raw.decode("utf8", "strict")]}
    if mode == 1:
        return {"images": [Image.frombytes("RGB", (32, 32), bytes(values))],
                "images_kwargs": {"max_soft_tokens": 70}}
    if mode == 2:
        array = np.asarray(values, dtype=np.int16).astype(np.float32) / 32768
        return {"audio": [array], "sampling_rate": 16000}
    if mode == 3:
        array = np.asarray(values, dtype=np.uint8).reshape(4, 32, 32, 3)
        meta = VideoMetadata(total_num_frames=4, fps=4.0, width=32, height=32, duration=1.0,
                             video_backend="canonical-dib-codec-v1", frames_indices=[0, 1, 2, 3])
        return {"videos": [array], "videos_kwargs": {"video_metadata": [meta],
                "do_sample_frames": False, "max_soft_tokens": 70, "add_timestamps": False},
                "return_metadata": True}
    raise ValueError("Explicit TIAV mode required")
