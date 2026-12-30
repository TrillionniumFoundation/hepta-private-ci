"""Two independent archives, four panels. Gold root labels are scored after readout."""
import re,sys,json,zipfile
from hashlib import sha256
from pathlib import Path
import numpy as np
from . import alarm_cell as c, bind_cell as b, bind_eval as be, massive_cell as m, massive_eval as e, peer_eval as r
from .scale_replay import require

HERE=m.HERE
ARCHIVES={"mtop.zip":"0c086500aed2ed48d3df383c91664b152e4a46e2adef6a635fa16d508ebaec0b",
"TOPv2_Dataset.zip":"e73a13eb32f67f69c630abde549fa153f288564e2703b71492f04cb59b2cae13"}
NAMES=("CREATE_ALARM","DELETE_ALARM","GET_ALARM")
ARMS=("parent","main","alarm","hand","strong","loose","rotated","feedback")
PANELS=("mtop_en","mtop_es","mtop_fr","topv2_en")


def read(root,panel):
    require(panel in PANELS,"unknown panel")
    lang=panel[-2:]
    t=panel.startswith("topv2")
    name="TOPv2_Dataset.zip" if t else "mtop.zip"
    require(sha256((root/name).read_bytes()).hexdigest()==ARCHIVES[name],"changed source")
    texts=[]
    raw=[]
    sizes={}
    with zipfile.ZipFile(root/name) as archive:
        paths=sorted(x for x in archive.namelist() if x.endswith("_test.tsv")) if t else ["mtop/"+lang+"/test.txt"]
        require(len(paths)==(8 if t else 1),"source count")
        for path in paths:
            lines=archive.read(path).decode("utf-8-sig").splitlines()
            if t:
                columns=lines.pop(0).lower().split("\t")
                require(len(columns)==3 and "utterance" in columns[1] and "parse" in columns[2],"header")
            sizes[path]=len(lines)
            for line in lines:
                f=line.split("\t")
                require(len(f)==(3 if t else 8),"row format")
                texts.append(f[1] if t else f[3])
                raw.append((f[0],f[2],None) if t else (f[4],f[6],f[1]))
    require(len(raw)>0 and len(raw)==sum(sizes.values()),"denominator")
    return lang,texts,raw,sizes


def gold(items):
    y=[]
    sub=[]
    roots={}
    for domain,logical,declared in items:
        mo=re.match(r"^\s*\[\s*IN:([A-Za-z0-9_]+)",logical)
        require(mo is not None,"missing root")
        intent=mo.group(1).upper()
        if declared is not None:
            require(declared.upper().removeprefix("IN:")==intent,"two root fields disagree")
        alarm="ALARM" in domain.upper() or "ALARM" in intent
        y.append(int(c.INDEX[NAMES.index(intent)]) if intent in NAMES else -1)
        sub.append(alarm)
        if alarm:
            roots[intent]=roots.get(intent,0)+1
    require(set(NAMES)<=roots.keys(),"missing class")
    return np.array(y),np.array(sub),roots


def predict(lang,texts,cfg,w,proof):
    rules=m.Matcher(m.content()[0])
    rows=[]
    bind=[]
    guard=[]
    for s in texts:
        rows.append(rules.active(lang,s))
        bind.append(b.match(lang,s)[1])
        guard.append(c.flags(lang,s))
    base=np.array([w[v].sum(axis=0) for v in rows])
    direct=np.array([c.rules(v) for v in guard])
    decision={"rules":direct,"none":np.full(len(texts),-1)}
    addr=np.array(bind)
    local=np.array([c.extra()[v].sum(axis=0) for v in guard])
    require(np.array_equal(local[:,0]>0,[any(i%10==0 for i in v) for v in guard]),"presence")
    for key in ARMS:
        a=cfg[key]["alpha"]
        score=base.copy()
        use=addr>=0
        score[use]+=b.extra(a)[addr[use]]
        generic=be.hia(score)
        decision[key]=np.where(np.isin(generic,c.INDEX),generic,-1)
        if key in ("parent","main"):
            z=score+local[:,2:]
            event=(local[:,0]>=5)&(local[:,1]==0)
            choice=be.hia(z)
            decision["guard_"+key]=np.where(event&np.isin(choice,c.INDEX),choice,-1)
            if key=="main":
                tab=c.table(w,a,True)
                require(m.c.fingerprint(tab)==proof["active"],"wrong table")
                for i,ids in enumerate(rows):
                    v=ids+([946+bind[i]] if bind[i]>=0 else [])+[982+j for j in guard[i]]
                    exact=tab[v].sum(axis=0)
                    require(np.array_equal(exact[2:],z[i]) and np.array_equal(exact[:2],local[i,:2]),
                            "head disagrees with readback")
    seals={k:m.c.fingerprint(v) for k,v in decision.items()}
    print(sha256(json.dumps(seals,sort_keys=True).encode()).hexdigest(),file=sys.stderr,flush=True)
    return decision,seals


def outcome(y,sub,q):
    require(len(y)>0 and np.isin(q,[-1,*c.INDEX]).all(),"bad service")
    as_four=lambda a:np.select([a==v for v in c.INDEX],[0,1,2],default=3)
    table=np.bincount(as_four(y)*4+as_four(q),minlength=16).reshape(4,4)
    good=int(table.trace()-table[3,3])
    wrong=int(table[:3,:3].sum()-good)
    outside=int(table[3,:3].sum())
    other=sub&(y<0)
    return dict(table=table.tolist(),correct=good,wrong=wrong,unanswered=int(table[:3,3].sum()),
             outside=outside,utility=good-6*(wrong+outside),unavailable=int(other.sum()),
             unavailable_sent=int((other&(q>=0)).sum()))


def grade(y,sub,pred,idx):
    score={k:outcome(y[idx],sub[idx],z[idx]) for k,z in pred.items()}
    old,transfer,main=(score[k] for k in ("parent","alarm","guard_main"))
    g=main["correct"]
    positive=int(((y>=0)&idx).sum())
    deliver=g+main["wrong"]+main["outside"]
    transfer_ok=(transfer["utility"]>old["utility"] and transfer["correct"]>=old["correct"]
                 and transfer["outside"]<=old["outside"])
    gates=dict(recall=positive>0 and g*5>=3*positive,precision=deliver>0 and g*20>=19*deliver,
               useful=main["utility"]>0,controls=all(main["utility"]>score[k]["utility"]
                for k in ("parent","strong","guard_parent","rules")))
    return dict(n=int(idx.sum()),positive=positive,scores=score,transfer=transfer_ok,
                specialist=all(gates.values()),gates=gates)


def run(root,dev,audit,final,vm):
    for line in (HERE/"ALARM_FROZEN.sha256").read_text().splitlines():
        h,f=line.split()
        require(sha256((HERE/f).read_bytes()).hexdigest()==h,"changed "+f)
    proof=json.loads((HERE/"alarm_physical.json").read_bytes())
    require(be.lock(vm)==proof["lock"] and proof["old"]==proof["back"]!=proof["new"]==proof["replay"] and
            proof["max_error"]<.25 and proof["act"]["count"]==129,"physical")
    a=json.loads((HERE/"bind_plan.json").read_bytes())["settings"]
    w=m.content()[1]
    past={lang:{m.normalize(lang,s) for path,loader in ((dev,e.inputs),(audit,r.inputs),(final,be.inputs))
                for s in loader(path,lang)[1]} for lang in c.LANG}
    m.c.allow.cache_clear()
    records={}
    for k in PANELS:
        lang,texts,meta,sizes=read(root,k)
        pred,seals=predict(lang,texts,a,w,proof)
        fresh=np.array([m.normalize(lang,s) not in past[lang] for s in texts])
        records[k]=(pred,seals,meta,sizes,fresh)
    out={}
    for k,(pred,seals,meta,sizes,fresh) in records.items():
        y,sub,roots=gold(meta)
        out[k]=dict(files=sizes,roots=roots,seals=seals,
                  all=grade(y,sub,pred,np.ones(len(y),bool)),fresh=grade(y,sub,pred,fresh))
    return dict(frozen=sha256((HERE/"ALARM_FROZEN.sha256").read_bytes()).hexdigest(),panels=out,
               hia=m.c.allow.cache_info().misses,production=False,device_actions=0,
               passed={g:all(o[s][g] for o in out.values() for s in ("all","fresh"))
                       for g in ("specialist","transfer")})


if __name__=="__main__":
    print(json.dumps(run(*(Path(v) for v in sys.argv[1:])),sort_keys=True))
