"""Controlled graph source for local exact aggregate queries. No spreadsheet text from inputs."""
import subprocess
import tempfile
from pathlib import Path
import numpy as np
import openpyxl
from openpyxl.utils import get_column_letter
from .alias_transfer import calc_run,digest
from .sparse_observe import basis,ORDER
from .scale_replay import require

COUNTY="https://www2.census.gov/geo/docs/reference/county_adjacency/county_adjacency2023.txt"
LENGTH=1116106


def county(raw,n=256):
    """US Census Bureau 2023. Discard self and cross-sample pairs."""
    edges=set()
    current=None
    vertices=set()
    for i,line in enumerate(raw.splitlines()):
        if not line.strip():
            continue
        parts=[s.strip().strip(b'"') for s in line.split(b"|")]
        require(len(parts)==4,"expected four pipe-delimited columns")
        if i==0 and b"GEOID" in parts[1].upper():
            continue
        if parts[1]:
            current=parts[1]
        require(current and len(current)==5 and current.isdigit(),"bad county")
        vertices.add(current)
        nb=parts[3]
        if nb:
            require(len(nb)==5 and nb.isdigit(),"bad neighbor")
            vertices.add(nb)
            if nb!=current:
                edges.add((current,nb))
    require(1<=n<=256 and len(vertices)>=n,"sample")
    chosen=sorted(vertices)[:n]
    index={v:i for i,v in enumerate(chosen)}
    g=np.zeros((n,n),bool)
    for u,v in edges:
        if u in index and v in index:
            g[index[u],index[v]]=1
    require(np.array_equal(g,g.T),"asymmetric county file")
    return g,dict(vertices=len(vertices),first=chosen[0].decode(),last=chosen[-1].decode(),
                   selected_sha256=digest(b"".join(chosen)),reference_sha256=digest(raw))


def load(path):
    if not path.exists():
        subprocess.run(["curl","--proto","=https","-fsSL","--retry","2","--max-time","180",
                       "--max-filesize",str(LENGTH),COUNTY,"-o",str(path)],check=True)
    require(path.stat().st_size==LENGTH,"unexpected source length")
    return county(path.read_bytes())


def aggregate(graph):
    """Materialize all responses once. The algorithm receives only get(i,j)."""
    n=len(graph)
    require(graph.shape==(n,n) and graph.dtype==np.bool_ and not graph.diagonal().any() and
            np.array_equal(graph,graph.T),"graph")
    x=basis(n)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        bk=openpyxl.Workbook()
        sheet=bk.active
        start=get_column_letter(ORDER+2)
        end=get_column_letter(n+ORDER+1)
        for col in x.T:
            sheet.append([None]*(ORDER+1)+col.tolist())
        for offset,row in enumerate(graph,ORDER+2):
            sheet.append([f"=SUMPRODUCT(${start}${k}:${end}${k},{start}{offset}:{end}{offset})"
                          for k in range(1,ORDER+2)]+[1 if v else None for v in row])
        bk.save(root/"probe.xlsx")
        bk.close()
        calc_run(root,"values",root/"probe.xlsx",root/"calculated.xlsx")
        result=openpyxl.load_workbook(root/"calculated.xlsx",read_only=True,data_only=True)
        values=list(result.active.iter_rows(min_row=ORDER+2,max_row=ORDER+1+n,
                    max_col=ORDER+1,values_only=True))
        result.close()
    require(all(type(v) in (int,float) and v==int(v) for row in values for v in row),"invalid Calc result")
    a=np.asarray(values,dtype="<i8")
    require(np.array_equal(a,graph@x),"non-exact Calc result")
    def measure(i,j):
        require(type(i)==type(j)==int and 0<=i<n and 0<=j<=ORDER,"aggregate request")
        return int(a[i,j])
    return measure,dict(produced=int(a.size),checked=int(a.size),maximum=int(a.max()),
        version=subprocess.check_output(["soffice","--version"],text=True).strip(),
        receipt=digest(a.tobytes()))
