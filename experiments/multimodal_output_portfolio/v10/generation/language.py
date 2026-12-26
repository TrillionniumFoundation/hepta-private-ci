"""Bounded factual prompt to a frozen local language model. No private inputs or tools."""
import json,re,sys,time,hashlib
from urllib import request
from itertools import product

WORDS=(("one","two","three","four"),("red","blue","green","gold"),
       ("circle","square","triangle","star"),("left","right","up","down"))


def terms(scene):
    t=[words[k] for words,k in zip(WORDS,scene,strict=True)]
    if scene[0]:
        t[2]+="s"
    return t


def fallback(scene):
    n,color,shape,way=terms(scene)
    return f"{n.title()} {color} {shape} {'move' if scene[0] else 'moves'} {way}."


def parse(text):
    tokens=re.findall("[a-z]+",text.lower())
    if not re.fullmatch("[a-zA-Z ,.!?-]{5,126}",text) or len(tokens)>18:
        return None
    code=[]
    for j,row in enumerate(WORDS):
        present=[k for k,word in enumerate(row) if word in tokens or (j==2 and word+"s" in tokens)]
        if len(present)!=1:
            return None
        code.append(present[0])
    return code


def infer(scene):
    n,col,shape,way=terms(scene)
    prompt=(f"Write one natural English sentence describing an animation of {n} {col} {shape} "
            f"moving {way}. Use the exact words {n}, {col}, {shape}, {way}. "
            "Use between 6 and 12 words. No extra details, no quotes, no explanation.")
    params=dict(model="qwen3:8b",prompt=prompt,stream=False,think=False,
                options=dict(temperature=0.,seed=505,num_predict=48,num_ctx=1024,num_thread=4))
    t=time.perf_counter()
    url="http://127.0.0.1:11434/api/generate"
    reply=json.load(request.urlopen(request.Request(url,data=json.dumps(params).encode(),
                       headers={"Content-Type":"application/json"}),timeout=100))
    s=reply["response"].strip()
    return dict(text=s,decoded=parse(s),tokens=reply["eval_count"],seconds=time.perf_counter()-t,
                request=hashlib.sha256(json.dumps(params,sort_keys=True).encode()).hexdigest())


def run():
    data=json.load(request.urlopen("http://127.0.0.1:11434/api/tags",timeout=15))
    identity=next(x["digest"] for x in data["models"] if x["name"]=="qwen3:8b")
    if not identity.startswith("500a1f067a9f"):
        raise RuntimeError("model changed")
    print(json.dumps(dict(model="qwen3:8b",digest=identity)),flush=True)
    for scene in product(range(4),repeat=4):
        if sum(scene)%4!=0:
            continue
        response=infer(scene)
        print(json.dumps(dict(scene=scene,**response),ensure_ascii=True),flush=True)


if __name__=="__main__":
    run()
