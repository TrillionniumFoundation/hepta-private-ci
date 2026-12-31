"""After public lock only. No answer-key selection or model access."""
from pathlib import Path
import csv,io,sys,json,ast,re
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from protocol import lock,paths,sha,need,read_blob,put,pack,display,sources,ARMS,PRIMARY
from history import restore
from rules import Registry,feature,numbers,eligible,family


def rows(work,source,data,with_labels=False):
    if source["task"]=="primary":
        it=csv.DictReader(io.StringIO(data.decode("utf-8-sig"),newline=""))
        need(sorted(it.fieldnames)==source["columns"],"columns")
        records=[]
        for row in it:
            need(None not in row,"csv width")
            item={k:row[k] for k in ("question","A","B","C","D")}
            if with_labels:item["answer"]=row["answer"]
            records.append(item)
    else:
        sys.path.insert(0,str(work/"quantity_external/private/runtime/lib"))
        import pyarrow as pa
        import pyarrow.parquet as pq
        need(pa.__version__=="20.0.0")
        f=pq.ParquetFile(pa.BufferReader(data))
        need(sorted(f.schema_arrow.names)==source["columns"],"columns")
        fields=["question","context"]
        if with_labels:fields+=["final_answer","error","is_multiple_answer"]
        records=f.read(columns=fields,use_threads=False).to_pylist()
    need(len(records)==source["count"],"row count")
    return records


def question(row):
    context=row.get("context")
    if context is None or context=="" or context==[]:return row["question"]
    if type(context) is str:return context.strip()+"\n"+row["question"]
    return None


def select(work,task):
    pin=lock(work,task)
    folder,area=paths(work,task)
    historical,groups=restore(work)
    canaries=sorted({v.value for src in ('rules.py','smoke.py') for v in ast.walk(ast.parse((D/src).read_bytes()))
                     if isinstance(v,ast.Constant) and type(v.value) is str and len(v.value)>=8
                     and re.search('[一-龥]',v.value) and re.search('[0-9]',v.value)})
    past=Registry()
    prior_rows=0
    for q in historical+canaries:past.add(feature(q))
    if task=="challenge":
        # Prevent reusing ANY main-panel stem, regardless of eligibility or performance.
        original,_=paths(work,"primary")
        for spec in sources("primary"):
            for row in rows(work,spec,read_blob(original,spec)):
                past.add(feature(row["question"]))
                prior_rows+=1
    current=Registry()
    raw={}
    pool=[]
    stats={}
    for spec in sources(task):
        key=spec["config"]
        body=read_blob(folder,spec)
        raw[key]=sha(body)
        stats[key]=Counter()
        for idx,row in enumerate(rows(work,spec,body)):
            q=question(row)
            reason=eligible(q)
            if reason:
                stats[key][reason]+=1
                continue
            if task=="primary" and numbers({k:row[k] for k in "ABCD"}) is None:
                stats[key]["nonuniform_numeric_options"]+=1
                continue
            candidate=(q,dict(source=key,index=idx,family=family(q)))
            pool.append(candidate)
    keep=[]
    for q,row in sorted(pool,key=lambda z:sha(b"independent.zh.select.1\0"+z[0].encode())):
        metrics=stats[row["source"]]
        signature=feature(q)
        hit=past.match(signature)
        if hit:
            metrics["prior_"+hit]+=1
            continue
        hit=current.match(signature)
        if hit:
            metrics["within_"+hit]+=1
            continue
        current.add(signature)
        metrics["retained"]+=1
        keep.append((q,row))
    keep.sort(key=lambda z:sha(b"independent.zh.order.1\0"+z[0].encode()))
    for s in sources(task):need(sum(stats[s["config"]].values())==s["count"])
    text=pack([q for q,_ in keep])
    links=pack([v for _,v in keep])
    receipt=dict(task=task,plan=pin,arms=list(ARMS),primary=PRIMARY,corpus=raw,
                 historical=len(historical),canaries=len(canaries),additional=prior_rows,stats=stats,n=len(keep),
                 families=Counter(x["family"] for _,x in keep),questions=sha(text),mapping=sha(links))
    return text,links,receipt


def main(work,task,mode):
    folder,area=paths(work,task)
    text,links,receipt=select(work,task)
    docs={folder/"map.json":links,folder/"questions.json":text,folder/"receipt.json":display(receipt)}
    if mode=="assemble":
        for path,value in docs.items():put(path,value)
    else:
        need(mode in ("verify","release"))
        for path,value in docs.items():need(path.read_bytes()==value,"projection")
        if mode=="release":
            area.mkdir(mode=0o700,exist_ok=False)
            put(area/"heldout.json",text)
    return receipt


if __name__=="__main__":
    _,root,task,mode=sys.argv
    print(display(main(Path(root).resolve(),task,mode)).decode(),end="")
