import io
import json
import unittest
import numpy as np
from scipy.io import wavfile
import duet_cell as c
import duet_eval as e


class TestDuet(unittest.TestCase):
    def test_joint(self):
        z, _ = e.tables()
        for i in c.DOMAIN:
            for a in c.DOMAIN:
                self.assertEqual(z[0,i+2,a+2], i if i == a and i >= 0 else -1)
        for g in c.GATES:
            self.assertTrue((e.cancelled(g) == -1).all())
        self.assertEqual(c.decide(-2,5,"fallback"), 5)
        self.assertEqual(c.decide(-1,5,"fallback"), -1)
        with self.assertRaises(ValueError):
            c.decide(True,1)

    def test_stale_or_late(self):
        f = c.Snapshot(1, 2, 2)
        p = c.Trial()
        self.assertEqual(p.stage(f), 2)
        self.assertEqual(p.deliver(f, 1), -1)
        self.assertEqual(p.stage(f), -1)
        g = c.Snapshot(2, 3, 3)
        self.assertEqual(p.stage(g), 3)
        self.assertEqual(p.deliver(g, True), 3)
        self.assertFalse(p.revoke(2))
        self.assertEqual(p.released, [3])

    def test_silence(self):
        f = io.BytesIO()
        wavfile.write(f, 48000, np.zeros(4800, "i2"))
        x = e.decode(f.getvalue())
        self.assertEqual(len(x), 800)
        self.assertEqual(e.read_audio(x)[0]["edited"], -1)

    def test_semantic_collision(self):
        p = np.array([2, 2])
        y = np.array([2, 3])
        r = e.cross(y, y, p, p, e.tables()[0][0], np.r_[0:10,-1], e.cancelled("both"))
        self.assertEqual(r["same"]["correct"], 1)
        self.assertEqual(r["same"]["faithful_wrong"], 1)
        self.assertEqual(r["conflict"]["false_release"], 2)
        self.assertEqual(r["released_after_precommit_cancel"], 0)

    def test_summary_if_present(self):
        src = e.HERE/"duet_results.json"
        if not src.exists():
            return
        d = json.loads(src.read_bytes())
        for k,r in d["routes"].items():
            a, b = r["same"], r["conflict"]
            self.assertEqual(a["n"], 2007*60)
            self.assertEqual(b["n"], 2007*540)
            self.assertEqual(a["correct"]+a["wrong"]+a["abstain"], a["n"])
            self.assertEqual(b["false_release"], b["image_label"]+b["audio_label"]+b["neither"])
            self.assertEqual(b["false_release"], np.array(b["false_by_image_then_sound"]).sum())
            self.assertEqual(r["unretractable_if_cancelled_after"], a["released"]+b["false_release"])
            self.assertEqual(r["released_after_precommit_cancel"], 0)
            if k in ("cautious","both","extra","static","frozen_audio","original_image","never"):
                self.assertEqual(sum(r["missing_false_release"].values()), 0)
        # Independent confusion-matrix composition exactly predicts the empirical
        # number of agreements on all matched and mismatched pairs.
        ai = np.array(d["audio"]["edited"]["true_by_pred_then_reject"])[:,:10]
        raw = json.loads((e.HERE/"morph_usps_results.json").read_bytes())
        vi = np.array(raw["arms"]["scan_theta.full"]["true_by_pred_then_reject"])[:,:10]
        both = d["routes"]["both"]
        self.assertEqual(int(np.diag(ai) @ np.diag(vi)), both["same"]["correct"])
        self.assertEqual(int((ai*vi).sum()), both["same"]["released"])
        self.assertEqual(int((vi @ ai.T).sum()-(ai*vi).sum()), both["conflict"]["false_release"])


if __name__ == "__main__":
    unittest.main()
