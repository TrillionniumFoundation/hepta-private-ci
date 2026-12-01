"""Choose and read an independent, prespecified 24-donor panel from Allen NWBs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import time
import urllib.request
import zipfile
import numpy as np

SALT="hcsn-joint-distance-drift-20261201-v1:"

def select(root,catalog,fit):
    raw=catalog.read_bytes()
    catalog_data=json.loads(raw)
    census=json.loads((root/"new-allen-panel"/"census.json").read_bytes())
    fit_data=json.loads(fit.read_bytes())
    exclude=set(census['excluded_ids'])|{r['donor'] for r in census['ordered']}
    exclude.update(int(i) for g in fit_data['allen']['cohorts'] for i in g)
    pop={}
    for cell in sorted(catalog_data["msg"],key=lambda c:c["specimen__id"]):
        if cell["donor__species"]=="Mus musculus" and cell["erwkf__id"]:
            donor=int(cell["donor__id"])
            pop.setdefault(donor,dict(donor=donor,specimen=cell["specimen__id"],file_id=cell["erwkf__id"]))
    candidates=sorted(set(pop)-exclude,key=lambda n:hashlib.sha256((SALT+str(n)).encode()).digest())
    return dict(catalog_sha=hashlib.sha256(raw).hexdigest(),frozen_fit_sha=hashlib.sha256(fit.read_bytes()).hexdigest(),
                population=len(pop),excluded=len(set(pop)&exclude),ordered=[pop[k] for k in candidates[:24]])


def import_extract(root,tmp):
    # Reuse precisely the two parent extraction routines; do not modify a Git checkout.
    with zipfile.ZipFile(root/"new-allen-panel/upstream-inputs.zip") as z:
        for name in z.namelist():
            if name.startswith("upstream/") and name.endswith(".py"):
                p=tmp/Path(name).name
                p.write_bytes(z.read(name))
    sys.path.insert(0,str(tmp))
    spec=importlib.util.spec_from_file_location("parent_extract",root/"new-allen-panel/extract_panel.py")
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod.process


def acquire(panel,root,cache,dest):
    cache.mkdir(exist_ok=True,parents=True)
    dest.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        process=import_extract(root,Path(temp))
        def get(item):
            donor=str(item['donor'])
            target=dest/(donor+".json.gz")
            if target.exists():
                return
            url="https://api.brain-map.org/api/v2/well_known_file_download/"+str(item['file_id'])
            errors=[]
            for trial in range(3):
                try:
                    with tempfile.TemporaryDirectory(dir=cache) as work:
                        raw=Path(work)/"record.nwb"
                        dig=hashlib.sha256()
                        with urllib.request.urlopen(url,timeout=70) as inp,raw.open("wb") as f:
                            while block:=inp.read(262144):
                                f.write(block);dig.update(block)
                        with raw.open('rb') as f:
                            if f.read(8)!=b'\x89HDF\r\n\x1a\n': raise ValueError("Not HDF5")
                        source=dict(**item,url=url,bytes=raw.stat().st_size,sha256=dig.hexdigest())
                        obs=process(raw,source)
                        rows=obs['rows']
                        out={"source":source,"qc":obs['qc']['eligible'],"reason":obs['qc']['reason'],
                            "sweeps":len(obs['qc']['sweeps']),"rows":rows,
                            "independent_max_error":obs['independent_extractor_max_abs']}
                        q=target.with_suffix(".tmp")
                        q.write_bytes(gzip.compress(json.dumps(out,separators=(",",":"),allow_nan=False).encode(),mtime=0))
                        q.replace(target)
                        print(donor,len(rows),source['bytes'],flush=True)
                        return
                except Exception as e:
                    errors.append(repr(e));time.sleep(1+trial)
            (dest/(donor+".error.json")).write_text(json.dumps(errors))
            print("failure",donor,errors[-1],flush=True)
        with ThreadPoolExecutor(2) as ex:
            list(ex.map(get,panel['ordered']))


if __name__=="__main__":
    a=argparse.ArgumentParser()
    for key in ("root","catalog","fit","cache","out"):
        a.add_argument(key,type=Path)
    k=a.parse_args()
    p=select(k.root,k.catalog,k.fit)
    k.out.mkdir(parents=True,exist_ok=True)
    pf=k.out/"census.json"
    new=json.dumps(p,indent=2)+"\n"
    if pf.exists() and pf.read_text()!=new: raise RuntimeError("Census changed")
    pf.write_text(new)
    acquire(p,k.root,k.cache,k.out/"rows")
