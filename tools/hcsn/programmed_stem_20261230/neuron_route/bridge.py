"""Pinned source and grammar. No corpus or model parameters are loaded on import."""
import sys, json, hashlib
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
NF=HERE.parent/'neuron_facts'
FP=HERE.parent/'fact_path'
BASE=HERE.parent/'neuron_consumer'
sys.path[:0]=[str(HERE),str(NF),str(FP)]
import contract as C
from contract import need,sha,REL
def pack(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def sig(obj):return sha(pack(obj))
def read(path):return json.loads(path.read_bytes())
def put(path,obj):
    data=pack(obj)+b'\n'
    with path.open('xb') as f:f.write(data)
    need(path.read_bytes()==data)
    return sha(data)
def freeze():
    deps={HERE:'bridge.py front.py compile_route.py route.rs proof.py score.py replay.py PROTOCOL_ZH.md',
          NF:'LOCK.json contract.py build.py facts.rs role.rs check.py',
          BASE:'SOURCE.json build.py Cargo.lock',
          FP:'PRIOR.json NATIVE.json model.py native.py graph.py cues.txt names.txt match.json edge.json data.py SEAL.json',
          HERE.parent/'action_native':'DEPENDENCIES.json probe.py'}
    return {str((k/f).relative_to(HERE.parent)):sha((k/f).read_bytes()) for k,s in deps.items() for f in s.split()}
def locked():
    need(__debug__ and read(HERE/'LOCK.json')==freeze())
    prev=read(NF/'LOCK.json')
    for name in ('contract.py','build.py','facts.rs','role.rs','check.py'):
        need(sha((NF/name).read_bytes())==prev['neuron_facts/'+name])
def lexicon():
    from graph import Dictionary
    p=read(FP/'PRIOR.json')
    d=Dictionary((v,'P17',v) for v in p['nodes'].values())
    need(d.digest==p['lexicon'] and len(d.ids)==775)
    need({str(k):v for k,v in d.labels.items()}==p['nodes'])
    return d
