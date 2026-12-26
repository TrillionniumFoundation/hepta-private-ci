import unittest
import numpy as np

from tele_data import ACTIONS, CUES, TOPICS, TeleReplay, TeleStudy, combo, pad, partition, project
from track import path


def episode(messages):
    return dict(task_id="sample", trial=0, messages=messages, reward_info={"reward": 1})


def user(text, *calls):
    return dict(role="user", content=text, tool_calls=[{"name": t} for t in calls])


def assistant(*calls):
    return dict(role="assistant", tool_calls=[{"name": t} for t in calls])


def tool(source, text):
    return dict(role="tool", requestor=source, content=text)


class TeleData(unittest.TestCase):
    def test_observable(self):
        original = [assistant(), user("service BILL"), assistant("get_customer_by_phone"),
                    tool("assistant", "payment"), assistant()]
        first = list(project(episode(original), "test"))
        self.assertEqual(len(first), 2)
        self.assertEqual(first[0].x[40+CUES.index("bill")], 1)
        self.assertEqual(first[1].x[40+CUES.index("payment")], 0)
        extra = [user("plan", "check_status_bar"), tool("user", "settings"), user("phone"), assistant()]
        after = list(project(episode(original+extra), "test"))
        self.assertEqual(first, after[:2])
        self.assertEqual(after[-1].x[40+CUES.index("settings")], 0)
        self.assertEqual(after[-1].x[40+CUES.index("phone")], 1)
        self.assertEqual(len(list(project(episode(original+extra[:2]+[assistant()]), "test"))), 2)

    def test_observation_only(self):
        rows = list(project(episode([user("phone"), assistant("can_send_mms"), tool("assistant", "yes"),
                                     assistant("get_customer_by_phone")]), "test"))
        self.assertEqual(rows[0].y, len(ACTIONS))
        self.assertFalse(rows[0].success)
        self.assertTrue(rows[1].success)
        self.assertEqual(rows[1].x[8+len(ACTIONS)], 1)
        x = np.array([(*s.x, 1) for s in rows], np.int64)
        lowest = pad(np.full((65, len(ACTIONS)), -8*(1 << 24), dtype=np.int64))
        row = x@lowest
        out, obs, _ = path(row[:, None, :], [24], [s.y for s in rows])
        self.assertTrue(all(seq[0] == 0 for seq in out.values()))
        self.assertEqual(obs[0], 0)

    def test_split(self):
        mapping = {}
        for t in TOPICS:
            for j in range(12):
                for trait in ("A", "B"):
                    name = f"[{t}]a|b{j}[PERSONA:{trait}]"
                    mapping[name] = combo(name)
        for t in TOPICS:
            picked = partition((mapping, {}, {}, {}), t)
            blocks = [set(mapping[k] for k in group) for group in picked.blocks]
            self.assertEqual(list(map(len, blocks)), [18, 6, 12])
            self.assertEqual({k[0] for k in blocks[2]}, {t})
            self.assertFalse(blocks[0] & blocks[1])
        self.assertEqual(combo("[mms_issue]a|b[PERSONA:A]"), combo("[mms_issue]b|a[PERSONA:B]"))

    def test_non_numeric_trial_order(self):
        ordered = [2, 1, 3, 0]
        records = {}
        for trial in ordered:
            item = episode([user("yes"), assistant()])
            item["trial"] = trial
            records["q", trial] = list(project(item, "test"))
        rows = [v[0] for v in records.values()]
        study = TeleStudy("telecom", ([], [], ["q"]), {"q": 1}, {"test": {"q": rows}}, {})
        self.assertEqual(TeleReplay(study, {"test": records}, "test").rows, rows)
        records.pop(("q", 3))
        with self.assertRaisesRegex(ValueError, "complete trials"):
            TeleReplay(study, {"test": records}, "test")
