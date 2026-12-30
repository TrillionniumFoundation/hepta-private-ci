"""New independently priced schedules. Same algorithms, same pessimistic time test."""
from pathlib import Path
from hashlib import sha256
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import paid_slack_cases as new
import paid_wake_score as scorer

def main():
    pins={"paid_slack_cases.json":"0c18e964f155d12d29e57adb5f57f9762b540ce1982d3dbd69e712d83dd5a54d","paid_slack_cases.py":"8c2325d652ce605874f4638e61ac89874a53159e5c78256af767a1b65068813f","PAID_SLACK_PLAN_ZH.md":"d550b67ee92caf362794126946568d361a6f31c8e12a5c2387e4243e72740c8f","paid_wake.py":"963289a56ed6059aa9f900635f1cd663f8f825df684aedb42d31493c2ec3e3bb","paid_wake_score.py":"7652b496669aee44e891b36ca2ac0b715c3f103e0fc6115bbf278239fc4bfbe1","paid_wake_score.json":"bcb27c3c70901efc7be43579e3ed37b6801a330cd3199f78f3dcf5c6ae95d316"}
    for name,h in pins.items():scorer.need(sha256((ROOT/name).read_bytes()).hexdigest()==h,name)
    scorer.need(new.pins()==json.loads((ROOT/'paid_slack_cases.json').read_bytes()),'schedules')
    scorer.e=new
    profiles={}
    for d in new.DOMAINS:
        for f in new.FAMILIES:
            profiles[d+'_'+f]=scorer.panel(d,f)
            print(d,f,file=sys.stderr,flush=True)
    enabled={k:all(v['overall']['wake'][n]>0 for n in ('changed','writes','awake')) for k,v in profiles.items()}
    guard=all(profiles[d+'_'+f]['overall']['wake']['cost']<profiles[d+'_'+f]['overall']['hard']['cost']
              for d in new.DOMAINS for f in ('runs','fake_edge'))
    return dict(panels=profiles,enabled=enabled,four_loss_test=guard,external_actions=0,
                sha256=sha256(Path(__file__).read_bytes()).hexdigest())

if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
