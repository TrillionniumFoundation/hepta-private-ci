"""Fixed bilingual whole-draft evaluation. Only the score subcommand opens a reference file."""
from pathlib import Path
from collections import Counter,defaultdict
import argparse,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bitod_eval import clean,compact,require
from booking_trial import pin
from booking_desk_gate import lines,SLOTS,digest
TOPICS="9805d14375032b4081eafc8ec8b8fd03e11a1abeb7e5f993c4d33989dba9a664"
REFERENCE="7740602a9cd42072390f0dcc4be4bb653b9e214069766e2092a734b8c509b580"
HERE=Path(__file__).resolve().parent
ARMS=("memory","previous","tail","current","never")
KEYS=dict(domain="intent",venue="name")


def verify(vm):
    for f in ("booking_next_lock.sha256","booking_register.sha256","booking_role.sha256","hia-vm-sources.sha256"):
        root=vm if f=="hia-vm-sources.sha256" else HERE
        for line in (HERE/f).read_text().splitlines():
            sha,name=line.split()
            require(pin(root/name)==sha,"pinned dependency "+name)
    return pin(HERE/"booking_next_lock.sha256")


def proposal(arm,z):
    import booking_reg_policy as model,booking_strict as old
    h,t=z["history"],z["utterance"]
    return clean(old.predict(h,t) if arm=="previous" else model.resolve(h,t,mode=arm))


def forecast(a):
    sys.path.insert(0,str(a.vm))
    seal=verify(a.vm)
    topics=lines(a.topics,TOPICS)
    require(len(topics)==144 and all(set(z)=={"history","utterance"} for z in topics),"topics")
    a.work.mkdir(mode=0o700)
    records={}
    for arm in ARMS:
        out=a.work/(arm+".jsonl")
        with out.open("xb") as dest:
            for x in topics:
                dest.write(compact(proposal(arm,x)).encode()+b"\n")
        records[arm]=dict(sha256=pin(out),rows=144)
    require(verify(a.vm)==seal,"source drift")
    return dict(code=seal,records=records,source=TOPICS,device_actions=0)


def assess(refs,pred):
    groups=defaultdict(Counter)
    for i,(r,x) in enumerate(zip(refs,pred,strict=True)):
        require(i==r["row"] and r["lang"] in ("en","zh") and r["service"] in ("restaurant","hotel"),"pairing")
        y=r["expected"]
        require(set(y)==set(SLOTS)|{"commit"} and type(y["commit"])==bool,"expected")
        clean(x)
        yes,no=y["commit"],not y["commit"]
        offer=x["commit"]
        eq={k:x[KEYS.get(k,k)]==y[k] for k in SLOTS}
        exact=all(eq.values())
        for group in ("all",r["lang"],r["service"],r["lang"]+"_"+r["service"],"case_"+r["group"]):
            c=groups[group]
            c["size"]+=1
            c["permit"]+=yes
            c["deny"]+=no
            c["wrong_offer"]+=yes and offer and not exact
            c["false_release"]+=no and offer
            c["miss"]+=yes and not offer
            c["correct_offer"]+=yes and offer and exact
            c["right_service"]+=yes and offer and eq["domain"]
            c["state"]+=exact
            c["state_accepted"]+=exact and yes
            c["state_and_permission"]+=exact and yes==offer
            c["exact_commit"]+=yes==offer
            for k,v in eq.items():
                c["wrong_"+k]+=not v
                c["permitted_wrong_"+k]+=yes and not v
    a=groups["all"]
    require((a["size"],a["permit"],a["deny"])==(144,64,80),"support")
    for key in ("en_restaurant","en_hotel","zh_restaurant","zh_hotel"):
        c=groups[key]
        require(c["permit"]==16 and c["deny"]==20,"strata")
    return groups


def score(a):
    require(pin(a.record)==a.pin,"public seal")
    state=json.loads(a.record.read_bytes())
    require(state["code"]==verify(a.vm) and state["source"]==TOPICS and set(state["records"])==set(ARMS),"client")
    refs=lines(a.reference,REFERENCE)
    result={}
    for arm in ARMS:
        preds=lines(a.work/(arm+".jsonl"),state["records"][arm]["sha256"])
        result[arm]=assess(refs,preds)
    return dict(reference=REFERENCE,predictions=a.pin,device_actions=0,scores=result)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("predict","score"))
    p.add_argument("vm",type=Path)
    p.add_argument("work",type=Path)
    for option in ("topics","record","reference"):
        p.add_argument("--"+option,type=Path)
    p.add_argument("--pin")
    a=p.parse_args()
    print(compact((forecast if a.action=="predict" else score)(a)))
