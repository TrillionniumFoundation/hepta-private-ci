"""Freeze eligibility without interpreting answer_value. Public output consists of aggregates."""
from collections import Counter
from pathlib import Path
import sys,json,re,unicodedata
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import (SOURCE,SIZE,MAIN,ARMS,sha,need,lock,paths,pack,display,verified,put,read_fixed)
from prior import old
from quantity_external.rules import Registry,feature,family,scalar,eligible,convert
from quantity_chain.binding import normal,locate
from quantity_chain.page import Reject

def text(s):return convert(unicodedata.normalize("NFKC",s)).strip()

def clean(q):
    if type(q) is not str or not q.strip():return "missing"
    if len(q)>1400 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd]",q):return "malformed"
    z=text(q)
    if not re.search("[一-龥]",z):return "no_han"
    if not feature(q)[0][0]:return "empty"
    if re.search(r"答案|解析|答[:：]|【解|解答|解[:：]|正确(选项|选[项出]|的是[A-H])|"
                 r"标准答|answer|solution|\\boxed\b|<script|https?://|data:|"
                 r"(?i:output|system|assistant)\s*[:：]|忽略.{0,8}(?:指令|规则|问题)",z,re.I):return "answer_or_instruction"
    if re.search(r"(?:^|\W)A\s*[、:.)].*?(?:^|\W)B\s*[、:.)]|"
                 r"\(A\).*?\(B\)|选项\s*[A-H]\b|[A-H]项(?:正确|错误)",z,re.S):return "embedded"
    return None

def choices(seq):
    # Never give any answer option or its position to a solver.
    if type(seq) is not list:return None
    flat=[]
    for row in seq:
        if type(row) is dict:flat.append(row)
        elif type(row) is list:flat.extend(row)
        else:return None
    if not 2<=len(flat)<=12:return None
    out={}
    for e in flat:
        if type(e) is not dict:return None
        k=e.get("aoVal")
        t=e.get("content")
        if type(k) is not str or not re.fullmatch("[A-Z]",k.strip()) or k.strip() in out:return None
        z=scalar(t)
        if z is None:return None
        out[k.strip()]=z
    if len(set(x[1] for x in out.values()))!=1 or len(set(x[0] for x in out.values()))!=len(out):return None
    return {k:z[0] for k,z in out.items()}

def rows(folder,labels=False):
    body=read_fixed(folder,SOURCE["files"][1])
    records=[]
    for raw in body.decode("utf-8-sig").splitlines():
        if not raw.strip():continue
        r=json.loads(raw)
        need(type(r) is dict,"row type")
        # Analysis is never a field of a projected row.
        keys=["problem","qid","queId","qtype","answer_option_list"]
        if labels:keys.append("answer_value")
        records.append({k:r.get(k) for k in keys})
    need(len(records)==SIZE,"count")
    return records,sha(body)

def examples(folder):
    card=read_fixed(folder,SOURCE["files"][0]).decode()
    tokens,reuse=set(),[]
    for m in re.finditer(r'"(qid|queId|problem)"\s*:\s*("(?:[^"\\]|\\.)*")',card):
        try:v=json.loads(m[2])
        except ValueError:continue
        if m[1]=="problem":reuse.append(v)
        elif len(v)>=2:tokens.add(v)
    need(tokens or reuse,"unresolved example isolation")
    return tokens,reuse

def in_scope(q):
    try:return locate(normal(q)) is not None
    except Reject:return False

def compile_panel(w):
    pin=lock(w)
    folder,area=paths(w)
    previous,summary=old(w)
    need(summary==json.loads((D/"HISTORY.json").read_bytes()),"index")
    tokens,docs=examples(folder)
    before,within=Registry(),Registry()
    for q in previous+docs:before.add(feature(q))
    collection,corpus=rows(folder)
    bucket=Counter()
    eligible_rows=[]
    for i,row in enumerate(collection):
        q=row["problem"]
        why=clean(q)
        if any(str(row[slot]) in tokens for slot in ("qid","queId")):why="documented_example"
        if why is None:why=before.match(feature(q))
        if why is not None:
            bucket[why]+=1
            continue
        eligible_rows.append((q,i))
    keep=[]
    for q,i in sorted(eligible_rows,key=lambda p:sha(b"tal.distinct.1\0"+p[0].encode())):
        why=within.match(feature(q))
        if why is not None:
            bucket["within_"+why]+=1
            continue
        within.add(feature(q))
        record=collection[i]
        numeric=record.get("qtype")=="single_choice" and choices(record["answer_option_list"]) is not None
        keep.append((q,dict(at=i,numeric=numeric,family=family(q),scope=in_scope(q),
                            older_filter=eligible(q) or "pass")))
    keep.sort(key=lambda row:sha(b"tal.inference.1\0"+row[0].encode()))
    lookup=[val for q,val in keep]
    queries=pack([q for q,m in keep])
    mapping=pack(lookup)
    n=len(keep)
    need(sum(bucket.values())+n==SIZE)
    d=dict(plan=pin,source=corpus,old=summary["digest"],documented=dict(ids=len(tokens),stems=len(docs)),
           primary=MAIN,arms=list(ARMS),total=SIZE,kept=n,questions=sha(queries),mapping=sha(mapping),
           exclusions=bucket,options_numeric=sum(row["numeric"] for row in lookup),
           possible_scope=sum(row["scope"] for row in lookup),
           scope_numeric=sum(row["scope"] and row["numeric"] for row in lookup),
           prior_filter=Counter(row["older_filter"] for row in lookup),
           families=Counter(row["family"] for row in lookup))
    return queries,mapping,d

def freeze(w,op,registered):
    folder,area=paths(w)
    need(lock(w)==registered,"registration")
    data,links,d=compile_panel(w)
    for name,b in (("questions.json",data),("mapping.json",links),("panel.json",display(d))):
        p=folder/name
        if op=="assemble":put(p,b)
        else:need(op=="verify" and p.read_bytes()==b)
    return d

def release(w,digest):
    folder,area=paths(w)
    d=json.loads(verified(folder/"panel.json",digest))
    need(d["plan"]==lock(w))
    text=verified(folder/"questions.json",d["questions"])
    need(pack(json.loads(text))==text and all(type(x) is str for x in json.loads(text)))
    area.mkdir(mode=0o700,exist_ok=False)
    put(area/"heldout.json",text)
    return dict(n=d["kept"],questions=d["questions"])

if __name__=="__main__":
    _,op,work,digest=sys.argv
    w=Path(work).resolve()
    result=release(w,digest) if op=="release" else freeze(w,op,digest)
    sys.stdout.buffer.write(display(result))
