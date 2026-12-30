"""Tests and optional deterministic perturbation study on a development JSONL."""
from collections import Counter
from dataclasses import replace
from io import BytesIO
import json
import sys
import unittest
import wave

import numpy as np
from PIL import Image, ImageSequence

import effector as ef


def _jpeg(raw, quality):
    out = BytesIO()
    with Image.open(BytesIO(raw)) as im:
        im.save(out, "JPEG", quality=quality)
    return out.getvalue()


def _sound(raw, rng=None):
    with wave.open(BytesIO(raw), "rb") as src:
        pcm = np.frombuffer(src.readframes(src.getnframes()), dtype="<i2")
        params = src.getparams()
    samples = np.zeros_like(pcm)
    if rng is not None:
        samples = np.clip(.50 * pcm + rng.normal(0., 750., pcm.size), -32768, 32767).astype("<i2")
    out = BytesIO()
    with wave.open(out, "wb") as sink:
        sink.setparams(params)
        sink.writeframes(samples.tobytes())
    return out.getvalue()


def _motion(raw, order=(0, 1, 2), duration=160):
    with Image.open(BytesIO(raw)) as movie:
        frames = [frame.convert("RGB").point(lambda x: .87*x + 5)
                  for frame in ImageSequence.Iterator(movie)]
    out = BytesIO()
    frames[order[0]].save(out, "GIF", save_all=True, append_images=[frames[j] for j in order[1:]],
                          duration=duration, optimize=False, disposal=2)
    return out.getvalue()


def perturb(cue, rng):
    return ef.Cue(cue.text.replace(" ", "\n  "), _jpeg(cue.png, 85),
                  _sound(cue.wav, rng), _motion(cue.gif))


class TestEffector(unittest.TestCase):
    def test_roles_edges_and_noise(self):
        rng = np.random.default_rng(40)
        for role in ef.ROLES:
            for x, y in ((0, 50), (164, 359)):
                with self.subTest(role=role, x=x, y=y):
                    event = ef.Event(role, x, y)
                    cue = ef.render(event)
                    self.assertEqual(ef.verify(cue), event)
                    self.assertEqual(ef.verify(perturb(cue, rng)), event)

    def test_reject_malformed_events(self):
        valid = ["point", 91, 260, 317, 6]
        self.assertEqual(ef.emit({"steps": []}), [])
        for steps in (None, [valid]*17, [["write"]], [["missing", *valid[1:]]],
                      [["vision", True, 51, 21, 1]], [["mark", 165, 51, 21, 8]],
                      [["mark", 131, 49, 12, 4]], [["point", 131, 360, 12, 4]],
                      [["focus", 51, 110, 99, 0]], [["traverse", 51, 110, 99, 65]]):
            with self.assertRaises(ValueError):
                ef.emit({"steps": steps})

    def test_independent_of_context(self):
        steps = [["mark", 23, 112, 120, 3], ["point", 35, 190, 950, 5]]
        self.assertEqual(ef.emit(dict(steps=steps)), ef.emit(dict(steps=steps, ok=False,
                         raw=-1, text="unrelated input", task="irrelevant", touch=True)))
        self.assertEqual([ef.verify(c) for c in ef.emit(dict(steps=steps))],
                         [ef.Event("mark", 23, 112), ef.Event("point", 35, 190)])

    def test_missing_swapped_and_corrupt_cues(self):
        src = ef.render(ef.Event("focus", 100, 97))
        alt = ef.render(ef.Event("point", 100, 97))
        moved = ef.render(ef.Event("focus", 101, 97))
        for bad in (replace(src, text=""), replace(src, wav=_sound(src.wav)),
                    replace(src, gif=_motion(src.gif, (2, 1, 0))),
                    replace(src, gif=_motion(src.gif, (0, 2))),
                    replace(src, gif=_motion(src.gif, duration=80)),
                    replace(src, wav=alt.wav), replace(src, png=moved.png),
                    replace(src, text=moved.text), replace(src, gif=alt.gif)):
            with self.assertRaises(ValueError):
                ef.verify(bad)

    def test_targeted_weight_edit_is_detectable(self):
        source = ef.Event("focus", 113, 200)
        sibling = ef.Event("mark", 113, 200)
        patch = ef.W.copy()
        patch[4, 7] = 140  # alter only the focus pitch to the vision pitch
        old, new = ef.render(source), ef.render(source, patch)
        self.assertEqual(replace(old, wav=new.wav), new)
        self.assertEqual(ef.decode_audio(new.wav), ef.Event("vision", 113, 200))
        self.assertEqual(ef.render(sibling), ef.render(sibling, patch))
        with self.assertRaises(ValueError):
            ef.verify(new)


def study(path):
    rng = np.random.default_rng(20261230)
    counts, roles = Counter(), Counter()
    with open(path, encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            if record.get("seed") not in range(100):
                raise ValueError("development records only")
            counts["episodes"] += 1
            for event, cue in zip(ef.events(record), ef.emit(record), strict=True):
                roles[event.role] += 1
                counts["events"] += 1
                noisy = perturb(cue, rng)
                probes = (
                    ("clean", ef.verify, cue),
                    ("text_reflow", ef.decode_text, noisy.text),
                    ("jpeg85", ef.decode_image, noisy.png),
                    ("attenuated_noisy_wav", ef.decode_audio, noisy.wav),
                    ("dimmer_gif", ef.decode_motion, noisy.gif),
                    ("joint", ef.verify, noisy),
                    ("jpeg60", ef.decode_image, _jpeg(cue.png, 60)),
                    ("jpeg40", ef.decode_image, _jpeg(cue.png, 40)),
                    ("jpeg25", ef.decode_image, _jpeg(cue.png, 25)),
                )
                for label, decode, data in probes:
                    try:
                        decision = "ok" if decode(data) == event else "wrong"
                    except ValueError:
                        decision = "reject"
                    counts[label + "_" + decision] += 1
    return dict(counts=counts, roles=roles)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1].endswith(".jsonl"):
        print(json.dumps(study(sys.argv[1]), sort_keys=True))
    else:
        unittest.main()
