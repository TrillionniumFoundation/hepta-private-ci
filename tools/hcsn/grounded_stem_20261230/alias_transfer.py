"""New task, fixed world dictionary. Only the scorer reads WordNet labels."""
import argparse
from collections import Counter
from hashlib import sha256
import itertools
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
from . import alias_field as af, verify_alias
from .scale_replay import require
import numpy as np
import openpyxl
from openpyxl.utils import get_column_letter

HERE=af.HERE
DATA="https://wordnetcode.princeton.edu/3.0/WNdb-3.0.tar.gz"
BYTES=10518425
N=142


def digest(x):
    return sha256(x).hexdigest()


def manifest():
    path=HERE/"ALIAS_TRANSFER_FROZEN.sha256"
    for file in [path, HERE/"ALIAS_FROZEN.sha256"]:
        for line in file.read_text().splitlines():
            h,rel=line.split()
            require(h==digest((HERE/rel).read_bytes()),"source changed "+rel)
    return digest(path.read_bytes())


def read_weights(root):
    d=json.loads((HERE/"alias_results.json").read_bytes())
    require(verify_alias.verify()["words"]==N,"wrong dictionary")
    vocabulary=d["training"][-1]["weights"]["vocabulary"]
    field=af.Field(root)
    require(field.zero==d["initial"],"initial version")
    masks={"g0":field.hits[:N,:N].copy()}
    for i,g in enumerate(d["training"],1):
        rec=field.install(g["weights"]["row_ids"])
        require(rec["full_sha256"]==g["exchange"]["full_sha256"],"lost physical state")
        masks[f"g{i}"]=field.hits[:N,:N].copy()
    for v in masks.values():
        np.fill_diagonal(v,False)
    directed=d["training"][-1]["weights"]["row_ids"]
    symbolic=np.equal.outer(directed,directed)
    np.fill_diagonal(symbolic,False)
    require(np.array_equal(symbolic,masks["g4"]),"equivalence check")
    masks["symbolic"]=symbolic
    masks["all"]=~np.eye(N,dtype=bool)
    return vocabulary,masks


def workbook(path,vocab,masks,points):
    # Only integers and controlled literal formulae. All labels are hex strings.
    book=openpyxl.Workbook()
    table=book.active
    table.title="Ledger"
    table.append(["Word handle","Points"])
    for handle,number in zip(vocab,points,strict=True):
        require(re.fullmatch("[a-f0-9]{64}",handle),"bad handle")
        table.append([handle,int(number)])
    end=get_column_letter(N+2)
    for name,mask in masks.items():
        t=book.create_sheet(name)
        t.append(["Query","Answer",*vocab])
        t.append(["Points",None]+[f"=Ledger!B{i+2}" for i in range(N)])
        for j,row in enumerate(mask):
            t.append([vocab[j],f"=SUMPRODUCT($C$2:${end}$2,C{j+3}:{end}{j+3})",*row.astype(int).tolist()])
    book.save(path)
    book.close()


def calc_run(root,label,source,target):
    profile=root/"temporary-profile"
    wanted=root/(label+"-output")
    wanted.mkdir()
    out=subprocess.run(["soffice","-env:UserInstallation="+profile.as_uri(),"--headless",
                       "--convert-to","xlsx","--outdir",str(wanted),str(source)],
                      capture_output=True,timeout=420)
    converted=wanted/source.name
    require(out.returncode==0 and converted.is_file(),"Calc failed")
    shutil.copyfile(converted,target)


def ledger_check(source,vocab,masks,points):
    book=openpyxl.load_workbook(source,read_only=True,data_only=True)
    got={}
    for name,mask in masks.items():
        rows=list(book[name].values)
        require(list(rows[0][2:])==vocab and list(rows[1][2:])==points.tolist(),"basis")
        require([r[0] for r in rows[2:]]==vocab and
                np.array_equal(np.array([r[2:] for r in rows[2:]]),mask),"table drift")
        y=[v[1] for v in rows[2:]]
        require(all(type(v) in (int,float) and v==int(v) for v in y) and
                y==(mask@points).tolist(),"bad recalculation")
        got[name]=[int(v) for v in y]
    book.close()
    return got


def office(root,vocab,masks):
    points=np.array([int(digest(("alias-transfer.v1/"+v).encode())[:8],16)%201-100
                     for v in vocab],dtype=np.int64)
    changed=points.copy()
    changed[0]+=317
    results=[]
    previous=None
    for j,vector in enumerate([points,changed,points]):
        source=root/f"stage-{j}.xlsx"
        if j==0:
            workbook(source,vocab,masks,vector)
        else:
            book=openpyxl.load_workbook(previous)
            require(all(book[name].cell(row=3,column=2).data_type=="f" for name in masks),"lost formulas")
            book["Ledger"].cell(row=2,column=2).value=int(vector[0])
            book.save(source)
            book.close()
        previous=root/f"scored-{j}.xlsx"
        calc_run(root,str(j),source,previous)
        results.append(ledger_check(previous,vocab,masks,vector))
    require(results[0]==results[2],"failed restoration")
    receipt=dict(version=subprocess.check_output(["soffice","--version"],text=True).strip(),
                checked_values=3*N*len(masks),restored=True,
                changed={k:sum(x!=y for x,y in zip(results[0][k],results[1][k])) for k in masks},
                receipt=digest(json.dumps(results,sort_keys=True).encode()))
    return results[0],points,receipt


def lemma(word):
    return re.sub(r"\((?:p|a|ip)\)$","",word.casefold())


def relation(lines,index):
    counts=Counter()
    pairs=set()
    for raw in lines:
        if not raw or raw.startswith(b" "):
            continue
        head=raw.partition(b"|")[0].split()
        count=int(head[3],16)
        require(len(head)>=5+2*count,"truncated synset")
        terms={lemma(t.decode("ascii")) for t in head[4:4+count*2:2]}
        ids={index[h] for t in terms if (h:=digest(t.encode())) in index}
        counts.update(ids)
        pairs.update(itertools.combinations(sorted(ids),2))
    return counts,pairs


def wordnet(path,keys):
    if not path.exists():
        subprocess.run(["curl","--proto","=https","-fsSL","--retry","2","--max-time","180",
                       "--max-filesize",str(BYTES),DATA,"-o",str(path)],check=True)
    require(path.stat().st_size==BYTES,"size")
    raw=digest(path.read_bytes())
    index={token:i for i,token in enumerate(keys)}
    pairs=set()
    files={}
    counts=Counter()
    with tarfile.open(path,mode="r:gz") as archive:
        for info in archive:
            if not info.isfile() or Path(info.name).name not in ("data.adj","data.adv","data.verb","data.noun"):
                continue
            name=Path(info.name).name
            require(0<info.size<=32_000_000 and name not in files,"invalid input file")
            with archive.extractfile(info) as f:
                terms,edges=relation(f,index)
            files[name]=dict(bytes=info.size,covered=len(terms),pairs=len(edges))
            counts.update(terms)
            pairs.update(edges)
    require(len(files)==4,"missing WordNet data")
    truth=np.zeros((N,N),dtype=bool)
    for x,y in pairs:
        truth[x,y]=truth[y,x]=True
    return truth,np.array([i in counts for i in range(N)]),dict(sha256=raw,sources=files,
            covered=len(counts),edges=len(pairs),polysemous=sum(x>1 for x in counts.values()))


def assess(masks,totals,points,truth,covered):
    valid=np.outer(covered,covered)
    expected=truth@points
    report={}
    positive=truth.any(axis=1)
    for name,mask in masks.items():
        edges=mask&valid
        ok=((edges==truth).all(axis=1))&covered
        exact=(mask==truth).all(axis=1)&covered
        match=(np.asarray(totals[name])==expected)&covered
        tp=int((edges&truth).sum())//2
        fp=int((edges&~truth).sum())//2
        fn=int((~edges&truth).sum())//2
        report[name]=dict(true_pairs=tp, extra_pairs=fp, missed_pairs=fn,
            f1=2*tp/max(1,2*tp+fp+fn), unknown_pairs=int((mask&~valid).sum())//2,
            restricted_set=int(sum(ok)),strict_set=int(sum(exact)),
            positive_set=int(sum(positive&exact)),numeric_match=int(sum(match)),
            accidental_total=int(sum(match&~exact)),
            ledger_abs_error=int(np.abs(expected[covered]-np.asarray(totals[name])[covered]).sum()))
    return dict(positive_rows=int(sum(positive)),covered_rows=int(sum(covered)),
                attempted=len(covered),reports=report)


def main(weights,cache):
    frozen=manifest()
    names,masks=read_weights(weights)
    with tempfile.TemporaryDirectory() as tmp:
        totals,points,receipt=office(Path(tmp),names,masks)
    seal=digest(b"".join(t.tobytes() for t in masks.values())+json.dumps(totals).encode())
    # Download / open the external reference only after all stages and rollback.
    truth,covered,source=wordnet(cache,names)
    result=assess(masks,totals,points,truth,covered)
    require(manifest()==frozen,"source drift")
    return dict(scores=result,office=receipt,reference=source,freeze=frozen,
                sealed_predictions=seal,user_documents_modified=0,physical_phone_actions=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("weights",type=Path)
    p.add_argument("archive",type=Path)
    args=p.parse_args()
    print(json.dumps(main(args.weights,args.archive),indent=2,sort_keys=True))
