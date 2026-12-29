"""Read fixed hashes, AST shape and aggregate metadata. Do not import upstream programs."""
from hashlib import sha256, sha1
from pathlib import Path
import ast
import base64
import json
import sys
import zlib

BASE = Path(__file__).resolve().parent.parent
SCI = Path("research/ndu_portfolio_continuation_20261229/natural_inputs")
CORE = Path("tools/hcsn/direct_stem_20261227/upstream")
A_INDEX = "396eeefd9392a2e0c600bb7b551c4b0d09b3b52c1db30b1273314df1f2b35ab2"
B_INDEX = "86e816346b05f7636d7bb0b8de32bd7dd48e46fb62393d040b543f0c467bb9fc"
C_INDEX = "30ec7453227c4f5d74c69da56f3d9543235725c241b0c0cd70e6e9e8926b5fb1"

def need(ok,label):
    if not ok:
        raise ValueError(label)

def sha(raw):
    return sha256(raw).hexdigest()

def meta(raw):
    return dict(bytes=len(raw),sha256=sha(raw),
                blob=sha1(b"blob "+str(len(raw)).encode()+bytes([0])+raw).hexdigest())

def project(old,current,core,receipt,control):
    indices={}
    for root,code in [(old,A_INDEX),(current,B_INDEX),(core,C_INDEX)]:
        b=(root/"index.json").read_bytes()
        need(sha(b)==code,"index")
        items=json.loads(b)
        indices[root]={i['path']:i for i in (items["files"] if root==core else items)}
    bound={}
    def raw(root,name):
        obj=(root/name).read_bytes()
        row=meta(obj)
        # Unchanged auxiliary config descriptor is pinned by both experiment receipts.
        if root!=core or name.name!='config.py':
            i=indices[root][str(name)]
            need(i['size']==row['bytes'] and i['sha']==row['blob'],"indexed Git file")
        bound[str(name)]=row
        return obj
    def read(root,name):
        return json.loads(raw(root,name))

    src=control.read_bytes()
    b64=receipt.read_bytes()
    run=json.loads(zlib.decompress(base64.b64decode(b64,validate=True)))
    need(sha(src)=="a8a801d855aa2dbb0056b32c6941e7b32e12ac4394d329dfec35d3b8f47c793c","GRU control")
    need(sha(b64)=="dce5cda807cf03b970d650bf5c64b75a40e2fa6915bfcb8c87191e7ab5762491","observations")
    pilot=SCI/"pilot_v2"
    mem=SCI/"memory_v2"
    oldreg=read(old,pilot/"RUN_RECEIPT.json")
    newreg=read(current,mem/"RUN_RECEIPT.json")
    oldagg=read(old,pilot/"AGGREGATE.json")
    newagg=read(current,mem/"results/MEMORY_AGGREGATE.json")
    freeze=read(old,SCI/"MEMORY_RUN_FREEZE.json")
    oldfreeze=read(old,pilot/"FROZEN_SPEC.json")
    need(oldagg["source"]==newagg["source"]==read(old,pilot/"SOURCE_MANIFEST.json"),"all chapter bytes")
    book=newagg["source"]
    need(book["original_sha256"]==run["source"] and book["original_bytes"]==run["source_bytes"] and
         [v["sha256"] for v in book["chapters"]]==run["chapters"],"GRU and both complete chapter maps")
    need(sha((old/SCI/"MEMORY_RUN_FREEZE.json").read_bytes())==newreg["protocol_sha256"],"registration")
    need(newreg["configuration"]==freeze["configuration"] and oldreg["configuration"]==oldfreeze["configuration"],"schedule")
    need(oldreg["source_identities"]["private_input/pg11.txt"]==newreg["source_identities"]["private_input/pg11.txt"] and
         newreg["source_identities"]["private_input/pg11.txt"]["sha256"]==run["source"],"book metadata")
    need(newreg["source_identities"]==freeze["source_identities"],"v2 files")
    need(freeze["budget"]["basis"]["pilot_run_receipt_sha256"]==bound[str(pilot/"RUN_RECEIPT.json")]["sha256"],"pilot parent link")
    code={}
    def bind(run):
        sources=[]
        for name,ident in run["source_identities"].items():
            if ident["role"]=="private_original_text":
                continue
            path=Path(name).relative_to("science_repo")
            need(path.parent in (SCI,CORE) and path.suffix==".py","source path")
            body=raw(old if path.parent==SCI else core,path)
            need(sha(body)==ident["sha256"] and len(body)==ident["bytes"],"source identity")
            sources.append(path.name)
            code[path.name]=body
        return sorted(sources)
    p,m=bind(oldreg),bind(newreg)
    need(len(p)==8 and len(m)==9,"science set size")
    shared=sorted(set(p)&set(m))
    need(newagg['source_sha256']=={k:sha(code[k]) for k in m if k not in ('config.py','model.py')},"summary sources")
    need(oldagg['frozen_hcsn_source_sha256']=={k:sha(code[k]) for k in ('config.py','model.py')},"pilot pins")
    for r in newagg['runs']:
        need(r['profile_configuration']['identity']['upstream_sha256']==oldagg['frozen_hcsn_source_sha256'],"per-arm pins")
        need([x["lag_tokens"] for x in r["probe"]["lags"]]==[0,16,32,64,128,256],"six lags")
        need(all(x['suffix_target_bytes']==16 for x in r["probe"]["lags"]),"suffix length")
    need(newagg["profiles"]==freeze["profile_order"] and oldagg["completed"] and newagg["execution_passed"],"completed")
    def calls(source,fn,obj):
        node=next(f for f in ast.parse(source).body if isinstance(f,ast.FunctionDef) and f.name==fn)
        return [n.lineno for n in ast.walk(node) if isinstance(n,ast.Call) and ast.unparse(n.func)==obj]
    pairs=[("train_text.py","train_arm","np.random.default_rng"),("train_text.py","train_arm","sample_batch"),
           ("corpus.py","sample_batch","rng.integers"),("train_memory.py","main","train_arm"),
           ("train_text.py","train_arm","torch.optim.AdamW"),("train_text.py","train_arm","optimizer.step"),
           ("control435.py","trial","np.random.default_rng"),("control435.py","trial","rng.integers")]
    code["control435.py"]=src
    sites={}
    for filename,fn,obj in pairs:
        hits=calls(code[filename],fn,obj)
        need(len(hits)==1,"unique call site")
        sites.setdefault(filename,{})[obj]=hits[0]
    nodes=ast.walk(ast.parse(code['train_memory.py']))
    flags=[x for x in nodes if isinstance(x,ast.keyword) and x.arg=="same_seed_window_stream_across_profiles"]
    need(len(flags)==1 and isinstance(flags[0].value,ast.Constant) and flags[0].value.value is True,"flag literal")
    def rows(root,log,entries,reg,config):
        records=[json.loads(line) for line in raw(root,log).splitlines()]
        c={k.replace("-","_"):v for k,v in reg["configuration"].items()}
        need({**c,"source_sha256":book["original_sha256"]}==config,"aggregate protocol")
        need(reg["all_passed"] and len(entries)==3,"execution count")
        events=[e for e in records if e["event"]=="validation"]
        hist=[]
        for e in entries:
            steps=[v["step"] for v in e["validation_history"]]
            need(steps==list(range(0,c["steps"]+1,c["eval_every"])),"validation cadence")
            for v in e["validation_history"][1:]:
                hist.append((e['arm'],e['seed'],v['step'],v['validation']['nll_nats_per_byte']))
            need(e['train_token_updates']==c['steps']*c['batch']*c['length'],"reported exposure")
            need(e["seed"]==int(c["seeds"]),"seed")
        need(hist==[(v["arm"],v["seed"],v["step"],v["nll"]) for v in events],"logged cadence")
        return dict(steps=c['steps'],seed=int(c["seeds"]),lr=c["lr"],batch=c["batch"],length=c["length"],
                    eval_every=c["eval_every"],arms=[e['arm'] for e in entries],
                    selected=[e['selected_step'] for e in entries],reported_updates=[e['train_token_updates'] for e in entries],
                    log_keys=sorted({k for e in records for k in e}),logged_updates_with_scores=len(hist),
                    training_record_fields=sorted({k for e in entries for k in e}))
    a=rows(old,pilot/'logs/training.stdout.log',oldagg["runs"],oldreg,oldagg["config"])
    b=rows(current,mem/'logs/memory.stdout.log',[r['training'] for r in newagg["runs"]],newreg,newagg["configuration"])
    need('environment' not in newagg and 'numpy' not in newreg and 'torch' not in newreg,'environment availability')
    return dict(registry_heads=['053dbe922586b209f1949edb37f77d9e6b70aa3d','fafda0b3fd1d593c5483574316be414ce3ef801f'],
                sources=bound,python_shared=shared,python_pilot=p,python_memory=m,sites=sites,
                literal_shared_stream_flag_line=flags[0].lineno,
                pilot=a,memory=b,pilot_environment=oldagg['environment'],
                memory_environment=dict(python=newreg['python'],numpy=None,torch=None),
                book={k:book[k] for k in ['chapters','splits','original_sha256','original_bytes']},
                control=dict(sha256=sha(src),receipt=sha(b64),numpy=run["numpy"],
                             arms=[{k:r[k] for k in ('spec','starts','visits','selected')} for r in run["runs"]]))

if __name__=="__main__":
    paths=[BASE/'local396',BASE/'local420',BASE/'local359',BASE/'recap435/control435.b64',BASE/'work435/control435.py']
    print(json.dumps(project(*(list(map(Path,sys.argv[1:])) or paths)),sort_keys=True,indent=2))
