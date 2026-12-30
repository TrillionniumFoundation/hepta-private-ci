"""Paired bilingual pre-call inference and delayed scoring. Versioned, local only."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bitod_eval as b
from bitod_eval import require
FILES=("booking_policy.py","booking_strict.py","booking_events.py","booking_physical.json",
       "booking_slots.py","bitod_name.py","hia_action.py")
ARMS=dict(primary="strict",first="original",tail="tail",current="current",never="never")
LANGUAGES=("en","zh")


def pin(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(vm):
    for name in ("bitod.sha256","booking_role.sha256","booking_frozen.sha256","hia-vm-sources.sha256"):
        base=vm if name=="hia-vm-sources.sha256" else HERE
        for line in (HERE/name).read_text().splitlines():
            h,p=line.split()
            require(h==pin(base/p),"checksum "+p)
    return pin(HERE/"booking_frozen.sha256")


def install(folder,vm):
    lock=verify(vm)
    folder.mkdir(mode=0o700)
    for f in FILES:
        shutil.copyfile(HERE/f,folder/f)
    records={}
    for arm,mode in ARMS.items():
        module="booking_policy" if mode=="original" else "booking_strict"
        expr=mode if mode in ("tail","current","never") else "memory"
        f=folder/(arm+".py")
        f.write_text(f"from {module} import query\ndef predict(history,utterance):\n    return query(history,utterance,'{expr}')\n")
        records[arm]=pin(f)
    return dict(lock=lock,clients=records)


def run(args):
    cmd=[sys.executable,"-ISB",str(HERE/"bitod_eval.py"),*map(str,args)]
    return json.loads(subprocess.run(cmd,check=True,capture_output=True).stdout)


def invoke(a):
    work=a.work
    folder=work/"model"
    args=["--split",a.split,"--root",a.cache]
    if a.split=="train":
        require(a.action!="fetch","use the original train cache")
    if a.action=="fetch":
        return {lang:run(["fetch",*args,"--lang",lang]) for lang in LANGUAGES}
    if a.action=="predict":
        work.mkdir(mode=0o700)
        state=install(folder,a.vm)
    else:
        require(pin(a.record)==a.pin,"prediction lock")
        state=json.loads(a.record.read_bytes())
        require(state["split"]==a.split and state["lock"]==verify(a.vm),"release pin")
    def one(pair):
        lang,arm=pair
        output=work/(lang+"_"+arm+".jsonl")
        cfg=[*args,"--lang",lang,"--out",output]
        if a.split=="train":
            cfg+=["--limit",2361 if lang=="en" else 2268]
        if a.action=="predict":
            rec=run(["predict",*cfg,"--model",folder/(arm+".py"),"--module-dir",a.vm])
            require(rec["model_sha256"]==state["clients"][arm],"entry point")
            return rec
        old=state["reports"][lang][arm]
        rep=run(["score",*cfg,"--sha256",old["prediction_sha256"],"--input-sha256",old["input_sha256"]])
        require(old["rows"]==rep["rows"] and rep["source"]==old["source"],"source")
        g=rep["by_group"]
        a0=g["all"]
        require(a0["timely_call"]==sum(a0[k] for k in ("timely_exact_request","timely_wrong_arguments","timely_possible_unresolved")),"request partition")
        return {k:rep[k] for k in ("by_group","by_field","call_arguments")}
    pairs=[(lang,arm) for lang in LANGUAGES for arm in ARMS]
    reports={lang:{} for lang in LANGUAGES}
    with ThreadPoolExecutor(4) as pool:
        for (lang,arm),value in zip(pairs,pool.map(one,pairs),strict=True):
            reports[lang][arm]=value
    if a.action=="predict":
        for f in FILES:
            require(pin(folder/f)==pin(HERE/f),"copy drift")
        require(state["lock"]==verify(a.vm),"manifest drift")
        for rec in reports.values():
            require(len({r["input_sha256"] for r in rec.values()})==1,"different inputs")
        return dict(**state,reports=reports,split=a.split,device_actions=0,external_bookings=0)
    return dict(predictions=a.pin,split=a.split,results=reports,device_actions=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("fetch","predict","score"))
    p.add_argument("work",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("--split",choices=("train","valid","test"),required=True)
    p.add_argument("--vm",type=Path)
    p.add_argument("--record",type=Path)
    p.add_argument("--pin")
    a=p.parse_args()
    print(json.dumps(invoke(a),sort_keys=True))
