"""Run a two-stage public service menu. The inference function receives no answer or sample ID."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import string
import sys
from time import perf_counter_ns as now
import zlib

import numpy as np

from massive_panel import body,digest,require

PANEL = "9a57c12addfde172fa08c6af60cd93bd0ec8c3b81e1de939b0c8cf0e535d8705"
TEXT = "f970f32fbe6d7a0dcd47a4b6f5126c327f4f401f41129417781c612a1aec36c3"
N = 712
TOTAL = 3504
SCALE = 1<<16
DIM = 63
ROUTE = """Select the best service for the request. Options are listed below.
Reply with the one uppercase letter corresponding to the service."""
ACTION = """Select an intent within the selected service for the request.
Reply with the one uppercase letter corresponding to the intent."""


def menu(doc):
    root = doc["domains"]
    groups = [[i for i,d in enumerate(doc["owners"]) if d==j] for j in range(len(root))]
    return root,groups


def plan(scores,reference):
    require(scores.ndim==reference.ndim==2 and scores.shape[1]==reference.shape[1],"scores")
    values = scores.astype(np.int64)
    raw = np.argmax(values,axis=1)
    if len(reference)<2:
        return raw,raw
    norm = len(reference)*values-reference.astype(np.int64).sum(axis=0)
    return raw,np.argmax(norm,axis=1)


def reconstruct(doc,first,detail):
    _,groups = menu(doc)
    a,b = plan(first,first[:N])
    n = len(first)
    intents = np.zeros((n,2),dtype=int)
    calibration = []
    for h,members in enumerate(groups):
        rows = np.flatnonzero(b==h)
        train = rows[rows<N]
        size = len(members)
        base = detail[train,1,:size]
        old = np.flatnonzero(a==h)
        x = detail[old,0,:size]
        y = detail[rows,1,:size]
        require(np.all(detail[old,0,size:]==0) and np.all(detail[rows,1,size:]==0)
                and np.all(x[:,0]==0) and np.all(y[:,0]==0),"menu padding")
        intents[old,0] = np.take(members,plan(x,base)[0])
        intents[rows,1] = np.take(members,plan(y,base)[1])
        calibration.append(len(train))
    require(np.array_equal(detail[a==b,0],detail[a==b,1]),"reuse")
    return intents,calibration


def project(array):
    require(array.ndim==2 and len(array)==TOTAL and np.isfinite(array).all(),"feature")
    x = array-array[:N].mean(axis=0)
    length = np.linalg.norm(x,axis=1)
    require((length>0).all(),"normalization")
    x*=4/length[:,None]
    a = x[:N]
    eig,p = np.linalg.eigh(a@a.T)
    keep = eig[:-DIM-1:-1]
    require(keep[-1]>1e-8,"rank")
    u = p[:,:-DIM-1:-1].copy()
    for j,col in enumerate(u.T):
        if col[np.argmax(np.abs(col))]<0:
            u[:,j]*=-1
    axes = a.T@u/np.sqrt(keep)
    require(np.max(np.abs(axes.T@axes-np.eye(DIM)))<1e-8,"orthogonal")
    values = x@axes
    packed = np.rint(31*values)
    require(np.max(abs(packed))<=124,"range")
    spans = [(0,N),(N,N+472),(N+472,TOTAL)]
    extra = dict(energy=[float(np.mean(np.sum(values[l:r]**2,axis=1))/16) for l,r in spans],
                 representation=sha256(array.astype("<f8").tobytes()).hexdigest(),
                 axes=sha256(axes.astype("<f8").tobytes()).hexdigest(),
                 boundary=[float(keep[-1]),float(eig[-DIM-1])],
                 max_quantization=float(np.max(np.abs(packed/31-values))))
    return packed.astype(np.int8),extra


def setup(bank):
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    config = json.loads((bank.root/"tokenizer_config.json").read_bytes())
    env = ImmutableSandboxedEnvironment(trim_blocks=True,lstrip_blocks=True)
    tmpl = env.from_string(config["chat_template"])
    letters = [bank.encode(a) for a in string.ascii_uppercase[:18]]
    require(all(len(v)==1 for v in letters) and len(set(v[0] for v in letters))==18,"options")
    ids = [v[0] for v in letters]
    w = bank.unpack(bank.output[ids]).astype(np.float64)
    def tokens(heading,options,text):
        names = "\n".join(c+" = "+s for c,s in zip(string.ascii_uppercase,options))
        messages = [dict(role="system",content=heading+"\n"+names),dict(role="user",content=text)]
        value = tmpl.render(messages=messages,add_generation_prompt=True,enable_thinking=False)
        words = bank.encode(value)
        require(0<len(words)<=512,"context")
        return words
    return ids,w,tokens


def infer(bank,device,cpu,lib,domains,options,visible):
    from open_decoder import distance
    hashes = [sha256(),sha256()]
    usage = [Counter(),Counter()]
    checks = []
    ids,w,tokens = setup(bank)
    first = np.zeros((TOTAL,len(domains)),dtype="<i4")
    detail = np.zeros((TOTAL,2,max(map(len,options))),dtype="<i4")
    with device(lib,bank.shape,bank) as engine:
        def choose(text,branch,check):
            setting = int(branch is not None)
            prompt = ACTION if setting else ROUTE
            names = options[branch] if setting else domains
            pos = tokens(prompt,names,text)
            hashes[setting].update(body(pos))
            x = bank.embeds(pos)
            vectors = engine.prefill(x)
            h = vectors[-1].astype(np.float64)
            z = w[:len(names)]@h
            require(np.isfinite(z).all() and np.max(abs(z))<16000,"logit")
            margins = np.rint(SCALE*(z-z[0])).astype("<i4")
            record = usage[setting]
            record["calls"]+=1
            record["tokens"]+=len(pos)
            record["max_tokens"] = max(record["max_tokens"],len(pos))
            record["ties"]+=int(np.sum(margins==margins.max())>1)
            record["rounding"]+=int(np.argmax(z)!=np.argmax(margins))
            if check:
                start = now()
                b = cpu(bank.shape,bank,x)
                error = distance(vectors,b)
                drift = float(np.max(np.abs(w[:len(names)]@b[-1]-z)))
                require(error<.001 and drift<.01 and np.array_equal(vectors,engine.prefill(x)),
                        "host and repeat")
                checks.append([setting,len(pos),error,drift,int(np.argmax(z)==
                               np.argmax(w[:len(names)]@b[-1]))])
                record["verification_ns"]+=now()-start
            return margins,h

        tick = now()
        hidden = []
        for j,text in enumerate(visible):
            logits,v = choose(text,None,j in (0,29,711,1007,2003,3503))
            first[j] = logits
            hidden.append(v)
            if (j+1)%512==0:
                print("services",j+1,flush=True)
        usage[0]["elapsed_ns"] = now()-tick
        raw,center = plan(first,first[:N])
        print("routes",len(visible),flush=True)
        tick = now()
        for j,text in enumerate(visible):
            row = {}
            for t,selected in enumerate((raw[j],center[j])):
                m = len(options[selected])
                if m==1:
                    usage[1]["single"]+=1
                elif selected in row:
                    usage[1]["shared"]+=1
                    detail[j,t,:m] = row[selected]
                else:
                    logits,_ = choose(text,int(selected),usage[1]["calls"] in (0,100,400,700,900,1600))
                    row[selected] = logits
                    detail[j,t,:m] = logits
            if (j+1)%512==0:
                print("menus",j+1,flush=True)
        usage[1]["elapsed_ns"] = now()-tick
    require(usage[0]["calls"]==TOTAL and sum(usage[1][k] for k in ("calls","shared","single"))==2*TOTAL,
            "inference coverage")
    return [first,detail,np.stack(hidden)],dict(letters=ids,checks=checks,token_streams=[
            h.hexdigest() for h in hashes],usage=[dict(v) for v in usage])


def run(key,folder,lib,src):
    from desk_capture import load_bank
    root = Path(src)
    catalog = (root/"massive_panel.json").read_bytes()
    text = (root/"local_text93.json").read_bytes()
    require(sha256(catalog).hexdigest()==PANEL and sha256(text).hexdigest()==TEXT,"frozen inputs")
    doc = json.loads(catalog)
    visible = json.loads(text)
    domains,groups = menu(doc)
    options = [[doc["actions"][j] for j in members] for members in groups]
    bank,device,cpu,pin = load_bank(key,folder)
    (first,detail,hidden),profile = infer(bank,device,cpu,lib,domains,options,visible)
    predictions,calibration = reconstruct(doc,first,detail)
    t = now()
    compressed,extra = project(hidden)
    elapsed = now()-t
    names = {}
    for role,data in (("domain",first),("action",detail),("features",compressed)):
        binary = data.tobytes()
        package = zlib.compress(binary,9)
        name = "massive_"+key+"_"+role+".z"
        names[role] = dict(file=name,shape=list(data.shape),stored_bytes=len(package),
                           stored_sha256=sha256(package).hexdigest(),unpacked_sha256=sha256(binary).hexdigest())
        with (root/name).open("xb") as f:
            f.write(package)
    record = dict(profile=profile,features=extra,compression_ns=elapsed,calibration=calibration,
                  key=key,source=pin,teacher=digest(predictions.tolist()),panel=PANEL,streams=names)
    b = body(record)+b"\n"
    name = "massive_"+key+".json"
    with (root/name).open("xb") as f:
        f.write(b)
    print(name,len(b),sha256(b).hexdigest(),flush=True)


if __name__=="__main__":
    run(*sys.argv[1:])
