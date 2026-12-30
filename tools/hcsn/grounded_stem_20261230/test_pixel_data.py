"""Synthetic-only checks of parsing, input separation and scoring."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import tempfile
import unittest
from unittest.mock import patch

import pixel_data as data
import pixel_eval as evaluate


def varint(value):
    value %= 1 << 64
    result = bytearray()
    while value >= 128:
        result.append((value & 127) | 128)
        value >>= 7
    return bytes(result) + bytes([value])


def field(key, payload):
    return varint(key*8+2) + varint(len(payload)) + payload


def feature(name, kind, seq):
    if kind == 1:
        child = b"".join(field(1, s.encode()) for s in seq)
    elif kind == 2:
        child = field(1, struct.pack(f"<{len(seq)}f", *seq))
    else:
        child = field(1, b"".join(varint(n) for n in seq))
    return field(1, field(1, name.encode()) + field(2, field(kind, child)))


def synthetic():
    texts = [""] * 186
    types = [-1] * 186
    enabled = [0] * 186
    coord = [0.] * 372
    for pos, text in [(3,"start"), (100,"future")]:
        texts[pos] = text
        types[pos] = 12
        enabled[pos] = 1
        coord[2*pos:2*pos+2] = [.25, .75]
    entries = [
        ("instruction_str", 1, ["choose"]),
        ("ui_obj_str_seq", 1, texts),
        ("ui_obj_type_id_seq", 3, types),
        ("ui_obj_clickable_seq", 3, enabled),
        ("ui_obj_cord_x_seq", 2, coord),
        ("ui_obj_cord_y_seq", 2, coord),
        ("task_id", 1, ["forbidden"]),
        ("obj_desc_position_seq", 3, [1, 2, 3, 4]),
        ("input_str_position_seq", 3, [5, 6, 7, 8]),
        ("verb_id_seq", 3, [2, 2]),
        ("ui_target_id_seq", 3, [3, 7]),
    ]
    return field(1, b"".join(feature(*row) for row in entries))


class PixelTest(unittest.TestCase):
    def test_checksum_and_truncation(self):
        known = 0xe3069283
        check = lambda b:struct.pack("<I", data._masked_crc32c(b))
        self.assertEqual(data._masked_crc32c(b"123456789"),
                         (((known >> 15) | (known << 17)) + 0xa282ead8) & 0xffffffff)
        msg = synthetic()
        header = struct.pack("<Q", len(msg))
        frame = header + check(header) + msg + check(msg)
        self.assertEqual([bytes(v) for v in data.frames(frame*2)], [msg, msg])
        for broken in (frame[:-1], frame[:10], bytes([frame[0]^2])+frame[1:],
                       frame[:-1]+bytes([frame[-1]^1])):
            with self.assertRaises(ValueError):
                list(data.frames(broken))

    def test_ui_slots_and_hidden_fields(self):
        raw = synthetic()
        obs = data.observation(raw)
        self.assertEqual(set(obs), {"instruction","screens"})
        self.assertNotIn("forbidden", json.dumps(obs))
        self.assertEqual(data.references(raw), [(2,3), (2,7)])
        self.assertEqual(obs["screens"][0][0], dict(text="start",index=3, type=12,
                         clickable=True,x=[.25,.75],y=[.25,.75]))
        self.assertEqual(obs["screens"][1][0]["index"],7)

    def test_predict_first_and_score_later(self):
        program = b"""
def predict(instruction, screens):
    assert instruction == "choose"
    if len(screens) == 1:
        assert "future" not in repr(screens)
        return (2,3)
    assert len(screens) == 2
    return None
"""
        with tempfile.TemporaryDirectory() as folder, patch.object(
                evaluate, "records", return_value=[synthetic()]):
            f = Path(folder)/"answers"
            with patch.object(evaluate, "references", side_effect=AssertionError):
                token = evaluate.predict_panel(program, [9], folder, f)
            self.assertEqual(token,sha256(f.read_bytes()).hexdigest())
            score = evaluate.score_panel([9], folder, f, token)
            self.assertEqual(score["overall"]["exact_rate"],.5)
            self.assertEqual(score["overall"]["abstain"],1)
            self.assertEqual(score["first"]["exact"],1)
            self.assertEqual(score["later"]["exact"],0)
            self.assertEqual(score["tasks_all_steps_correct"],0)
            with self.assertRaises(ValueError):
                evaluate.score_panel([9], folder, f, "0"*64)

    def test_invalid_and_exception_counted(self):
        stub = b"""
def predict(q, screens):
    if q == 'oops': raise RuntimeError
    if q == 'bool': return True, 3
    if q == 'slot': return 2, 90
    if q == 'bad': return 99, 3
    return 2, 3
"""
        screen = data.observation(synthetic())["screens"][:1]
        with evaluate.worker(stub) as ask:
            for q, status in (("oops","exception"), ("bool","invalid"), ("slot","invalid"),
                              ("bad","invalid"), ("ok","proposal")):
                self.assertEqual(evaluate.choose(ask,q,screen)[0],status)

    def test_first_and_overlap_differ(self):
        screen = [dict(text="Listen",clickable=True,index=2),
                  dict(text="Tune",clickable=False,index=5),
                  dict(text="Tune",clickable=True,index=6)]
        self.assertEqual(evaluate.word_overlap("Tap ＴＵＮＥ.",screen),6)
        self.assertEqual(evaluate.word_overlap("Unrelated",screen),2)
        self.assertIsNone(evaluate.word_overlap("None",[]))

    def test_unpinned_test_never_starts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"fixture.py"
            path.write_text("raise RuntimeError")
            with self.assertRaises(ValueError):
                evaluate.run("test", folder, path, Path(folder)/"out")
            self.assertFalse((Path(folder)/"out").exists())


if __name__ == "__main__":
    unittest.main()
