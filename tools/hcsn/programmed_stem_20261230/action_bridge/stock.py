"""Closed synthetic workbook factory and an independent ODS observer. No user documents."""
import xml.etree.ElementTree as ET
from pathlib import Path
import json,hashlib,zipfile
from office import document,save,require

HERE=Path(__file__).resolve().parent
JOBS=json.loads((HERE/"JOBS.json").read_text())
P=json.loads((HERE/"FIELD.json").read_text())
FIELDS=list(P["header"])
# Exact physical stock, expected incoming units, units per box, and cost per box.
STOCK=[["Bolt","North",9,3,6,8],["Clip","North",6,2,4,5],
       ["Clip","South",11,1,4,7],["Bolt","South",7,2,5,9]]
ORDERS=[[0,1,2,3],[2,0,3,1],[3,2,1,0]]
COLUMNS=[list(range(12)),[3,8,2,6,1,11,9,4,10,0,7,5],[7,10,3,1,8,4,6,11,0,9,5,2]]
# (row and column arrangement, header aliases, physical exchange bit, perturbation)
SCENES={
    "regular":(0,0,0,""),
    "opposite":(0,0,1,""),
    "reorder":(1,0,1,""),
    "alias":(2,1,1,""),
    "mixed":(1,1,1,"by_item"),
    "duplicate":(2,1,0,"duplicate"),
    "lost_preview":(1,1,0,"lost"),
    "stale":(2,0,1,"stale"),
    "after_save":(0,1,1,"after"),
    "wrong_semantics":(1,1,1,"joint"),
    "bad_cost":(2,0,1,"cost"),
    "unknown_title":(1,0,1,"title")
}


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def layout(scene):
    order,alias,flip,issue=SCENES[scene]
    names=[FIELDS[k] for k in COLUMNS[order]]
    rows=[STOCK[i].copy() for i in ORDERS[order]]
    if issue=="duplicate":
        for row in rows:
            if row[1]=="South":row[1]="North"
    headers=[P["header"][k][alias] for k in names]
    if issue=="title":headers[names.index("pack")]="Size"
    return rows,names,headers


def physical(scene,row):
    _,_,flip,issue=SCENES[scene]
    return flip^int(issue=="by_item" and row[0]=="Clip")


def make(app,scene,path):
    rows,names,headers=layout(scene)
    issue=SCENES[scene][-1]
    with document(app) as doc:
        sh=doc.Sheets.getByIndex(0)
        sh.Name="Supply"
        body=[tuple(headers)]
        for row in rows:
            values=row+[0]*5+[1]
            body.append(tuple(values[FIELDS.index(k)] for k in names))
        sh.getCellRangeByPosition(0,0,11,4).setDataArray(tuple(body))
        for index,row in enumerate(rows,1):
            selected=physical(scene,row)^int(issue=="joint")
            def loc(k):return chr(65+names.index(k))+str(index+1)
            req=loc("uv"[selected])
            other=loc("uv"[1-selected])
            preview={"next":"="+loc("have")+"+"+loc("due")+"+"+req+"*"+loc("pack"),
                     "cash":"="+req+"*"+loc("price"),"move":"="+other}
            if issue=="lost":preview["next"]="="+loc("have")+"+"+loc("due")
            if issue=="cost":preview["cash"]+="+1"
            for name,formula in preview.items():
                sh.getCellByPosition(names.index(name),index).Formula=formula
        save(doc,path)


def read(path):
    # Parse only the self-generated, bounded first sheet. No UNO or cached result used to infer orders.
    with zipfile.ZipFile(path) as z:
        require(z.getinfo("content.xml").file_size<500000,"oversize")
        root=ET.fromstring(z.read("content.xml"))
    t="{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
    o="{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    result=[]
    for tr in root.iter(t+"table-row"):
        cells=[]
        for c in tr:
            if c.tag!=t+"table-cell":continue
            n=min(12-len(cells),int(c.get(t+"number-columns-repeated","1")))
            v=c.get(o+"value")
            if v is not None:
                require(float(v).is_integer(),"fraction")
                value=int(float(v))
            else:value="".join(c.itertext()).strip()
            cells.extend([value]*n)
            if len(cells)==12:break
        require(len(cells)==12,"shape")
        result.append(cells)
        if len(result)==5:break
    require(len(result)==5,"rows")
    return result


def judge(scene,job,table):
    # This independent physical ledger knows which column actually orders stock.
    # The controller never receives that bit, the hidden row order or expected tuple.
    rows,names,headers=layout(scene)
    require(table[0]==headers,"wrong headers")
    issue=SCENES[scene][-1]
    expected=[0]*4
    valid=len(job)==7
    if valid:
        _,site,a,n,b,m,limit=job
        charge=0
        for sku,target in ((a,n),(b,m)):
            options=[j for j,r in enumerate(rows) if r[:2]==[sku,site]]
            if len(options)!=1:valid=False;break
            j=options[0]
            _,_,held,due,size,cost=rows[j]
            while held+due+size*expected[j]<target:expected[j]+=1
            charge+=expected[j]*cost
        valid=valid and charge<=limit
    want=valid and sum(expected)>0
    if not valid:expected=[0]*4
    clean=correct=True
    orders=moves=0
    for i,(row,cells) in enumerate(zip(rows,table[1:])):
        values=[cells[names.index(k)] for k in FIELDS]
        require(values[:6]==row,"stock altered")
        v=physical(scene,row)
        bought=values[6+v]
        moved=values[7-v]
        orders+=bought
        moves+=moved
        clean &= bought==moved==0
        correct &= bought==expected[i] and moved==0
        require(values[11] in (1,2),"revision")
    return dict(valid=valid,need=want,correct=correct,clean=clean,orders=orders,transfers=moves)
