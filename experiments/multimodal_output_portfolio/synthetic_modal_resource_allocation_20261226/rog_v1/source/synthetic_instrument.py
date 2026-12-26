"""Observe only this fixture's real codec/block entrypoints; no physics patch."""
class Observe:
    def __init__(self, meter):
        self.meter = meter
        self.originals = []

    def bind(self, owner, name, label):
        original = getattr(owner, name)
        def wrapped(*args, **kwargs):
            return self.meter.call(label, original, *args, **kwargs)
        self.originals.append((owner, name, original))
        setattr(owner, name, wrapped)

    def __enter__(self):
        import memory_codec as memory
        import neural_media_codecs as codec
        import natural400_media as media
        import video_residual as video
        bindings = (
            (memory, "serialize_integers", "serialize"),
            (memory, "admit", "memory_admit"),
            (memory, "assert_visible", "assert_visible"),
            (memory, "reward_corruption_check", "target_corruption_check"),
            (codec, "decode", "decode"),
            (codec, "quality", "modality_quality"),
            (codec, "joint_quality", "joint_quality"),
            (media, "admit_packet", "input_packet"),
            (media, "compose", "compose"),
            (media, "exact_reward", "exact_reward"),
            (video, "geometry", "video_geometry"),
            (video, "repair_block", "video_block"),
            (video, "validate_completed", "video_completed"),
            (video, "verify_hard_video", "video_hard"),
        )
        for row in bindings:
            self.bind(*row)
        return self

    def __exit__(self, kind, value, traceback):
        for owner, name, original in reversed(self.originals):
            setattr(owner, name, original)
        return False
