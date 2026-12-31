"""Fresh six-row Calc fixture. Read ODS, edit typed cells only, recalculate, invert, reopen."""
import csv,hashlib,itertools,json,subprocess,sys,tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

def need(v,s='invalid'):
    if not v:
        raise ValueError(s)

def digest(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()

def approved(doc):
    need(doc['source']=='5949ffd829632fbf9014615048f80d8cfd63e2cd4dc18290dd1af4c5d8f1d1ea')
    need(doc['body']=='b70b31b1b5eee5cc5981f6071a082add544c64624db2706815ab41a25df3f2d1')
    need(doc['register']=='3d37b59178a940097182e0d3d6335f86d4e969d9adcee208aa9a528bada2957a')
    need(doc['wire']=='9efa092f28de734001ea64b501ae40b8325823df1e848b1eaa997a4cbb32bad2')
    request=doc['request']
    need(digest(request)=='e67eafa0ca1427b1b5cc37128858373a927589ddfa3d914dbfea2c07aab5a75c','unapproved rows')
    return request

def snapshot(req,active):
    return [[k,x,y if active else x,y-x if active else 0] for k,x,y in req]

def verify(actual,expected):
    need(digest(actual)==digest(expected),'targets')
    need(all(y-x==z for k,x,y,z in actual),'formula')

def tests(req):
    missed=0
    for i,j in itertools.permutations(range(6),2):
        wanted=snapshot(req,False)
        actual=snapshot(req,False)
        d=req[i][2]-req[i][1]
        for row,t in ((wanted,i),(actual,j)):
            row[t][2]+=d
            row[t][3]+=d
        need(sum(r[2] for r in wanted)==sum(r[2] for r in actual))
        try:
            verify(actual,wanted)
        except ValueError:
            missed+=1
    need(missed==30)
    return missed

def build(path,rows):
    xml=['<?xml version="1.0" encoding="UTF-8"?>',
         '<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2" office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.spreadsheet">',
         '<office:body><office:spreadsheet><table:table table:name="Fixture">']
    for n,(k,x,y,_) in enumerate(rows,1):
        xml+=['<table:table-row>','<table:table-cell office:value-type="string"><text:p>'+k+'</text:p></table:table-cell>']
        for v in [x,y]:
            xml+=['<table:table-cell office:value-type="float" office:value="%d"><text:p>%d</text:p></table:table-cell>'%(v,v)]
        xml+=['<table:table-cell table:formula="of:=[.C%d]-[.B%d]" office:value-type="float"/>'%(n,n),'</table:table-row>']
    xml+=['</table:table></office:spreadsheet></office:body></office:document>']
    path.write_text(''.join(xml),encoding='utf-8')

def inspect(path,expected):
    with ZipFile(path) as src:
        root=ET.fromstring(src.read('content.xml'))
    need(len(root.findall('.//{*}table'))==1)
    result=[]
    for i,row in enumerate(root.findall('.//{*}table-row'),1):
        c=[]
        for cell in row.findall('./{*}table-cell'):
            n=int(cell.get('{urn:oasis:names:tc:opendocument:xmlns:table:1.0}number-columns-repeated','1'))
            need(1<=n<=16384)
            c.extend([cell]*min(n,4))
        if not any(''.join(x.itertext()) for x in c):
            continue
        need(len(c)>=4 and i<=6)
        att=lambda cell,name:next((v for k,v in cell.attrib.items() if k.endswith('}'+name)),None)
        need(not any(att(x,'formula') for x in c[:3]))
        need(att(c[3],'formula')=='of:=[.C%d]-[.B%d]'%(i,i),'formula expression')
        result.append([''.join(c[0].itertext())]+[int(att(x,'value')) for x in c[1:4]])
    verify(result,expected)
    return result

def edit(src,dest,expected,new):
    from xml.dom.minidom import parseString
    inspect(src,expected)
    with ZipFile(src) as z, ZipFile(dest,'x') as d:
        for obj in z.infolist():
            data=z.read(obj)
            if obj.filename=='content.xml':
                dom=parseString(data)
                rows=dom.getElementsByTagName('table:table-row')
                need(len(rows)>=6)
                for row,before,after in zip(rows[:6],expected,new,strict=True):
                    cells=row.getElementsByTagName('table:table-cell')
                    if cells[1].getAttribute('table:number-columns-repeated')=='2':
                        cells[1].removeAttribute('table:number-columns-repeated')
                        row.insertBefore(cells[1].cloneNode(True),cells[2])
                        cells=row.getElementsByTagName('table:table-cell')
                    val=cells[2]
                    need(val.getAttribute('office:value')==str(before[2]))
                    need(before[:2]==after[:2] and before[2]!=after[2])
                    val.setAttribute('office:value',str(after[2]))
                    p=val.getElementsByTagName('text:p')[0]
                    p.firstChild.nodeValue=str(after[2])
                    formula=cells[3]
                    for a in ['office:value','calcext:value-type']:
                        if formula.hasAttribute(a):
                            formula.removeAttribute(a)
                    for child in list(formula.childNodes):
                        formula.removeChild(child)
                data=dom.toxml(encoding='utf-8')
            d.writestr(obj,data)

def run(doc):
    req=approved(doc)
    wrong=tests(req)
    normal=snapshot(req,False)
    target=snapshot(req,True)
    with tempfile.TemporaryDirectory(prefix='hepta-region-') as folder:
        base=Path(folder)
        def convert(src,ext):
            out=base/(src.stem+'-'+ext)
            out.mkdir()
            profile=(out/'profile').as_uri()
            cmd=['soffice','-env:UserInstallation='+profile,'--headless','--norestore',
                 '--convert-to',ext,'--outdir',str(out),str(src)]
            result=subprocess.run(cmd,timeout=70,capture_output=True,cwd=base)
            path=out/(src.stem+'.'+ext)
            need(result.returncode==0 and path.is_file(),'convert '+ext)
            return path
        def reopen(path,expected):
            cells=inspect(path,expected)
            f=convert(path,'csv')
            with f.open('r',encoding='utf-8-sig',newline='') as s:
                data=[[row[0]]+list(map(int,row[1:])) for row in csv.reader(s) if row]
            verify(data,cells)
            return data
        build(base/'start.fods',normal)
        origin=convert(base/'start.fods','ods')
        before=reopen(origin,normal)
        edit(origin,base/'forward.ods',before,target)
        forward=convert(base/'forward.ods','ods')
        saved=reopen(forward,target)
        edit(forward,base/'inverse.ods',saved,before)
        inverse=convert(base/'inverse.ods','ods')
        back=reopen(inverse,before)
        request=[v[:3] for v in saved]
        need(request==req and before==back)
    need(not base.exists())
    return dict(register=doc['register'],wire=doc['wire'],source=doc['source'],
                plan=digest(request),request=request,before=digest(before),saved=digest(saved),
                inverse=digest(back),sums=[sum(v[2] for v in b) for b in [before,saved,back]],
                formulas=18,opposite_controls=wrong,reopened=3,removed=True)

if __name__=='__main__':
    print(json.dumps(run(json.load(sys.stdin)),sort_keys=True))
