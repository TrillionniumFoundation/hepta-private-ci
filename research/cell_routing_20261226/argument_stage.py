"""Scoreable buffers. String candidates live only during prefix processing."""
from array import array
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from argument_fields import features,WIDTH,LIMIT
from argument_lex import catalog,parse
from dialogue_data import read,jobs
from lexical_fit import clock
from method_data import sha,NONE
from method_stage import sources
from prefix import HERE,require

LOCK = ("ARGUMENT_PLAN.md","argument_lex.py","argument_fields.py","argument_stage.py",
        "dialogue_data.py","dialogue_sources.json")
KINDS = ("enum","open","count","date","clock")
COLUMNS = ("x","bound","target","kind","optional","default","field_end","call","group","truth","chosen","known","extra")
MISS,UNPAIRED = -1,-2


@dataclass
class Table:
    x: np.ndarray          # candidate rows
    bound: np.ndarray      # field -> [first row,end)
    target: np.ndarray     # absolute index or MISS / UNPAIRED
    kind: np.ndarray
    optional: np.ndarray
    default: np.ndarray
    field_end: np.ndarray  # request -> [first field,end)
    call: np.ndarray       # request -> response index
    group: np.ndarray      # response -> dialogue index
    truth: np.ndarray      # response -> reference action or NONE
    chosen: np.ndarray     # request -> chosen action, logged or predicted
    known: np.ndarray
    extra: np.ndarray      # number of true keys outside the declared schema

    def identity(self):
        return dict(digests={k:sha(getattr(self,k)) for k in COLUMNS},fields=len(self.target),values=len(self.x),
                    requests=len(self.call),responses=len(self.truth),dialogues=int(self.group.max())+1,
                    empty_schema=int((np.diff(self.field_end)==0).sum()))

    def check(self):
        b,e = self.bound,self.field_end
        require(self.x.shape==(b[-1],WIDTH) and self.x.dtype==np.uint8 and self.x.max()==1 and
                self.x[:,-1].min()==1 and self.x[b[:-1],0].min()==1,"features")
        require(b[0]==e[0]==0 and np.all((np.diff(b)>=1)&(np.diff(b)<=LIMIT)) and np.all(np.diff(e)>=0)
                and len(b)==len(self.target)+1==e[-1]+1 and len(e)==len(self.call)+1,"slices")
        require(np.all(((self.target>=b[:-1])&(self.target<b[1:]))|
                       (self.target==MISS)|(self.target==UNPAIRED)) and
                np.all((self.default>=b[:-1])&(self.default<b[1:])),"target")
        require(len(self.group)==len(self.truth) and np.all(np.diff(self.group)>=0)
                and np.all(np.diff(self.call)>=0) and np.all(self.chosen>=0),"identity")
        require(np.array_equal(self.target!=UNPAIRED,
                               np.repeat(self.truth[self.call]==self.chosen,np.diff(e))),"unpaired")
        return self


def raw_catalog(root,split):
    spec, = [j for j in jobs(split) if j[0].endswith("/schema.json")]
    return catalog(read(root,spec))


def emit(lines,template):
    return [(q,*features(lines,q)) for q in template]


def choose(lines,template,local_indices):
    rows = emit(lines,template)
    out = {}
    for (f,values,*_),i in zip(rows,local_indices,strict=True):
        require(type(i) is int and 0<=i<len(values),"candidate")
        if i:
            out[f.name] = values[i]
    return out


def reconstruct(root,split,pred=None):
    names,templates = raw_catalog(root,split)
    ids = {pair:i for i,pair in enumerate(names)}
    known = {k for k,t in raw_catalog(root,"train")[0]}
    fields = [array("i") for _ in range(4)]
    target,kind,optional,default = fields
    requests = [array("i") for _ in range(4)]
    call,chosen,seen,extra = requests
    group,truth = array("i"),array("i")
    bound,end = array("i",[0]),array("i",[0])
    rows = bytearray()
    uids = set()
    hasher = sha256()
    dropped = 0
    for spec in jobs(split):
        if spec[0].endswith("/schema.json"):
            continue
        for d in read(root,spec):
            g = len(uids)
            require(d["dialogue_id"] not in uids,"duplicate")
            uids.add(d["dialogue_id"])
            lines = []
            for event in d["turns"]:
                if len(lines)%2==0:
                    require(event["speaker"]=="USER","speaker")
                    lines.append(parse(event["utterance"]))
                    continue
                require(event["speaker"]=="SYSTEM","speaker")
                index = len(truth)
                group.append(g)
                calls = [(f["service"],f["service_call"]) for f in event["frames"] if f.get("service_call")]
                require(len(calls)<=1,"multiple actions")
                y = ids[calls[0][0],calls[0][1]["method"]] if calls else NONE
                truth.append(y)
                a = y if pred is None else int(pred[index])
                require(NONE<=a<len(names),"route")
                # Always include the reference template for diagnosis. No reference features reach another request.
                for action in sorted({a,y}-{NONE}):
                    template = templates[action]
                    candidates = emit(lines,template)
                    params = calls[0][1]["parameters"] if action==y else {}
                    require(all(isinstance(v,str) for v in params.values()),"not a canonical string")
                    call.append(index)
                    chosen.append(action)
                    seen.append(names[action][0] in known)
                    extra.append(len(set(params)-{f.name for f in template}))
                    for q,values,x,prior,lost in candidates:
                        v = params.get(q.name)
                        actual = UNPAIRED if action!=y else bound[-1]+values.index(v) if v in values else MISS
                        target.append(actual)
                        kind.append(KINDS.index(q.kind))
                        optional.append(q.optional)
                        default.append(bound[-1]+prior)
                        dropped += lost
                        hasher.update(json.dumps((q.name,values),ensure_ascii=True,separators=(",",":")).encode()+b"\n")
                        rows.extend(x)
                        bound.append(bound[-1]+len(values))
                    end.append(len(target))
                lines.append(parse(event["utterance"]))
            require(len(lines)%2==0,"end")
    require(pred is None or len(pred)==len(group),"predictor length")
    data = Table(np.frombuffer(rows,np.uint8).reshape(-1,WIDTH),
                 *map(np.asarray,(bound,*fields,end,call,group,truth,chosen,seen,extra))).check()
    return data,dict(values=hasher.hexdigest(),trimmed=dropped,catalog=sha256(repr(names).encode()).hexdigest())


def save(d,path,split):
    for k in COLUMNS:
        np.save(path/(split+"_"+k+".npy"),getattr(d,k),allow_pickle=False)


def stage(root,path,reverse):
    path.mkdir(exist_ok=False)
    out = dict(sources=sources(LOCK),ns={})
    for split in (("dev","train") if reverse else ("train","dev")):
        t = clock()
        d,z = reconstruct(root,split)
        now = clock()
        require(np.all(d.target!=UNPAIRED),"labels")
        out[split] = dict(identity=d.identity(),binding=z)
        save(d,path,split)
        del d
        out["ns"][split] = dict(prepare=(now-t).tolist(),write=(clock()-now).tolist())
        print(split,out[split]["identity"]["values"],flush=True)
    (path/"stage.json").write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")


def load(path,split,manifest=None):
    if manifest is None:
        require(split in ("train","dev"),"non-test")
        r = json.loads((path/"stage.json").read_text())
        require(r["sources"]==sources(LOCK),"code")
        manifest = r[split]["identity"]
    d = Table(*(np.load(path/(split+"_"+k+".npy"),mmap_mode="r",allow_pickle=False) for k in COLUMNS)).check()
    require(d.identity()==manifest,"stored table")
    return d


if __name__=="__main__":
    stage(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3])))
