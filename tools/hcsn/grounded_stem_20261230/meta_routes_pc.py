"""Use a private Calc profile and only a fresh synthetic sheet. No account or macros."""
import csv,hashlib,json,re,subprocess,sys,tempfile
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

def demand(value):
    if not value:
        raise ValueError("sheet check failed")

def execute(doc):
    rows=doc["rows"]
    demand(doc["queries"]==26 and len(rows)==26 and doc["rejected"]==[])
    for row in rows:
        demand(len(row)==4 and all(re.fullmatch(pattern,x) for x,pattern in zip(row,
            [r"[A-Za-z]+(?: [A-Za-z]+)*",r"[A-Z]{2}",r"(?:AS|EU|OC|NA|SA|AF)",r"[A-Z]{3}"],strict=True)))
    demand(doc["source"]=="5949ffd829632fbf9014615048f80d8cfd63e2cd4dc18290dd1af4c5d8f1d1ea")
    demand(hashlib.sha256("".join(",".join(r)+"\n" for r in rows).encode("ascii")).hexdigest()=="b70b31b1b5eee5cc5981f6071a082add544c64624db2706815ab41a25df3f2d1")
    names=["City","Country","Region","Currency"]
    with tempfile.TemporaryDirectory(prefix='hepta-calc-') as folder:
        p=Path(folder)
        src=p/"cities.csv"
        with src.open("x",newline="") as f:
            csv.writer(f,lineterminator="\n").writerows([names]+rows)
        def convert(name,target):
            profile=(p/("profile-"+target)).as_uri()
            opt=['--infilter=CSV:44,34,76,1,1/2/2/2/3/2/4/2'] if target=="ods" else []
            result=subprocess.run(['soffice','-env:UserInstallation='+profile,'--headless','--norestore',
                *opt,'--convert-to',target,'--outdir',folder,str(p/name)],timeout=60,capture_output=True,cwd=p)
            demand(result.returncode==0)
        convert("cities.csv","ods")
        with ZipFile(p/"cities.ods") as z:
            root=ET.fromstring(z.read('content.xml'))
        cells=[]
        for r in root.findall(".//{*}table-row"):
            v=["".join(x.itertext()) for x in r.findall("./{*}table-cell")]
            if any(v):
                demand(len(v)>=4 and not any(v[4:]))
                cells.append(v[:4])
        demand(cells==[names]+rows)
        convert("cities.ods","pdf")
        data=(p/"cities.pdf").read_bytes()
        demand(data.startswith(b"%PDF-") and b"%%EOF" in data[-100:])
        payload="".join(",".join(r)+"\n" for r in cells[1:]).encode("ascii")
        out=dict(rows=len(cells)-1,fields=4*(len(cells)-1),pdf_ok=True,source=doc['source'],
                 body=hashlib.sha256(payload).hexdigest(),reopen=True)
    demand(not p.exists())
    return dict(out,removed=True)

if __name__=="__main__":
    print(json.dumps(execute(json.load(sys.stdin)),sort_keys=True))
