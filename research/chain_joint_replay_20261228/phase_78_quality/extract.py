"""Project fixed historical scores into anonymous within-file counts. No predictor is imported."""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,json,os,re,subprocess,sys

PINS={"a/result.json":"4bfee5892560f3ccd3b14209c87c269d1f9282427489e2188a31ae87cffec2ef","b/README.md":"079698cac50939d2eb6181082f9f8a0e8d2bca3d1d63929899dcddc9e6106985","b/operator61.py":"e1ea0ea421b036bc41066d31d539fed86921a9f00c7b6d1a12405ad9503f60b7","b/reproduce.py":"396c6b52aacb9e1686a71024f507835edcd8e2078b7f85a1f72339e7f027e92c","b/verify.py":"a789ea6f965a2d25e99133c75bb7c029717826f9572dc5a0a0ac30b2848d9a4b","b/evaluation_a.json":"3f1539561faa72bdeed4a2f32f9de091853ff0ef90a8f00e05fe6412a9428092","b/evaluation_b.json":"4f72af92d4a04633564bd2e78b1843d4901bd8bcffaf718c6c60e74e13680e08","b/consumer.json":"fce99bef127ff2c1cc3d5eb79c133383b690c463772636922dead6d0da4c6545","b/labels.json":"17a1eb5ffce35c0dbfef4214b83c1020aeed06593ea6fb820ca2c4fcb895d102","b/predictions.json":"69851594ee6608982344d22f6623dd680f073c374ac6d7529d8e64f1538d10a6","b/scores.json":"e56ce92c71aea77e705d6f77dca14f3173d6ac08199426fa732702df0bc2054b","b/result.json":"9d7c1a913cb2b5bf587e85cf66f5bfa4fd95546d098c7b7e940d33fff91ddbac","c/README.md":"611e4e537552a004f0377379686ce83f519fc46cc01e32c1c4171718f6f18136","c/frozen63.py":"65387acb56c9017a9cefed608f4a378f0b8884ffa7e910f1e1559c8d888b3120","c/verify.py":"1c1bae23979815a8aad7319987ccd2dc062d7692de70f046ac9a9eeaf1e03a09","c/truth.json":"b22eaf0ea48a27e40bfc07cb4c9d02f03c3840d655dc00dfb27df3b7ecc8f612","c/report.json":"48642f33c210641c2c7d8c45bee3a72a1a0314b5b76d3d769de1d2c5401e9f3d","c/forecast.json":"21d2ea9b5eccb33aef323548b1898041d271fa8e70a291a9d50a59b985f37df7","c/result.json":"6812b0604b0809175cd3e8e66e75e04e47a828e04a30c881514e984516ebee0c"}
ROOTS={"a":"research/chain_joint_replay_20261228/phase_47_model/","b":"research/chain_joint_replay_20261228/phase_61_incremental/","c":"research/chain_joint_replay_20261228/phase_63_test_sources/"}
PRIVATE="913e5f343c7c651aaea54af9e0f5a807a2adec83"
MAIN="6f9c1d5adba582098378573a56cee66a112c15ec"
PUBLIC="878b8f9bbdd03b642ff9745283126232fa83210e"
TREE="e8c27b7b1dc739044b3caece4ee346994e826513"
INVENTORY="e766e17c0b85a79066f09ba609beca4439e91bc66b3039fa7b10f3b00fa0b390"
LABELS=("M00","M04","M10")
PRIMARY=("quadratic3","lexical3")
PAIRS=(PRIMARY,("quadratic3","mixture3"),("quadratic3","pooled"),("quadratic3","best_single"),
       ("quadratic3","candidate"),("mixture3","lexical3"),("candidate","best_single"),("candidate","pooled"),
       ("quadratic2","quadratic1"),("quadratic3","quadratic2"),("lexical2","lexical1"),("lexical3","lexical2"))
def need(ok,why):
    if not ok:
        raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def git(repo,*args):
    env=dict(os.environ,GIT_NO_LAZY_FETCH="1",GIT_ALLOW_PROTOCOL="",GIT_TERMINAL_PROMPT="0",
             GIT_OPTIONAL_LOCKS="0",GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.run(["git","-c","protocol.allow=never",*args],cwd=repo,env=env,capture_output=True,
                          check=True,timeout=30).stdout

def census(chain,inv):
    need(sha(inv)==INVENTORY and git(chain,"rev-parse",PUBLIC+"^{tree}").strip().decode()==TREE,"public tree")
    packages=[(p["module"],p["path"]) for p in json.loads(inv)["packages"] if p["module"] in LABELS]
    rows=git(chain,"ls-tree","-r","-z",PUBLIC,"--",*[p for m,p in packages]).split(b"\0")
    census={}
    for row in rows:
        if not row:
            continue
        identity,raw=row.split(b"\t",1)
        name=raw.decode()
        if name.endswith(".rs") and ("/tests/" in name or name.endswith("/tests.rs")):
            i,=[i for i,(label,p) in enumerate(packages) if name.startswith(p+"/")]
            key=sha(raw)
            need(key not in census,"one source package")
            census[key]=(i,LABELS.index(packages[i][0]),identity.split()[2].decode())
    need(len(census)==len({o for i,m,o in census.values()})==88,"88 distinct whole-file Git blobs")
    return census,[p.split("/")[-1] for label,p in packages]

def collapse(groups,hits,source):
    need(len({len(x) for x in hits.values()})==1,"arm size")
    outputs=[]
    for key,ix in sorted(groups.items()):
        counts=[]
        for left,right in PAIRS:
            a,b=hits[left],hits[right]
            n=sum(a[i] and b[i] for i in ix)
            w=sum(a[i] and not b[i] for i in ix)
            l=sum(not a[i] and b[i] for i in ix)
            counts.append([n,w,l,len(ix)-n-w-l])
        outputs.append([*source[key],len(ix),counts])
    return {"arm_hits":{k:sum(v) for k,v in hits.items()},"files":outputs,
            "distinct_hit_vectors":len({tuple(v) for v in hits.values()})}

def project(get,inv,chain):
    raw={k:get(k) for k in PINS}
    need(all(sha(b)==PINS[k] for k,b in raw.items()),"historical inputs")
    def data(k):
        return json.loads(raw[k+".json"])
    earlier=data("a/result")
    need([earlier[k] for k in ("n","both","composed_only","expert1_only","neither")]==[190,118,1,7,64],"old denominator")
    old=data("b/predictions")
    labels=data("b/labels")
    history=data("b/scores")
    reference=data("b/result")
    need(old["source"]==PUBLIC and old["training_sizes"]==[540,465,371] and old["file_counts"]==[57,56,54]
         and not history["future_window"] and history["decision"]=="NO_UPDATE","same development cohort")
    groups=defaultdict(list)
    hits=defaultdict(list)
    ordered=[]
    truth=[]
    source={}
    for i,(partition,n,files) in enumerate((("evaluation_a",317,28),("evaluation_b",120,29),("consumer",347,30))):
        q=data("b/"+partition)
        need(len(labels[partition])==len(q["rows"])==n and len({row[1] for row in q["rows"]})==files,"split")
        for (task,cluster,row),label in zip(q["rows"],labels[partition],strict=True):
            need(type(label) is int and 0<=label<=2 and all(type(b) is bool for b in row),"published scores")
            k=(i,cluster)
            need(source.setdefault(k,(i,label))==(i,label),"file label")
            groups[k].append(len(ordered))
            ordered.append(task)
            truth.append(label)
            for arm,ok in zip(q["columns"],row,strict=True):
                hits[arm].append(ok)
    need(len(set(ordered))==len(ordered)==784 and len(groups)==87 and sha(canonical(ordered))==old["order"],"history identity")
    for arm,steps in old["curves"].items():
        need(len(steps)==3,"repeated generations")
        for i,row in enumerate(steps):
            need(row["generation"]==i+1 and row["n"]==sum(old["training_sizes"][:i+1]),"training prefixes")
            hits[arm+str(i+1)]=[pred==y for pred,y in zip(row["prediction"],truth,strict=True)]
    before=collapse(groups,hits,source)
    need(before["arm_hits"]==reference["correct"],"history scores")
    mapping,packages=census(chain,inv)
    new=data("c/forecast")
    test=data("c/truth")
    official=data("c/report")
    need(new["origin"]==PINS["b/predictions.json"]==history["prediction_pin"] and
         official["forecast"]==PINS["c/forecast.json"] and official["independent"] is False and
         official["release"]=="NO_UPDATE" and (new["primary"],new["reference"])==PRIMARY,"no change of candidate")
    need(new["metadata"]=={"files_considered":88,"distinct":742,"previous":187,"cross_file":9,"retained":546},"dedup summary")
    need(len(test)==546 and len(new["predictions"])==20,"new order")
    groups=defaultdict(list)
    src={}
    for i,(key,lab) in enumerate(test):
        need(key in mapping and type(lab) is int and mapping[key][1]==lab,"file path tag")
        groups[key].append(i)
        src[key]=mapping[key][:2]
    need(len(groups)==85,"active paths")
    hits={}
    for name,c in new["predictions"].items():
        need(all(type(v) is int and 0<=v<3 for v in c),"bounded class")
        hits[name]=[z[-1]==v for z,v in zip(test,c,strict=True)]
    after=collapse(groups,hits,src)
    need(all(v==official["metrics"][k]["n"] for k,v in after["arm_hits"].items()),"latest scores")
    need(hits["best_single"]==hits["expert1"] and new["predictions"]["best_single"]==new["predictions"]["expert1"],"control alias")
    return {"private":PRIVATE,"main_checked_separately":MAIN,"public":PUBLIC,"tree":TREE,"inventory_sha256":INVENTORY,
            "pin_set_sha256":sha(canonical(PINS)),"query_digest_only":new["queries"],"filters_reported":new["metadata"],
            "training_increments":old["training_sizes"],"training_file_increments":old["file_counts"],
            "historical_190":[118,1,7,64],"packages":packages,"source_file_counts":[sum(i==k for i,m,o in mapping.values())
                for k in range(len(packages))],"source_distinct_blobs":len({o for _,_,o in mapping.values()}),
            "pairs":list(PAIRS),"history":before,"later":after}

if __name__=="__main__":
    need(len(sys.argv)==3,"extract.py PRIVATE_GIT PUBLIC_GIT")
    p,q=map(Path,sys.argv[1:])
    def get(k):
        return git(p,"show",PRIVATE+":"+ROOTS[k[0]]+k[2:])
    inv=git(q,"show",PUBLIC+":config/portability-inventory-v1.json")
    print(canonical(project(get,inv,q)).decode())
