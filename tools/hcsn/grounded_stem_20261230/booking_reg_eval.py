"""Proposal writer and offline ticket checker. Stages have disjoint arguments."""
import argparse,hashlib,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bitod_eval import clean,compact,require
from booking_desk_gate import lines,grants,decide,digest
from collections import Counter


def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("predict")
    a.add_argument("topics",type=Path)
    a.add_argument("key")
    a.add_argument("mode",choices=("memory","tail","current","never"))
    a.add_argument("vm")
    b=sub.add_parser("score")
    b.add_argument("proposals",type=Path)
    b.add_argument("pin")
    b.add_argument("tickets",type=Path)
    b.add_argument("grant_key")
    x=p.parse_args()
    if x.cmd=="predict":
        sys.path.insert(0,x.vm)
        import booking_reg_policy as policy
        for row in lines(x.topics,x.key):
            require(set(row)=={"history","utterance"},"only visible text")
            print(compact(clean(policy.resolve(row["history"],row["utterance"],x.mode))))
    else:
        tickets=grants(lines(x.tickets,x.grant_key))
        rows=lines(x.proposals,x.pin)
        require(len(rows)==128 and len(tickets)==32,"regression set")
        counters=Counter()
        for i,y in enumerate(rows):
            clean(y)
            reason,_=decide(i,y,tickets,{},0)
            counters["permit" if i in tickets else "no_permit"]+=1
            if i in tickets:
                counters["correct_service_offer"]+=int(y["commit"] and y["intent"]==tickets[i]["details"]["domain"])
                counters["wrong_service_offer"]+=int(y["commit"] and y["intent"]!=tickets[i]["details"]["domain"])
                counters["denied"]+=int(not y["commit"])
                counters["full_offer"]+=int(reason=="save")
                counters["offered_different_details"]+=int(y["commit"] and reason!="save")
            else:
                counters["false_release"]+=int(y["commit"])
            counters["total"]+=1
        print(compact(dict(summary=counters,proposals=x.pin,tickets=x.grant_key,device_actions=0)))


if __name__=="__main__":
    main()
