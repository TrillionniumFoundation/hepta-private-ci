"""Run old and new methods against the same full split, with a public seal between stages."""
import json,sys,argparse,shutil
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import booking_trial as trial
from booking_trial import require,pin
BASE=trial.verify
ARMS=("primary","previous","first","tail","current","never","seed","flat","transfer","reverse","agree")


def verify(vm):
    BASE(vm)
    for lock in ("venue_frozen.sha256","booking_next_lock.sha256"):
        for line in (D/lock).read_text().splitlines():
            sha,path=line.split()
            require(pin(D/path)==sha,"source changed "+path)
    return pin(D/"venue_frozen.sha256")


def install(folder,vm):
    lock=verify(vm)
    folder.mkdir(mode=0o700)
    for f in trial.FILES:
        shutil.copyfile(D/f,folder/f)
    records={}
    for arm in ARMS:
        target=folder/(arm+".py")
        target.write_text("from venue_read import select\ndef predict(h,t):\n    return select(h,t,"+repr(arm)+")\n")
        records[arm]=pin(target)
    return dict(lock=lock,clients=records)


def bind():
    trial.FILES=trial.FILES+("venue_sensor.py","venue_read.py","booking_mentions.py","venue_coefficients.json")
    trial.ARMS=dict(zip(ARMS,ARMS,strict=True))
    trial.install=install
    trial.verify=verify


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("fetch","predict","score"))
    p.add_argument("work",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("--split",choices=("valid","test"),required=True)
    p.add_argument("--vm",type=Path,required=True)
    p.add_argument("--record",type=Path)
    p.add_argument("--pin")
    args=p.parse_args()
    bind()
    print(json.dumps(trial.invoke(args),sort_keys=True))
