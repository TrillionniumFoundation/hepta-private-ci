"""Predeclared external transfer probes. No selection on external labels.
Run 'predict' before 'score'. The combined public CLINC JSON stores both
columns, but neither the targets nor the domain masks enter the predictor.
"""
from pathlib import Path
import argparse
from hashlib import sha1,sha256
import json
import numpy as np
from scipy.stats import binomtest
import feedback_cells as fc
import intent_retention as retention
import language_cell
import home_edit
import home_field

ROOT=Path(__file__).resolve().parent
SNIPS=("cfec7c042b91d5380cec594829eb72391ac8a94f","7545e21c5f07076591730cf394b54987b43c22f4")
CLINC="7a7b26c5f2dfbbf213f3e67d2dd0727e1af545aa"
M7={"restaurant_reservation":"BookRestaurant","play_music":"PlayMusic","weather":"GetWeather"}
M64={"recipe":"cooking_recipe","what_song":"music_query","play_music":"play_music",
     "uber":"transport_taxi","traffic":"transport_traffic","exchange_rate":"qa_currency",
     "weather":"weather_query","date":"datetime_query","time":"datetime_query",
     "calculator":"qa_maths","definition":"qa_definition","meeting_schedule":"calendar_query",
     "schedule_meeting":"calendar_set","tell_joke":"general_joke",
     "yes":"general_affirm","no":"general_negate","repeat":"general_repeat"}
WEIGHTS=ROOT/"weights/feedback_cells.json"
check=fc.check


def source(path,expected):
    b=path.read_bytes()
    check(sha1(b"blob %d\0"%len(b)+b).hexdigest()==expected,"input changed")
    return b.decode("utf8")


def clinc(path):
    data=json.loads(source(path,CLINC))
    return data["test"]+data["oos_test"]


def identity():
    names=("transfer_seal.py","intent_retention.py","intent_patch.py","language_cell.py",
           "feedback_cells.py","hwu_reference.py","home_field.py","home_edit.py","hia_q38.py",
           "weights/intent_overlay.json","weights/feedback_cells.json","results/home_edit/edit.json")
    return {name:fc.sha(ROOT/name) for name in names}


def inference(text,engine,both):
    field=json.loads(WEIGHTS.read_text())
    check(field["threshold"]==4 and not field["authority"] and
          field["selected"]==[fc.S-fc.ACTIVE,0,fc.ACTIVE],"field format")
    keys,initial,candidate,cap,_=retention.fields()
    x,y=retention.responses(text,keys,initial,candidate)
    previous,overlay,arms=retention.guards(x,y,cap)
    v2=overlay.tolist()
    v3,changes=fc.predict(text,v2,field["fields"]["7"],7,engine)
    output=dict(old=previous.tolist(),v2=v2,v3=v3,selective=arms["selective"].tolist(),
                monotone=arms["monotone"].tolist())
    log={"seven":changes}
    if both:
        names,vocab,w,default=home_field.build()
        rules=json.loads((ROOT/"results/home_edit/edit.json").read_text())["terms"]
        bits,p,e,l=home_edit.features(text,names,vocab,w,default,rules)
        scores=home_edit.word_sum(bits,engine)
        check(np.array_equal(scores,p+e),"score transfer")
        base=scores.argmax(1).tolist()
        revised,log["home"]=fc.predict(text,base,field["fields"]["64"],64,engine)
        output.update(home=base,adapted=revised)
    return output,log


def predict(dataset,path,out,native):
    if dataset=="clinc":
        text=[p[0] for p in clinc(path)]
    else:
        text=source(path/"seq.in",SNIPS[0]).splitlines()
    engine=fc.h.CarryNative() if native else fc.h.CarryAssembly()
    answers,log=inference(text,engine,dataset=="clinc")
    check(all(len(a)==len(text) for a in answers.values()),"rows")
    record=dict(dataset=dataset,rows=len(text),source=CLINC if dataset=="clinc" else SNIPS[0],
                code=identity(),backend=engine.backend,calls=engine.calls,info=log,
                heads=answers,authority=False)
    with out.open("x") as f:
        json.dump(record,f,sort_keys=True,separators=(",",":"))
        f.write("\n")
    print(dataset,len(text),fc.sha(out),engine.calls)


def compare(indices,truth,names,heads,base,candidate):
    a=[heads[base][j] for j in indices]
    b=[heads[candidate][j] for j in indices]
    y=[truth[j] for j in indices]
    r=fc.compare(y,a,b)
    trials=r["wins"]+r["losses"]
    r["paired_two_sided"]=binomtest(r["wins"],trials).pvalue if trials else 1.
    r["classes"]={}
    for c in sorted(set(y)):
        keep=[j for j,k in enumerate(y) if k==c]
        r["classes"][names[c]]=fc.compare(*[[v[j] for j in keep] for v in (y,a,b)])
    r["positive_signal"]=bool(r["net"]>0 and r["paired_two_sided"]<.025)
    r["zero_regressions"]=not r["losses"]
    return r


def score(path,seal,known,second,home):
    record=json.loads(seal.read_text())
    check(record["code"]==identity() and not record["authority"],"program or weight change")
    c=record["dataset"]=="clinc"
    if c:
        pairs=clinc(path)
        text,labels=map(list,zip(*pairs,strict=True))
    else:
        text=source(path/"seq.in",SNIPS[0]).splitlines()
        labels=source(path/"label",SNIPS[1]).splitlines()
    heads=record["heads"]
    check(len(text)==len(labels)==record["rows"],"corpus alignment")
    seen={fc.address(fc.canonical(s)) for batches in
          (fc.batches7(known,second),fc.batches64(home)) for _,rows in batches for s,_,_ in rows}
    fresh=[fc.address(fc.canonical(s)) not in seen for s in text]
    groups={}
    def evaluate(key,mapping,names,reference,arms):
        target={k:names.index(v) for k,v in mapping.items()}
        truth=[target.get(l,-1) for l in labels]
        check(set(mapping)<=set(labels),"not all mapped classes present")
        for mode in ("all","no_archive_overlap"):
            indices=[i for i,t in enumerate(truth) if t>=0 and (mode=="all" or fresh[i])]
            groups[key+"_"+mode]={name:compare(indices,truth,names,heads,reference,name) for name in arms}
    names=language_cell.NAMES
    evaluate("seven",M7 if c else {k:k for k in names},names,"v2",
             ("old","v3","selective","monotone"))
    oos=None
    if c:
        evaluate("home",M64,home_field.build()[0],"home",("adapted",))
        ids=[i for i,t in enumerate(labels) if t=="oos"]
        check(ids,"no out-of-scope rows")
        oos=dict(n=len(ids),seven_changed=sum(heads["v2"][i]!=heads["v3"][i] for i in ids),
                 home_changed=sum(heads["home"][i]!=heads["adapted"][i] for i in ids),
                 forced_choices=True,actions=0)
    return dict(split=record["dataset"],seal=fc.sha(seal),n=len(labels),groups=groups,
                overlaps=len(fresh)-sum(fresh),out_of_scope=oos,executed=0,
                independent_of_prior_language_benchmark=c,production_admission=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    modes=p.add_subparsers(dest="stage",required=True)
    a=modes.add_parser("predict")
    a.add_argument("dataset",choices=("snips","clinc"))
    a.add_argument("source",type=Path)
    a.add_argument("output",type=Path)
    a.add_argument("--native",action="store_true")
    b=modes.add_parser("score")
    for s in ("source","seal","known","second","home"):
        b.add_argument(s,type=Path)
    args=p.parse_args()
    if args.stage=="predict":
        predict(args.dataset,args.source,args.output,args.native)
    else:
        print(json.dumps(score(args.source,args.seal,args.known,args.second,args.home),
                         indent=2,sort_keys=True))
