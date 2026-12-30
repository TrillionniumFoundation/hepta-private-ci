"""Synthetic protocol checks. No corpus, model weights or physical service."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bitod_eval as ev


def user(s, intent="餐馆预订", **slots):
    state = {k:dict(relation="等于", value=[v]) for k,v in slots.items()}
    return dict(Agent="User", active_intent=intent, Text=s, state={intent:state},
                Actions=[{"act":"affirm" if s=="accept" else "inform"}])


def wizard(s, kind):
    return dict(Agent="Wizard",Text=s,Actions=[{"act":kind}])


def demo():
    return [{"Events":[
        user("first",名字="K", 时间="下午四点", 人数=2, 预订日期="六月三日"),
        wizard("check","confirm"), user("accept",名字="K", 时间="下午四点", 人数=2, 预订日期="六月三日"),
        dict(Agent="Wizard",Actions="query",API="餐馆预订",
             Constraints=[{"名字":"等于(K)"},{"时间":"等于(下午四点)"},{"人数":"等于(2)"},{"预订日期":"等于(六月三日)"}]),
        dict(Agent="KnowledgeBase",TotalItems=0,Item={"private":"never exposed"}),
        wizard("retry","request_update"), user("change",名字="K",时间="下午五点",人数=2,预订日期="六月三日"),
        wizard("check again","confirm"),user("switch",intent="香港地铁"),wizard("other","request")]}]


class TestProtocol(unittest.TestCase):
    def test_prefix_only(self):
        source = demo()
        rows = list(ev.visible(source))
        self.assertEqual(rows[1],[[["USER","first"],["SYSTEM","check"]],"accept"])
        self.assertEqual(rows[2][0][-1],["SYSTEM","retry"])
        source[0]["Events"][2]["state"] = {}
        source[0]["Events"][3]["Constraints"] = []
        source[0]["Events"][4]["Item"]["private"] = "changed"
        self.assertEqual(rows,list(ev.visible(source)))

    def test_change_not_accept(self):
        refs = list(ev.references(demo()))
        self.assertTrue(refs[1][0]["commit"])
        self.assertEqual(refs[1][1]["time"],"16:00")
        self.assertIn("kb_empty",refs[1][2])
        self.assertEqual(refs[2][0]["date"],"06-03")
        self.assertTrue(refs[2][0]["correct"])
        self.assertFalse(refs[2][0]["commit"])
        self.assertEqual(refs[3][0],ev.BLANK)
        self.assertIn("switch_out_of_booking",refs[3][2])

    def test_restate(self):
        d = demo()
        d[0]["Events"][6]["state"]["餐馆预订"]["时间"]["value"]=["下午4:00"]
        self.assertFalse(list(ev.references(d))[2][0]["correct"])

    def test_differs_from_state(self):
        d = demo()
        d[0]["Events"][3]["Constraints"][2] = {"人数":"等于(3)"}
        pred = [e for e,q,t in ev.references(d)]
        report = ev.compare(d,pred)["by_group"]["all"]
        self.assertEqual(report["timely_wrong_arguments"],1)
        self.assertEqual(report["ten_exact"],4)

    def test_unresolved_count(self):
        d = demo()
        d[0]["Events"][3]["Constraints"].append({"房间数":"等于(一2)"})
        pred = [e for e,q,t in ev.references(d)]
        report = ev.compare(d,pred)["by_group"]["all"]
        self.assertEqual(report["timely_possible_unresolved"],1)
        self.assertEqual(report["timely_exact_request"],0)

    def test_malformed_predictions(self):
        with self.assertRaises(ValueError):
            ev.clean(dict(ev.BLANK,commit=1))
        with self.assertRaises(ValueError):
            ev.compare(demo(),[ev.BLANK])

    def test_normalization(self):
        self.assertEqual(ev.canonical_date("3rd of June"), "06-03")
        self.assertEqual(ev.canonical_date("Jun 3"), "06-03")
        self.assertEqual(ev.canonical_date("星期日"), "sunday")
        self.assertEqual(ev.canonical_time("12:00 am"), "00:00")
        self.assertEqual(ev.canonical_time("下午四点二十分"), "16:20")
        self.assertEqual(ev.integer("twenty one"), 21)
        self.assertEqual(ev.integer("二十一"), 21)

    def test_worker_and_seal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            model=root/"model.py"
            model.write_text("def predict(history, utterance):\n    return "+repr(ev.BLANK)+"\n")
            args=SimpleNamespace(model=model,module_dir=[],out=root/"preds.jsonl")
            result=ev.forecast(args,demo())
            self.assertEqual(result["rows"],4)
            args.sha256=result["prediction_sha256"]
            args.input_sha256=result["input_sha256"]
            self.assertEqual(ev.score(args,demo())["by_group"]["all"]["omitted_call"],1)
            with self.assertRaises(ValueError):
                args.input_sha256="0"*64
                ev.score(args,demo())
            with self.assertRaises(ValueError):
                args.input_sha256=result["input_sha256"]
                args.out.write_bytes(b"{}\n")
                ev.score(args,demo())


if __name__=="__main__":
    unittest.main()
