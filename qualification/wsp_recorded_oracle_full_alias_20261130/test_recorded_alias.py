"""Manufactured algebra and retained-frame contracts, never original inputs."""
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

import recorded_alias as C
import alias_inputs as I


def h(first=0.0):
    return struct.pack("<49d", first, *([0.0]*47), 1.0)


TERMINAL = struct.pack("<3d", 0.0, .25, -.25)


def add(census, row, best, *, hidden=None, terminal=TERMINAL, mask=None, gap=1.0):
    mask = [True]*6 if mask is None else mask
    q = [0.0 if a in best else -gap for a in range(6)]
    census.add((0, 62, row, row), h() if hidden is None else hidden, terminal, mask, q, 0.0)


class AlgebraControls(unittest.TestCase):
    def test_full_tie_intersection_not_chosen_label(self):
        c = C.Census(11); add(c, 0, {0, 1}); add(c, 1, {1, 2})
        rows = []; summary = c.finish(rows.append)
        self.assertEqual(rows[0]["common_optimal_actions"], [1])
        self.assertFalse(rows[0]["recorded_oracle_conflict"])
        self.assertEqual(summary["chosen_label_only_false_conflict_groups"], 1)

    def test_three_way_empty_intersection_and_exact_gap(self):
        c = C.Census(11)
        for i, s in enumerate(({0, 1}, {1, 2}, {0, 2})):
            add(c, i, s, gap=.125)
        rows = []; summary = c.finish(rows.append)
        self.assertEqual(summary["conflicting_groups"], 1)
        self.assertEqual(rows[0]["common_optimal_actions"], [])
        self.assertEqual(rows[0]["exact_minimax_recorded_gap"], C.pair(Fraction(1, 8)))
        self.assertEqual(len(rows[0]["conflict_intersection_witness"]), 3)

    def test_full417_preserves_signed_zero_terminal_and_mask(self):
        c = C.Census(11)
        add(c, 0, {0}); add(c, 1, {1}, hidden=h(-0.0))
        add(c, 2, {1}, terminal=struct.pack("<3d", 0.0, -.25, .25))
        add(c, 3, {1}, mask=[False, True, True, True, True, True])
        rows = []; summary = c.finish(rows.append)
        self.assertEqual(summary["full417"]["distinct_groups"], 4)
        self.assertEqual(summary["H49"]["distinct_groups"], 2)
        self.assertEqual(rows, [])

    def test_tiny_gap_exact_and_invalid_record_rejected(self):
        smallest = float.fromhex("0x0.0000000000001p-1022")
        self.assertEqual(C.dyadic(C.word(smallest)), Fraction(1, 1 << 1074))
        c = C.Census(11); add(c, 0, {0}, gap=smallest); add(c, 1, {1}, gap=smallest)
        rows = []; c.finish(rows.append)
        self.assertEqual(rows[0]["exact_minimax_recorded_gap"], C.pair(Fraction(1, 1 << 1074)))
        with self.assertRaises(ValueError):
            C.Census(11).add((0, 62, 0, 0), h(), TERMINAL, [True]*6, [0.0]*6, 1.0)
        with self.assertRaises(ValueError):
            C.word(True)
        with self.assertRaises(ValueError):
            C.word(float("inf"))
        with self.assertRaises(ValueError):
            C.Census(11).add((0, 62, 0, 0), h(), TERMINAL, [False]*6, [0.0]*6, 0.0)

    def test_unreachable_rows_remain_in_new_scope_and_budget_failure(self):
        c = C.Census(53); add(c, 0, {0}); add(c, 1, {5})
        # There is deliberately no reachability input or selected-policy label.
        rows = []; summary = c.finish(rows.append)
        self.assertEqual(summary["full417"]["rows"], 2)
        self.assertEqual(summary["conflicting_groups"], 1)
        self.assertFalse(summary["original_initial_utility_bound"])
        def failed():
            raise TimeoutError("manufactured deadline")
        with self.assertRaises(TimeoutError):
            c.finish(rows.append, failed)


class ArchiveControls(unittest.TestCase):
    def test_actual_retained_loader_with_fixed_complete_manufactured_catalog(self):
        import numpy as np
        def pin(b):
            return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
        def enc(x):
            return json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
        bodies, index = {}, []
        for fit in C.FITS:
            stream = bytearray(I.MAGIC)
            for number in range(489):
                stage = "KEEP_SCORES" if number < 32 else "IGNORED_ORIGINAL_FRAME"
                if number < 32:
                    scores = np.array([[0., 1., 2., 3., .25, -.25], [0., 2., 3., 4., -.25, .25]], dtype="<f8")
                    record = dict(fit=fit, stage=stage, metadata=dict(world_index=number),
                        arrays=dict(scores=dict(shape=[2, 6], dtype="<f8", bytes=scores.nbytes,
                            sha256=hashlib.sha256(scores.tobytes()).hexdigest())))
                    payload = io.BytesIO()
                    np.savez_compressed(payload, _record=np.frombuffer(enc(record), dtype="u1"), scores=scores)
                    raw = payload.getvalue()
                else:
                    raw = b"manufactured opaque original non-KEEP payload"
                index.append(dict(fit=fit, path="FIT_"+str(fit)+".frames", offset=len(stream),
                    stage=stage, payload_bytes=len(raw), payload_sha256=hashlib.sha256(raw).hexdigest()))
                stream += struct.pack(">Q", len(raw)) + hashlib.sha256(raw).digest() + raw
            bodies["FIT_"+str(fit)+".frames"] = bytes(stream)
        bodies["FRAME_INDEX.json"] = enc(dict(frames=index))
        bodies["RESULT.json"] = enc(dict(status="COMPLETE", acknowledged_frame_count=2445,
            frame_write_unknown=False, source_work={"manufactured":True}))
        for name in ("INPUTS.json", "NUMERIC_AFTER.json", "NUMERIC_BEFORE.json", "PROGRESS.jsonl", "REUSED_TEACHER.json"):
            bodies[name] = b"{}\n"
        manifest = {name:pin(raw) for name, raw in bodies.items()}
        bodies["ARTIFACT_MEMBERS.json"] = enc(manifest)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for name, raw in bodies.items():
                z.writestr(name, raw)
        process = dict(child_exit_code=0, child_reaped=True, all_children_absent_echild=True, cleanup_certain=True)
        originals = {"RESULTS.zip":buffer.getvalue(), "PROCESS_RESULT.json":enc(process),
            "OWNED_FINAL.json":enc(dict(terminal="SUCCEEDED", scientific_complete=True,
                process=process, protocol_sha256="0"*64))}
        p = dict(calibration_originals={name:pin(raw) for name, raw in originals.items()}, calibration_members=manifest)
        with tempfile.TemporaryDirectory() as directory:
            for name, raw in originals.items():
                (Path(directory)/name).write_bytes(raw)
            work = {}; decoded, receipt = I.calibration(directory, p, np, work, lambda:None)
            self.assertEqual(len(decoded), 160)
            self.assertEqual(work["all_original_frame_headers_verified"], 2445)
            self.assertEqual(work["keep_score_frames_decoded"], 160)
            self.assertEqual(receipt["keep_frames"], 160)
            self.assertEqual(decoded[(53, 31)]["scores"].shape, (2, 6))

    def test_archive_crc_path_duplicate_and_word_identity(self):
        work = {}; raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w", compression=zipfile.ZIP_STORED) as z:
            z.writestr("scores.npy", b"public fixture bytes")
        good = raw.getvalue()
        self.assertEqual(I.archive(good, 1, 100, work, lambda:None)["scores.npy"], b"public fixture bytes")
        bad = bytearray(good); start = bad.index(b"public fixture bytes"); bad[start] ^= 1
        with self.assertRaises(zipfile.BadZipFile):
            I.archive(bytes(bad), 1, 100, {}, lambda:None)
        with self.assertRaises(ValueError):
            I.relative("safe", "../unsafe")
        with self.assertRaises(ValueError):
            I.parsed('{"a":1,"a":2}')
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/"whole"; p.write_bytes(good)
            pin = dict(bytes=len(good), sha256=hashlib.sha256(good).hexdigest())
            self.assertEqual(I.checked(p, pin, {}, lambda:None), good)
            p.write_bytes(good[:-1])
            with self.assertRaises(ValueError):
                I.checked(p, pin, {}, lambda:None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
