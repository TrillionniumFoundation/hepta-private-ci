"""Saved TRAIN metadata only. No Fraction/arrays/score/solver; no heldout."""
import gzip, hashlib, io, json, os, sys, zipfile
from pathlib import Path
A="6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"
T="4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"
C="9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"
W=(24220006,24220007,24220046,24220047,24220064,24220065,24220076,24220077,24220090,24220091,24220104,24220105,24220112,24220113,24220120,24220121,24420020,24420021,24420042,24420043,24420104,24420105)
F={"markov_iid":8,"forced_iid":3}
def need(v,s):
    if not v: raise ValueError(s)
def main(source,target):
    raw=Path(source).read_bytes()
    need(len(raw)==748086 and hashlib.sha256(raw).hexdigest()==A,"ARCHIVE")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(z.namelist())==len(set(z.namelist()))==30,"30 MEMBERS")
        tr=z.read("inputs/TRAIN_EPISODES.jsonl.gz"); co=z.read("inputs/ORIGINAL_CONSTRAINTS.json")
    need(len(tr)==183544 and hashlib.sha256(tr).hexdigest()==T,"TRAIN")
    need(len(co)==95551 and hashlib.sha256(co).hexdigest()==C,"CONSTRAINTS")
    with gzip.GzipFile(fileobj=io.BytesIO(tr)) as g: expanded=g.read(4194305)
    need(len(expanded)<=4194304,"EXPANSION")
    original=[json.loads(x) for x in expanded.splitlines()]
    need(len(original)==384,"384 TRAIN")
    c=json.loads(co)["probes"]["hcsn"]
    vals=[c[k] for k in ("constraint_row_indices","constraint_row_ids","constraint_signs","constraint_roles")]
    need(all(len(v)==354 for v in vals),"354 PROTECTED")
    protection={i:dict(row_id=r,sign=s,role=k) for i,r,s,k in zip(*vals)}
    need(len(protection)==354,"UNIQUE PROTECTED")
    rows=[]; pairs={}
    for i,r in enumerate(original):
        d={k:r[k] for k in ("row_id","split","kind","scenario","scenario_index","seed","pair","mirror","label")}
        d["original_index"]=i; d["protection"]=protection.get(i)
        need(d["split"]=="train" and type(d["label"]) is int and d["label"] in (-1,1),"LABEL")
        if d["protection"]: need(d["protection"]["row_id"]==d["row_id"],"IDENTITY")
        rows.append(d)
        key=tuple(d[k] for k in ("kind","scenario","scenario_index","seed","pair"))
        pairs.setdefault(key,[]).append(d)
    need(len({r["row_id"] for r in rows})==384 and len(pairs)==192,"UNIQUE")
    for group in pairs.values():
        need(len(group)==2 and {r["mirror"] for r in group}=={-1,1} and group[0]["label"]==-group[1]["label"],"MIRROR METADATA")
    wrong=[r for r in rows if r["protection"] and r["protection"]["sign"]!=r["label"]]
    need(tuple(sorted(r["row_id"] for r in wrong))==W,"FIXED WRONG22")
    need(all(r["protection"]["role"]=="dynamic_old_sign" for r in wrong),"ROLE")
    wp=[]; eligible={f:[] for f in F}
    for key,group in pairs.items():
        ids=tuple(sorted(r["row_id"] for r in group))
        if any(i in W for i in ids):
            need(all(i in W for i in ids),"WHOLE WRONG PAIR")
            wp.append((key,ids))
        if key[1] in F and all(r["protection"] and r["protection"]["role"]=="dynamic_old_sign" and r["protection"]["sign"]==r["label"] for r in group):
            eligible[key[1]].append((key,ids))
    need(len(wp)==11 and {f:sum(k[1]==f for k,v in wp) for f in F}==F,"8 PLUS3")
    selected=[]
    for f,n in F.items():
        candidate=sorted(eligible[f],key=lambda x:(x[0][3],x[0][4],x[1]))
        need(len(candidate)>=n,"ENOUGH")
        selected.extend(candidate[:n])
    result=dict(schema="hepta.guard-relax22.train-selection-metadata.v1",archive_sha256=A,train_sha256=T,constraints_sha256=C,all384_identity_rows=rows,wrong_pairs=wp,correct_pairs=selected,wrong_row_ids=W,correct_row_ids=sorted(i for k,v in selected for i in v),eligible_correct_pair_counts={f:len(v) for f,v in eligible.items()},feature_mirror_equality_claimed=False,mixed_JSON_lexically_decoded=True,target_functions=0,heldout_semantic_reads=0)
    encoded=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    p=Path(target);p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(encoded)
        while view: view=view[os.write(fd,view):]
        os.fsync(fd)
    finally: os.close(fd)
    print(json.dumps(dict(bytes=len(encoded),sha256=hashlib.sha256(encoded).hexdigest(),wrong_pairs=wp,correct_pairs=selected,correct_row_ids=result["correct_row_ids"],target_functions=0),sort_keys=True))
if __name__=="__main__":
    need(len(sys.argv)==3,"ARGS")
    main(sys.argv[1],sys.argv[2])
