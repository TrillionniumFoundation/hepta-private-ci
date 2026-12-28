"""Fresh UCI 864 reproduction, with a new executable identity in a private output tree."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

from room_data import check,digest,encode
from site_data import HERE,read
from site_native import PINS

os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
                  PYTHONDONTWRITEBYTECODE="1")


def export(older,dst):
    base = older/"research/cell_system_audit_20261223/learn_a1_reader555b_v1"
    parts = base/"publication-evidence-v1/parts/A1_READER555B_RAW_V1.tar.gz"
    buf = b"".join((parts/f"part{i:03}").read_bytes() for i in range(8))
    dst.mkdir()
    with tarfile.open(fileobj=io.BytesIO(buf)) as src:
        for k,h in PINS.items():
            if k.endswith(".so"):
                data = src.extractfile("inputs/"+k).read()
            else:
                data = (base/"source"/k).read_bytes()
            check(digest(data)==h,"reference identity")
            (dst/k).write_bytes(data)


def repeat(dest,archive,exe,abi,room,fold):
    dest.mkdir(mode=0o700)
    src = dest/"src"
    src.mkdir()
    original = read(HERE/"site_pin.json")
    for name,h in original["files"].items():
        check(digest((HERE/name).read_bytes())==h,"input")
        shutil.copyfile(HERE/name,src/name)
    for extra in ("site_recheck.py","site_compact.py","fold_build.json"):
        shutil.copyfile(HERE/extra,src/extra)

    def run(key,*args):
        return subprocess.check_output([sys.executable,"-B",src/(key+".py"),*args],cwd=dest)

    def save(k,data):
        with (src/(k+".json")).open("xb") as f:
            f.write(data)

    # The published pin and previous run remain untouched. The copy identifies this build.
    pin = dict(exe=digest(exe.read_bytes()),abi=PINS,files=original["files"],
               reproduced_from=digest((HERE/"site_pin.json").read_bytes()))
    save("site_pin",encode(pin))
    views = dest/"views"
    check(json.loads(run("site_data",archive,views))==read(src/"site_views.json"),"data")
    policy = run("site_pairs","train",views/"prefix/pairs.json",room)
    check(policy==(src/"site_policy.json").read_bytes(),"native control")
    pair = run("site_pairs","predict",views/"test_features/pairs.json",src/"site_policy.json",dest/"pair")
    check(pair==(HERE/"site_forecasts.json").read_bytes(),"paid predictions")
    save("site_forecasts",pair)
    train = run("site_train",exe,abi,views/"prefix",dest/"training")
    save("site_training",train)
    trial = json.loads(train)
    first = read(HERE/"site_training.json")
    check(first["selection"]==trial["selection"] and
          first["native"]["calls"]==trial["native"]["calls"],"selection or f0 records")
    cold = [json.loads(run("site_predict",exe,abi,views/"test_features",dest/"training/selected.json",
                           dest/f"cold{i}")) for i in range(2)]
    save("site_cold",encode(cold))
    check(cold[0]["forecasts"]==cold[1]["forecasts"]==read(HERE/"site_cold.json")[0]["forecasts"],
          "cold forecasts")
    scores = run("site_outcomes",archive,dest/"cold0",dest/"cold1",dest/"pair")
    save("site_score",scores)
    actual = json.loads(scores)
    expected = read(HERE/"site_score.json")
    check(all(expected[k]==actual[k] for k in ("reader","purchases")),"outcome")
    observed = json.loads(run("site_recheck",dest,views,abi,fold))
    save("site_audit",encode(observed))
    for k in ("scores","matched","confirmed","compact_macs","rounded_rows_off_exact_subspace"):
        check(observed[k]==read(HERE/"site_audit.json")[k],"readback "+k)
    print(json.dumps(dict(executable=pin["exe"],selection=trial["selection"],f0=observed["confirmed"],
                          scores=observed["matched"],trial_calls=trial["native"]["calls"],
                          c=cold[0]["forecasts"],paid=digest(pair)),sort_keys=True))


if __name__=="__main__":
    args = [Path(k).resolve() for k in sys.argv[2:]]
    if sys.argv[1]=="export":
        export(*args)
    elif sys.argv[1]=="repeat":
        repeat(*args)
    else:
        raise ValueError("mode")
