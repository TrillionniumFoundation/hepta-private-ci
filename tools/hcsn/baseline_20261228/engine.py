"""One single-threaded C++ implementation. Python marshals known public bit streams."""
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time
from tempfile import TemporaryDirectory
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]/"research/hcsn_baseline_20261228"
SOURCE = HERE.parents[2]/"research"
PANELS = {"first":"hcsn_online_cell_20261228","second":"hcsn_frequency_transfer_20261228",
          "reserve":"hcsn_brier_guard_20261228/reserve"}
PINS = {"first":"fb65fc1a328662a672f7bef9c340536cc50183801ddcb41f70cdcc1c2ad7612a",
        "second":"6a4aef62981063a8306e8658d0410face5721aac23195509d5c6c2f5f8d1e011",
        "reserve":"d211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771"}
ARMS = ("beta","ema","markov","cp16","ctw5","plain6",
        "renew","no_cross","diagonal","static8","select8","select6mix",
        "renew_plus","no_cross_plus","diagonal_plus","select_plus","select12","ctw_plus")
FLAGS = ("-std=c++17","-O3","-ffp-contract=off","-fno-fast-math","-fPIC","-shared")


def need(ok,why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()


def save(file,payload):
    with file.open("xb") as out:
        out.write(payload)
    need(file.read_bytes()==payload,"reread")
    return sha(payload)


def panel(source):
    records = []
    seen,ids = set(),set()
    for key,folder in PANELS.items():
        raw = (source/folder/"panel.json").read_bytes()
        need(sha(raw)==PINS[key],"panel drift")
        for s in json.loads(raw):
            pair = s["repo"],s["workflow"]
            runs = set(s["run_ids"])
            need(pair not in seen and ids.isdisjoint(runs),"duplicate")
            seen.add(pair)
            ids.update(runs)
            need(48<=len(runs)<=128 and len(runs)==len(s["t"])==len(s["y"])==len(s["run_ids"])
                 and sorted(set(s["t"]))==s["t"] and set(s["y"])<={0,1},"history")
            records.append({**s,"panel":key})
    need(len(records)==92 and len(ids)==8691,"coverage")
    return records


def flatten(rows):
    need(all(8<len(s["y"])<=128 and set(s["y"])<={0,1} for s in rows),"invalid sequence")
    sizes = np.array([len(s["y"]) for s in rows],"<i4")
    x = np.concatenate([np.asarray(s["y"],"u1") for s in rows])
    positions = np.concatenate([np.arange(len(s["y"])) for s in rows])
    return x,sizes,np.flatnonzero(positions>=8)


class Engine:
    def __init__(self):
        self.version = subprocess.check_output(["g++","--version"],text=True).splitlines()[0]
        with TemporaryDirectory(prefix="hcsn-ssm-") as folder:
            so = Path(folder)/"filters.so"
            subprocess.run(["g++",*FLAGS,str(HERE/"filter.cpp"),"-o",str(so)],check=True)
            self.library = ct.CDLL(str(so))
            self.binary = sha(so.read_bytes())
        self.fn = self.library.predict_panel
        self.fn.argtypes = (ct.c_int,ct.c_void_p,ct.c_void_p,ct.c_int,ct.c_int,ct.c_void_p)
        self.fn.restype = ct.c_size_t

    def predict(self,rows,repeats=11):
        x,sizes,index = flatten(rows)
        args = x.ctypes.data,sizes.ctypes.data,len(sizes),len(x)
        output = np.empty(len(x),"<f8")
        state,preds,times = {},{}, {key:[] for key in ARMS}
        labels = tuple(enumerate(ARMS))
        for round_id in range(repeats+1):
            start = round_id%len(labels)
            order = labels[start:]+labels[:start]
            for j,key in order:
                t = time.perf_counter_ns()
                count = self.fn(j,*args,output.ctypes.data)
                elapsed = time.perf_counter_ns()-t
                need(count>0 and np.isfinite(output).all(),"invalid native output")
                prob = output[index-1].clip(0.,1.)
                if round_id:
                    times[key].append(elapsed)
                    need(count==state[key] and np.array_equal(preds[key],prob),"nondeterminism")
                else:
                    state[key],preds[key] = count,prob
        elapsed = {key:dict(median_ns=int(np.median(v)),range_ns=[min(v),max(v)],
                           state_bytes=state[key],ns_per_forecast=float(np.median(v)/(len(x)-len(rows))))
                   for key,v in times.items()}
        return preds,elapsed
