"""Read-only saved NPZ/journal reconciliation; imports no scientific module."""
import collections,hashlib,json,math,pathlib,re,struct,sys,time,zipfile
import numpy as np
ROOT=pathlib.Path("/home/qian-qi/work/ndu-optional-originals-recovery-29c21622-20261225/originals")
OUT=pathlib.Path("/home/qian-qi/work/ndu-optional-originals-audit-29c21622-20261225")
DATA=ROOT/"science/data"
started=time.monotonic()
def emit(name,value):
    with (OUT/name).open("x",encoding="utf-8") as f:json.dump(value,f,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False);f.write("\n")
files=json.loads((ROOT/"science/FILE_MANIFEST.json").read_bytes())["files"]
journal=[json.loads(line) for line in (DATA/"journal.jsonl").read_text().splitlines()]
result=json.loads((DATA/"RESULT.json").read_bytes())
cache={};inventory=[];array_counts=collections.Counter();types=collections.Counter()
def load(path):
    if path.name in cache:return cache[path.name]
    with zipfile.ZipFile(path) as z:assert z.testzip() is None
    with np.load(path,allow_pickle=False) as f:a={k:f[k] for k in f.files}
    arrays=[]
    for k,v in a.items():
        assert not v.dtype.hasobject and v.dtype.fields is None
        assert np.isfinite(v).all()
        arrays.append({"key":k,"shape":list(v.shape),"dtype":v.dtype.str,"bytes":v.nbytes})
        array_counts[v.dtype.str]+=1
    if "typed_tree_json" in a:
        tree=json.loads(a.pop("typed_tree_json").tobytes());used=[]
        def visit(x):
            if not isinstance(x,dict):return x
            if "array" in x:
                v=a[x["array"]];used.append(x["array"])
                assert v.dtype.str==x["dtype"] and list(v.shape)==x["shape"]
                return v
            if "binary64_le" in x:
                v=struct.unpack("<d",bytes.fromhex(x["binary64_le"]))[0];assert math.isfinite(v);return v
            if "dataclass" in x:
                types[x["dataclass"]]+=1
                return {"__class__":x["dataclass"],**{k:visit(v) for k,v in x["fields"].items()}}
            if "tuple" in x:return tuple(visit(v) for v in x["tuple"])
            if "list" in x:return [visit(v) for v in x["list"]]
            if "dict" in x:return {k:visit(v) for k,v in x["dict"].items()}
            raise ValueError("Unknown retained typed node")
        item=visit(tree);assert sorted(used)==sorted(a)
        typed=True
    else:item=a;typed=False
    cache[path.name]=item
    inventory.append({"path":path.name,"typed":typed,"arrays":arrays})
    return item
for path in sorted(DATA.glob("*.npz")):load(path)
assert len(cache)==3738
scopes={};matched=set();kinds=collections.Counter();typed_forward=0
state_summary={"checked":0,"maximum_mass_residual":0.,"minimum_probability":1.,"boundary_min":math.inf,"boundary_max":-math.inf}
def flat(state):
    assert isinstance(state,dict) and state["__class__"].endswith(".State")
    return np.concatenate([state[k].reshape(2,-1) for k in ("boundary","active","age","escape")],axis=1)
def state_check(value):
    assert value.dtype==np.float64 and value.shape==(2,400) and np.isfinite(value).all()
    boundary=value[:,:8];active=value[:,8:328].reshape(2,8,40);age=value[:,328:392].reshape(2,8,8);escape=value[:,392:]
    residual=max(abs(math.fsum([*(float(x) for x in active[i,j]),*(float(x) for x in age[i,j]),float(escape[i,j])])-1) for i in range(2) for j in range(8))
    low=min(float(active.min()),float(age.min()),float(escape.min()))
    assert residual<=1e-9 and low>=-2e-14
    state_summary["checked"]+=1;state_summary["maximum_mass_residual"]=max(state_summary["maximum_mass_residual"],residual)
    state_summary["minimum_probability"]=min(state_summary["minimum_probability"],low)
    state_summary["boundary_min"]=min(state_summary["boundary_min"],float(boundary.min()))
    state_summary["boundary_max"]=max(state_summary["boundary_max"],float(boundary.max()))
for i,row in enumerate(journal):
    assert row["sequence"]==i
    phase=row["phase"]
    if phase=="before_call":
        scope=row["scope"];c=scopes.setdefault(scope,collections.Counter())
        assert row["entered_before"]==dict(c)
        after=journal[i+1]
        assert after["phase"]=="returned_call"
        for k in ("kind","label","scope"):assert after[k]==row[k]
        c[row["kind"]]+=1
        assert after["entered"]==dict(c) and after["completed"]==dict(c)
        original=after["original"];name=original["path"];expected=files["data/"+name]
        assert original["bytes_retained"] is True and original["status"]=="returned_bytes_fsynced_and_readback_verified"
        assert original["bytes"]==expected["bytes"] and original["sha256"]==expected["sha256"]
        assert name not in matched;matched.add(name);kinds[row["kind"]]+=1
        value=cache[name]
        if row["kind"] in ("initial_state","qvi_step"):
            state=value if row["kind"]=="initial_state" else value["state"]
            v=flat(state);state_check(v);typed_forward+=1
            following=journal[i+2]
            assert following["phase"]=="before_array_write"
            diag=cache[following["path"]]
            assert np.array_equal(v,diag["state"])
            if row["kind"]=="qvi_step":
                for key in ("observations","drive","target","velocity","events"):
                    assert np.array_equal(value[key],diag[key])
    elif phase=="before_array_write":
        after=journal[i+1];name=row["path"]
        assert after["phase"]=="retained_arrays" and after["path"]==name
        expected=files["data/"+name]
        assert after["bytes"]==expected["bytes"] and after["sha256"]==expected["sha256"]
        assert name not in matched;matched.add(name)
        value=cache[name];assert set(row["keys"])==set(value)
        if "state" in value and isinstance(value["state"],np.ndarray) and value["state"].shape==(2,400):state_check(value["state"])
assert matched==set(cache)
assert dict(kinds)==result["counts"]["entered"]==result["counts"]["completed"]
def get(suffix):
    names=[name for name in cache if name.endswith(suffix)]
    assert len(names)==1,(suffix,names)
    return cache[names[0]]
carry=[]
fullscopes=[name for name,c in scopes.items() if c.get("gate")==1]
assert len(fullscopes)==29
for scope in fullscopes:
    parent=get("_"+scope+"_parent_tick15.npz")["state"]
    for child in (0,1):
        current=get("_"+scope+"_child"+str(child)+"_initial.npz")["state"]
        assert np.array_equal(parent,current)
        carry.append({"scope":scope,"child":child,"same_400_words":800})
assert scopes["target_only_scoring"]=={"terminal":3,"implicit":2}
refusals=[{k:v for k,v in x.items() if k not in ("sequence","phase")} for x in journal if x["phase"]=="returned_refusal_before_assert"]
assert refusals==result["refusals"] and len(refusals)==18
assert all(not row["entered"] and not row["completed"] for row in refusals)
summary={"audit_kind":"read-only saved NPZ/journal; zero scientific-source imports or model calls",
"python":sys.version,"numpy":np.__version__,"npz_files":len(cache),
"typed_return_files":sum(x["typed"] for x in inventory),
"diagnostic_npz_files":sum(not x["typed"] for x in inventory),
"all_internal_npz_crc_pass":True,"all_arrays_finite_no_object_dtype":True,
"array_count":sum(array_counts.values()),"array_dtype_counts":dict(array_counts),"typed_class_counts":dict(types),
"journal_events":len(journal),"all_call_intents_and_completed_returns_reconciled":True,
"call_counts":dict(kinds),"scopes":{k:dict(v) for k,v in scopes.items()},
"typed_physical_state_checks":typed_forward,"state_summary":state_summary,
"carry_edges_same_words":len(carry),"carry_word_comparisons":len(carry)*800,
"target_perturbation_completed_calls":dict(scopes["target_only_scoring"]),
"before_call_refusals":len(refusals),
"work_recalculation":{"graphs":len(fullscopes),"contexts":2,"complete_graph_units":57,"independent_static_units":19,
"actual_abstract_enumeration_work":2*(len(fullscopes)*57+19),
"forward_tick_examples":2*kinds["qvi_step"],"reverse_tick_examples":2*16*kinds["qvi_reverse"]},
"readonly_seconds":time.monotonic()-started}
for k,v in summary["work_recalculation"].items():
    if k in result:assert result[k]==v
emit("FULL_NPZ_JOURNAL_INVENTORY.json",{"summary":summary,"npz_inventory":inventory,"carry":carry})
emit("NPZ_JOURNAL_SUMMARY.json",summary)
keymeta={}
for suffix in ("_static_bypass_shared_reverse_return.npz","_shared_stop_reverse_shared_reverse_return.npz",
"_shared_stop_reverse_complete_optional_reverse.npz","_base_parent_return.npz","_base_query_return.npz"):
    value=get(suffix)
    keymeta[suffix]={k:{"shape":list(v.shape),"dtype":v.dtype.str} if isinstance(v,np.ndarray) else type(v).__name__ for k,v in value.items()}
emit("ENDPOINT_LAYOUT.json",keymeta)
print(json.dumps({"summary":{k:v for k,v in summary.items() if k!="scopes"},"endpoint_layout":keymeta},sort_keys=True))
