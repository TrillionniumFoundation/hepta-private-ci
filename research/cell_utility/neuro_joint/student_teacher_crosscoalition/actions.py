"""For each visible opportunity, commit all eight coalitions in both coordinate systems."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from prefix import encoded,root
from . import transfer as wire

HERE,h,check = wire.HERE,wire.h,wire.check
fit,task = wire.fit,wire.fit.task
AXES = ("sources","teachers")


def compile_tables(records):
    tables = [[defaultdict(lambda:[0,0,0,0,0,0]) for _ in range(6)] for axis in AXES]
    for i,(ids,parts) in enumerate(records):
        origin = [0 if s==0 else 2 if s==14 else 1 for s,t,j in ids]
        teachers = [t for s,t,j in ids]
        check(sorted(origin)==sorted(teachers)==[0,1,2])
        for j,rows in enumerate(parts):
            for keys,ok in rows:
                for layer,key in enumerate(keys):
                    for table,index in zip(tables,(origin[j],teachers[j]),strict=True):
                        entry = table[layer][key]
                        entry[index] |= 1<<i
                        if not ok:
                            entry[index+3] |= 1<<i
    return tables


def predict(keys,table):
    masks = [0]*8
    for key,layer in zip(keys,table,strict=True):
        value = layer.get(key)
        if value:
            for subset in range(1,8):
                for j in range(3):
                    if subset&(1<<j):
                        masks[subset] |= value[j]
                for j in range(3):
                    if subset&(1<<j):
                        masks[subset] &= ~value[j+3]
    return tuple(masks)


class Session:
    def __init__(self,tables):
        self.tables = tables
        self.past = {}
        self.digest = sha256()
        self.steps = 0

    def __call__(self,history,prefix):
        if prefix not in self.past:
            ids = fit.fit.old.identifiers(SimpleNamespace(history=history,roles=prefix))
            masks = tuple(predict(ids,axis) for axis in self.tables)
            check(masks[0][7]==masks[1][7])
            self.past[prefix] = (history,masks,root(masks))
        known,answers,seal = self.past[prefix]
        check(known==history)
        self.digest.update(encoded([self.steps,history,prefix.hex(),seal]))
        self.steps += 1
        return answers


def run(repo):
    tick = h.now()
    transfer = (HERE/"transfer.json").read_bytes()
    body,times,history,folds = wire.run(repo)
    check((json.dumps(body,sort_keys=True,indent=2)+"\n").encode()==transfer)
    tic = h.now()
    models = {(d,mode):compile_tables(history[d][mode]) for d in folds for mode in fit.MODES}
    base = dict(wire=times,compile=h.elapsed(tic))
    registers,samples = {},{}
    for name in task.src.TEACHERS:
        tic = h.now()
        sessions,meta = task.src.read(repo,name)
        base[name] = dict(read=h.elapsed(tic))
        registers[name],samples[name] = {},{}
        for mode in fit.MODES:
            records,case = {},{}
            timing = {}
            for d,(_,test) in folds.items():
                tic = h.now()
                shadow = Session(models[d,mode])
                count = Counter()
                labels = {}
                for key in sorted(test):
                    episodes = []
                    for trial,messages in sorted(sessions[key].items()):
                        adapted = task.adapt(messages,mode=="service_lookup",count)
                        episodes.extend(task.src.stream(adapted,"lookup",shadow,count))
                    labels[key] = episodes
                check(shadow.steps==sum(map(len,labels.values())))
                case[d] = labels
                records[d] = dict(seal=shadow.digest.hexdigest(),count=shadow.steps,
                                  states=len(shadow.past),tasks=len(test))
                timing[d] = h.elapsed(tic)
            registers[name][mode] = records
            samples[name][mode] = case
            base[name][mode] = timing
        del sessions
    files = {name:sha256((HERE/name).read_bytes()).hexdigest()
             for name in ("actions.py","score.py","test_score.py")}
    return dict(transfer=sha256(transfer).hexdigest(),files=files,modes=registers),dict(
                 base,total=h.elapsed(tick)),samples


if __name__=="__main__":
    check(len(sys.argv)==3)
    fit.fit.t.deliver(*run(Path(sys.argv[2]))[:2])
