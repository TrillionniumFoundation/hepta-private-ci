import json,unittest
import numpy as np
from . import alarm_cell as c, alarm_eval as a, massive_cell as m


class Alarm(unittest.TestCase):
    def test_rules(self):
        for lang,s,k in [("en","Set an alarm for 4",0),("fr","efface mon alarme",1),
                  ("es","que alarmas tengo",2),("es","apaga la alarma",-1),
                  ("fr","change le reveil",-1),("en","set my timer",-1),("en","snooze alarm",-1)]:
            self.assertEqual(c.rules(c.flags(lang,s)),-1 if k<0 else c.INDEX[k])

    def test_gate(self):
        cfg=json.loads((m.HERE/"bind_plan.json").read_bytes())["settings"]
        proof=json.loads((m.HERE/"alarm_physical.json").read_bytes())
        z,_=a.predict("en",["set my alarm","cancel my alarm","show my alarms","edit the alarm",""],
                       cfg,m.content()[1],proof)
        self.assertEqual(z["guard_main"].tolist(),[*c.INDEX,-1,-1])

    def test_summary(self):
        y=np.array([*c.INDEX,-1,-1,-1])
        z=np.array([c.INDEX[0],-1,c.INDEX[1],c.INDEX[0],-1,c.INDEX[2]])
        q=a.outcome(y,np.array([1,1,1,1,0,0],bool),z)
        self.assertEqual([q[k] for k in ("correct","wrong","unanswered","outside","utility","unavailable_sent")],
                         [1,1,1,2,-17,1])

    def test_root(self):
        cases=[("alarm","[IN:"+k+" [IN:UNSUPPORTED ] ]","IN:"+k) for k in a.NAMES]
        cases.append(("alarm","[IN:UPDATE_ALARM [IN:CREATE_ALARM ] ]",None))
        y,sub,_=a.gold(cases)
        self.assertEqual(y.tolist(),[*c.INDEX,-1])
        self.assertTrue(sub.all())
