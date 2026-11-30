"""Manufactured integration only; original evaluators, persistence and custody API."""
import hashlib
import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "reference"))
import calibration as C
import data_contract as dc
import exact_dag_certificate as exact
import historical_trial as trial
import records
import teacher_reuse
import value_graph as vg


def fixture():
    head = np.zeros((4, 49), dtype="<f8")
    head[:, -1] = [0.75, 2.0, 2.0, -2.0]
    head[3, 7] = -0.0
    base = dict(network=dict(w2=head[:, :48].tolist(), b2=head[:, 48].tolist(),
                             preserved=[-0.0, 1, 1.0, True]), family="manufactured")
    h = np.zeros((2, 49), dtype="<f8"); h[:, -1] = 1
    terminal = [[0., 0., 0., 0., .125, -.125], [0., 0., 0., 0., .625, -.625]]
    qstar = np.asarray(terminal); qstar[0, 1] = .625
    graph = dict(schema="hepta-own-law-full-task-v1", public=dict(deadline=6),
        states=[dict(tick=0), dict(tick=1)], order=[0, 1], initial=0,
        masks=[[True, True, False, False, True, True], [True, False, False, False, True, True]],
        terminal=terminal, edges=[[[[1., 1, 0.]], [], []], [[], [], []]],
        qstar=qstar.tolist(), optimal_values=[.625, .625], posterior=[.4375, .1875])
    return base, [dict(graph=graph, h=h, world_index=7)]


def load_frames(store):
    result = []
    for item in store.frames:
        with (store.root / item["path"]).open("rb") as stream:
            stream.seek(item["offset"])
            header = stream.read(40); raw = stream.read(item["payload_bytes"])
        assert struct.unpack(">Q", header[:8])[0] == len(raw)
        assert header[8:].hex() == hashlib.sha256(raw).hexdigest()
        result.append(store.decode(raw))
    return result


def prior_fixture(root):
    """No provider evidence: fabricated raw records exercise consistency only."""
    pin = lambda raw: dict(bytes=len(raw), sha256=records.sha(raw))
    original_pin = pin(b"manufactured-original")
    model, hidden = dict(path="model.gz", **pin(b"m")), dict(path="hidden.npz", **pin(b"h"))
    graph = dict(path="graph.gz", **pin(b"g"))
    graphs = [dict(world_index=i, graph=graph, state_order_sha256="a"*64) for i in range(32)]
    original = dict(fits={"53": dict(model=model, hidden=hidden, graphs=graphs)})
    proto = records.encoded(dict(status="FROZEN_FOR_ONE_LOCAL_STUDY", original_protocol=original_pin))
    request = records.encoded(dict(protocol_sha256=records.sha(proto)))
    buffer = io.BytesIO()
    scores = np.zeros((2, 6), dtype="<f8")
    np.savez_compressed(buffer, raw_q=np.zeros((2, 3)), aligned_q=np.zeros((2, 3)),
                        scores=scores, actions=np.zeros(2, dtype="i1"), terminal_winners=np.zeros(2, dtype="i1"),
                        matrix=np.zeros((1, 147), dtype="<f8"), inner=np.zeros(1), outer=np.zeros(1))
    arr = buffer.getvalue()
    worlds = [dict(world_index=i, graph_pin=pin(b"g"), state_order_sha256="a"*64, rows=1,
                   arrays=pin(arr), scores_word_sha256=records.sha(scores.tobytes())) for i in range(32)]
    result = records.encoded(dict(status="COMPLETE", protocol_sha256=records.sha(proto),
        all_original_numerical_word_identities_match=True, all_original_input_files_unchanged=True,
        work=dict(new_fixed_b_exact_DPs_completed=32), worlds=worlds,
        original_inputs={"ORIGINAL_PROTOCOL.json": original_pin, "model.gz": pin(b"m"),
                         "hidden.npz": pin(b"h"), "graph.gz": pin(b"g")}))
    members = {"WORLD_"+str(i)+".npz": arr for i in range(32)}
    members.update({"WORLD_"+str(i)+".json": b"{}\n" for i in range(32)})
    members.update({"fixture_"+str(i): b"fixture" for i in range(4)})
    members["RESULT.json"] = result
    members["ARTIFACT_MEMBERS.json"] = records.encoded({k: pin(v) for k, v in members.items()})
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, value in members.items():
            archive.writestr(name, value)
    archive = buffer.getvalue()
    process = dict(child_reaped=True, all_children_absent_echild=True, cleanup_certain=True,
                   scientific_cost_complete=True, unexpected_descendants=False, timed_out=False,
                   child_signal=None, errors=[], child_exit_code=0)
    final = records.encoded(dict(schema="hepta-single-python-owned-final-v1", terminal="SUCCEEDED",
        scientific_complete=True, readback_error=None, process=process, request_sha256=records.sha(request),
        protocol_sha256=records.sha(proto), archive=pin(archive), whole_cpu_seconds=1., whole_wall_seconds=1.,
        unmeasured_tail="manufactured"))
    raw = dict(request=request, protocol=proto, final=final, process=records.encoded(process),
        outer_exit=records.encoded(dict(exit_code=0)), result=result, archive=archive,
        readback=records.encoded(dict(all_crc_bytes_sha_and_external_files=True, archive=pin(archive))))
    paths = {}
    for name, value in raw.items():
        path = root / name; path.write_bytes(value); paths[name] = str(path)
    return paths, {k: pin(v) for k, v in raw.items()}, original


class ActualAdapterControls(unittest.TestCase):
    def setUp(self):
        for key in vg.WORK:
            vg.WORK[key] = 0

    def test_real_original_apis_five_saved_heads_and_complete_frames(self):
        base, worlds = fixture(); before = records.encoded(base)
        with tempfile.TemporaryDirectory() as tmp:
            store = records.Records(tmp, np); work, result = {}, {}
            trial.fit_parent(11, base, worlds, (dc, vg, exact), store, work, lambda: None, result)
            self.assertTrue(result["completed"])
            self.assertEqual(list(result["arms"]), list(C.ARM_ORDER))
            self.assertEqual(work["new_fixed_b_exact_DPs_completed"], 1)
            self.assertEqual(work["exact_policy_certificate_completed"], 4)
            self.assertEqual(work["projected_updates_completed"], 256)
            self.assertEqual((vg.WORK["readout_forward_calls"], vg.WORK["complete_policy_DPs"]), (5, 5))
            self.assertEqual(vg.WORK["hidden_forward_calls"], 0)
            self.assertEqual(records.encoded(base), before)
            frames = load_frames(store)
            saved = [data for meta, data in frames if meta["stage"] == "SAVED_CANDIDATE"]
            self.assertEqual(len(saved), 5)
            for data in saved:
                self.assertEqual(data["head"][3].tobytes(), dc.head(base)[3].tobytes())
                self.assertTrue(dc.exact_radius(dc.head(base), data["head"])["within_shared_ball"])
            summary = trial.summarize(result["worlds"])
            self.assertEqual(summary["KEEP"]["exact_stored_DAG"]["unchanged"], 1)
            self.assertIn("numerical_kkt_passed", result["arms"]["ALIGNED_DIRECT"]["method"])
            self.assertGreater(summary["ALIGNED_DIRECT"]["displayed_mean"], summary["RAW_DIRECT"]["displayed_mean"])
            store.finish()
            self.assertLess(sum(p.stat().st_size for p in Path(tmp).iterdir()), records.CAP)
            with (Path(tmp) / "FIT_11.frames").open("ab") as stream:
                stream.write(b"uncommitted")
            with self.assertRaisesRegex(ValueError, "uncommitted frame tail"):
                store.finish()

    def test_third_candidate_failure_keeps_two_certificates_and_third_raw_policy(self):
        class FailingSink(records.Records):
            def frame(self, fit, stage, metadata, arrays):
                returned = super().frame(fit, stage, metadata, arrays)
                if stage == "CANDIDATE_POLICY" and metadata["arm"] == "ALIGNED_DIRECT":
                    raise IOError("manufactured post-durable acknowledgement loss")
                return returned
        base, worlds = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            store = FailingSink(tmp, np); work, result = {}, {}
            with self.assertRaisesRegex(IOError, "acknowledgement loss"):
                trial.fit_parent(11, base, worlds, (dc, vg, exact), store, work, lambda: None, result)
            self.assertFalse(result["completed"])
            self.assertEqual(len(result["arms"]), 5)
            frames = load_frames(store)
            self.assertEqual([m["metadata"]["arm"] for m, _ in frames if m["stage"] == "EXACT_POLICY_CERTIFICATE"],
                             ["RAW_DIRECT", "RAW_GD"])
            self.assertIn("ALIGNED_DIRECT", [m["metadata"]["arm"] for m, _ in frames if m["stage"] == "CANDIDATE_POLICY"])
            self.assertEqual(work["exact_policy_certificate_completed"], 2)
            self.assertEqual((vg.WORK["readout_forward_calls"], vg.WORK["complete_policy_DPs"]), (4, 4))
            self.assertEqual(work["ordered_policy_pair_completed"], 4)
            self.assertGreater(store.phase_costs["11/ordered_policy_pair"]["cpu_seconds"], 0)

    def test_reused_teacher_does_not_rebuild_and_score_word_mismatch_refuses(self):
        base, worlds = fixture(); item = worlds[0]
        score, _, _ = vg.strict_scores(dc.head(base), item["h"])
        teacher = C.target_snapshot(item["graph"], score, {}, lambda: None)
        saved = dict(raw_q=teacher["raw_q"], aligned_q=teacher["aligned_q"], scores=score,
            actions=np.asarray(teacher["exact"]["actions"], dtype="i1"),
            terminal_winners=np.asarray(teacher["exact"]["terminal_winners"], dtype="i1"))
        with tempfile.TemporaryDirectory() as tmp:
            work, result = {}, {}
            trial.fit_parent(53, base, worlds, (dc, vg, exact), records.Records(tmp, np), work, lambda: None, result, {7: saved})
            self.assertTrue(result["completed"])
            self.assertEqual(work.get("new_fixed_b_exact_DPs_completed", 0), 0)
            self.assertEqual(work["reused_target_validation_completed"], 1)
            self.assertIsNone(result["worlds"][0]["exact_upper_initial"])
        saved["scores"] = score.copy(); saved["scores"][0, 1] = np.nextafter(score[0, 1], np.inf)
        with tempfile.TemporaryDirectory() as tmp:
            work, result = {}, {}
            with self.assertRaisesRegex(ValueError, "six-score words"):
                trial.fit_parent(53, base, worlds, (dc, vg, exact), records.Records(tmp, np), work, lambda: None, result, {7: saved})
            self.assertEqual(result["arms"], {})
            self.assertNotIn("shared_least_squares_setup_attempted", work)

    def test_full_custody_binding_and_original_nonzero_exit_before_npz_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths, pins, original = prior_fixture(Path(tmp))
            loaded, custody = teacher_reuse.load(paths, pins, original, np)
            self.assertEqual(set(loaded), set(range(32)))
            self.assertEqual(set(loaded[0]), {"raw_q", "aligned_q", "scores", "actions", "terminal_winners"})
            self.assertEqual(custody["new_teacher_DP_calls_here"], 0)
            self.assertFalse(custody["provider_authority_checked_here"])
            raw = records.encoded(dict(exit_code=1))
            Path(paths["outer_exit"]).write_bytes(raw)
            pins["outer_exit"] = dict(bytes=len(raw), sha256=records.sha(raw))
            class NoArrayDecoder:
                def load(self, *args, **kwargs):
                    raise AssertionError("must refuse original exit1 before decoding arrays")
            with self.assertRaisesRegex(ValueError, "original owner and external exit"):
                teacher_reuse.load(paths, pins, original, NoArrayDecoder())


if __name__ == "__main__":
    unittest.main(verbosity=2)
