"""Content-only private XLSX editor and a second XML reader. No active workbook content.
Values are typed strings, finite numbers, bool, dated objects or None. No formula input is executed.
"""
import datetime as dt,hashlib,io,math,os,re,subprocess,tempfile,zipfile
from pathlib import Path
from xml.etree import ElementTree as X
import openpyxl as xl

def check(x,reason):
    if not x:raise ValueError(reason)
def digest(file):return hashlib.sha256(Path(file).read_bytes()).hexdigest()
def bounds(s):
    check(isinstance(s,str)and re.fullmatch('[A-Z]{1,3}[1-9][0-9]{0,6}',s),'address')
    c,r=xl.utils.cell.coordinate_from_string(s);i=xl.utils.column_index_from_string(c)
    check(1<=r<=1048576 and 1<=i<=16384,'range')
    return r,i
def literal(v):
    if v is None or type(v)in (bool,dt.date,dt.datetime,dt.time):return v
    if type(v)in (float,int):
        check(math.isfinite(v)and abs(v)<1e200,'numeric range')
        return v
    if type(v)is str:
        check(len(v)<=32767 and not re.search('[\x00-\x08\x0b-\x0c\x0e-\x1f]',v),'text')
        return v
    raise ValueError('type')
def set_cell(s,adr,value):
    r,c=bounds(adr);v=literal(value)
    cell=s.cell(r,c)
    # Do not carry the previous value's date style across a change in type.
    cell.number_format='General'
    cell.value=v
    if type(v)is str:cell.data_type='s'
def build(path,maps):
    check(1<=len(maps)<=64 and not path.exists(),'book')
    book=xl.Workbook()
    book.remove(book.active)
    book.iso_dates=True
    for k,cells in maps.items():
        check(type(k)is str and 1<=len(k)<=31 and k.isprintable(),'title')
        sheet=book.create_sheet(k)
        check(sheet.title==k,'collision')
        for adr,v in cells.items():
            if v is not None:set_cell(sheet,adr,v)
    book.save(path);book.close()
def decode_iso(s):
    if 'T'in s:return dt.datetime.fromisoformat(s)
    if ':'in s:return dt.time.fromisoformat(s)
    return dt.date.fromisoformat(s)
def direct(file):
    out={}
    with zipfile.ZipFile(file)as z:
        check(all(not n.startswith(('xl/externalLinks/','xl/connections','xl/embeddings/','xl/vba','xl/macrosheets/'))for n in z.namelist()),'active content')
        b=X.fromstring(z.read('xl/workbook.xml'))
        titles=[s.get('name')for s in b.findall('.//{*}sheets/{*}sheet')]
        for j,name in enumerate(titles,1):
            sheet=X.fromstring(z.read('xl/worksheets/sheet%d.xml'%j))
            check(not sheet.findall('.//{*}f')and not sheet.findall('.//{*}hyperlink'),'active cell')
            row={}
            for cell in sheet.findall('.//{*}c'):
                a=cell.get('r');ty=cell.get('t','n');raw=cell.findtext('{*}v')
                if ty=='inlineStr':
                    value=''.join(t.text or ''for t in cell.iterfind('.//{*}t'))or None
                elif raw is None:continue
                elif ty=='b':value=bool(int(raw))
                elif ty=='d':value=decode_iso(raw)
                elif ty=='n':
                    value=int(raw)if re.fullmatch(r'-?[0-9]+',raw)else float(raw)
                else:raise ValueError('unhandled cell')
                if value is not None:row[a]=value
            out[name]=row
    return out
def reopen(file):
    book=xl.load_workbook(file,data_only=False,keep_links=False)
    check(book.sheetnames,'no sheets')
    out={}
    for s in book:
        cells={}
        for cell in s._cells.values():
            check(cell.data_type!='f'and not cell.hyperlink,'formula')
            v=literal(cell.value)
            if v is not None:cells[cell.coordinate]=v
        out[s.title]=cells
    book.close()
    return out
def same(a,b):
    if type(a)in (float,int)and type(b)in (float,int):return a==b
    return type(a)is type(b)and a==b
def changes(before,after):
    check(list(before)==list(after),'sheet order')
    for k,u in before.items():
        v=after[k]
        for a in set(u)|set(v):
            if not same(u.get(a),v.get(a)):yield k,a
def checked(p):
    a=reopen(p)
    check(not list(changes(a,direct(p))),'read disagreement')
    return a
def revise(original,edited,patch,allowed):
    check(not edited.exists()and original!=edited,'fresh destination')
    check(bool(patch)and set(patch)<=set(allowed),'out of bounds')
    old=checked(original)
    book=xl.load_workbook(original,data_only=False,keep_links=False)
    book.iso_dates=True
    for (name,addr),v in patch.items():set_cell(book[name],addr,v)
    book.save(edited);book.close()
    new=checked(edited)
    shift=set(changes(old,new))
    check(shift<=set(allowed),'collateral')
    for (name,a),v in patch.items():check(same(new[name].get(a),None if v==''else v),'candidate changed')
    return new,shift,{key:old[key[0]].get(key[1])for key in shift}
def render_text(root,p,address_list):
    # Restrict synthetic/in-scope verification page to short plain ASCII literals. No HTML or URL handling.
    table=direct(p)
    env={k:os.environ.get(k)for k in ('HOME','XDG_RUNTIME_DIR','QT_QPA_PLATFORM')}
    os.environ.update(HOME=str(root),XDG_RUNTIME_DIR=str(root),QT_QPA_PLATFORM='offscreen')
    from PyQt5.QtGui import QPainter,QPdfWriter,QFont,QGuiApplication
    app=QGuiApplication.instance()or QGuiApplication(['review','-platform','offscreen'])
    dst=p.with_suffix('.pdf')
    check(not dst.exists()and 1<=len(address_list)<=30,'preview')
    pdf=QPdfWriter(str(dst));pdf.setResolution(144)
    font=QFont('DejaVu Sans Mono');font.setPixelSize(22)
    paint=QPainter(pdf);paint.setFont(font)
    cells=[]
    try:
        paint.drawText(90,100,'PRIVATE  /  XLSX REVIEW')
        for j,(name,addr)in enumerate(address_list):
            t=str(table[name].get(addr,''))
            check(t.isascii()and t.isprintable()and len(t)<=46,'preview text')
            v='CELL '+addr+' VALUE '+t+' END'
            cells.append(v);paint.drawText(90,170+42*j,v)
    finally:paint.end()
    del pdf
    txt=subprocess.run(['/usr/bin/pdftotext','-layout',str(dst),'-'],cwd=root,timeout=20,check=True,capture_output=True,
                      env=dict(PATH='/usr/bin:/bin',HOME=str(root),LANG='C.UTF-8')).stdout.decode()
    words=' '.join(txt.split())
    result=[(' '.join(line.split())in words)for line in cells]
    for k,v in env.items():
        if v is None:os.environ.pop(k,None)
        else:os.environ[k]=v
    return dict(cells=len(cells),visible=sum(result))
def smoke(root):
    p=root/'new.xlsx';q=root/'revised.xlsx';r=root/'undo.xlsx'
    make={'Records':{'A1':'Points','A2':9,'A3':21,'A4':120,'B1':'Total','C1':'=1+2','C2':'#REF!','C3':True,'C4':dt.datetime(2026,1,2,1,2)}}
    build(p,make)
    before=digest(p);old=checked(p)
    label='Records'
    values=[v for a,v in old[label].items()if a in ('A2','A3','A4')]
    chosen={(label,'B2'):sum(values),(label,'B3'):max(values)}
    new,shift,undo=revise(p,q,chosen,chosen)
    z,delta,_=revise(q,r,undo,chosen)
    check(before==digest(p)and shift==delta and not list(changes(old,z))and old[label]['C1']=='=1+2','integrity')
    neg=0
    try:revise(p,root/'invalid.xlsx',{(label,'A1'):9},chosen)
    except ValueError:neg+=1
    check(neg==1 and not(root/'invalid.xlsx').exists(),'overrun')
    out=render_text(root,q,list(chosen))
    check(out['visible']==2,'render')
    return dict(reader=xl.__version__,typed_cells=len(old[label]),changed=len(shift),rollback=True,range_reject=neg,
                formula_literal=True,xml_consistent=True,pdf=out)
if __name__=='__main__':
    import json
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='sheet_pilot_')as f:print(json.dumps(smoke(Path(f)),sort_keys=True))