"""Original frozen integer functions, with a counted reference step and selector."""
import ast
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/"frozen_sources"
Q=1<<24
COHORTS={"E":("a10","goog200","hyndsight","ldeaths","maxtemp","wmurders"),
         "F":("elecequip","gtemp_both","jcars","livestock","qgas","woolyrnq")}

def check(condition,message):
    if not condition:
        raise ValueError(message)

def same(actual,expected,message):
    check(actual==expected,message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()

def save(path,obj):
    check(not path.exists(),"output exists: "+path.name)
    path.write_bytes(encode(obj))

def verify_sources():
    for item in json.loads((ROOT/"FETCHED_SOURCES.json").read_text()):
        raw=(ROOT/item["relative_path"]).read_bytes()
        same(digest(raw),item["sha256"],"source SHA256 "+item["name"])
        same(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
             item["git_blob"],"source Git blob "+item["name"])

def definitions(path,names,namespace):
    parsed=ast.parse(path.read_text())
    selected=[node for node in parsed.body if isinstance(node,ast.FunctionDef) and node.name in names]
    same({node.name for node in selected},set(names),"source functions")
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),"exec"),namespace)

def constant(path,name):
    parsed=ast.parse(path.read_text())
    assignment=next(node for node in parsed.body if isinstance(node,ast.Assign)
                    and any(isinstance(target,ast.Name) and target.id==name for target in node.targets))
    return ast.literal_eval(assignment.value)

def load_system():
    import csv
    verify_sources()
    ns={"Q":Q,"H":128*Q,"W":4096,"DELAYS":(1,4),"MAX":(1<<64)-1,"S":1<<32,
        "F":Fraction,"Fraction":Fraction,"require":check,"same":same,"csv":csv,"sha256":hashlib.sha256,
        "STEPS":constant(SOURCE/"coupled.py","STEPS"),"GRID":constant(SOURCE/"coupled.py","GRID"),
        "BASE":constant(SOURCE/"coupled_inputs.py","BASE"),"ANCHORS":(0,2,4,7)}
    definitions(SOURCE/"swap.py",("clip",),ns)
    definitions(SOURCE/"eligibility_sources.py",("read",),ns)
    definitions(SOURCE/"coupled_int.py",
                ("trunc","nearest","valid","exact","signal","jacobian","heads","residual","feedback","update"),ns)
    definitions(SOURCE/"coupled.py",("score",),ns)
    definitions(SOURCE/"lineage.py",("improves","partitions","slots","fit_parent","average","compare"),ns)
    return SimpleNamespace(**ns)

class ReferenceStep:
    def __init__(self,system):
        self.system=system
        self.calls=0
    def __call__(self,*args):
        check(self.system.valid(args),"coupled integer domain")
        self.calls+=1
        return self.system.exact(*args)

class ReferenceChoice:
    def __init__(self,system):
        self.system=system
        self.calls=0
        self.rounding=0
    def choose(self,options,mode):
        selected,old=options[0]
        changes=0
        for code,new in options[1:]:
            a,b=[tuple(int(z*(1<<32)) for z in values) for values in (old,new)]
            check(mode in (0,1) and all(0<=value<=1<<41 for value in (*a,*b)),"selector domain")
            win=self.system.improves(a,b,mode)
            self.calls+=1
            self.rounding+=int(win!=self.system.improves(old,new,mode))
            if win:
                selected,old=code,new
                changes+=1
        return selected,changes

def read_source(system,name):
    seq,meta=system.read(ROOT/"data/raw",name+"_ts")
    expected=json.loads((SOURCE/"lineage_inputs.json").read_text())[name]
    same(meta["sha256"],expected,"original source "+name)
    return seq,meta
