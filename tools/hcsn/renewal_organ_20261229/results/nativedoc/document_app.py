"""Private, synthetic stationery ledger. No other directories or applications are edited."""
from pathlib import Path
import sys,os,hashlib,json,struct,io,csv,sqlite3,zipfile,subprocess,time,re,html,datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
from document_hia import *
from openpyxl import Workbook,load_workbook
from openpyxl.styles import PatternFill,Font,Alignment
from docx import Document
from docx.shared import Inches,Pt,RGBColor
DESK=('Azure','Jade','Rose','Sand')
COLUMNS=('Ref','Desk','Packs','Each','Cards')
FILES=('cards.docx','cards.xlsx','cards.csv','cards.html')
PRIOR=(6,4,8,1)
def patch(old,desk,boxes,count,consent):
    if consent is not True or type(boxes)is not int or type(count)is not int or boxes<=0 or count%boxes or not 1<=count//boxes<=24:raise ValueError('feedback')
    i=DESK.index(desk);m=list(old);m[i]=count//boxes
    return tuple(m)
def bank(v):return struct.pack('<4Q',*v)
def route(fn,state,consent,items,weights):
    v=struct.pack('<21Q',*state,1 if consent is True else 0,*items)
    w=bank(weights);out=(C.c_uint64*6)()
    rc=fn(v,len(v),w,len(w),out,48)
    if rc:
        assert not any(out)
        return None
    return tuple(out)
def data(p):
    """All source materials are synthetic, generated here, with no user input."""
    q=p/'batch.csv'
    with q.open('x',newline='')as f:
        w=csv.writer(f);w.writerow(('row','packs'))
        for j in range(1,17):w.writerow([j,7+2*j])
    with q.open(newline='')as f:vals=tuple(int(x['packs'])for x in csv.DictReader(f))
    assert len(vals)==16 and 5 not in vals
    return vals
def cases():
    for i in range(16):
        yield i+1,[1+(i*5+j*3)%16 for j in range(4)]
def infer(mem,fn,values,weights,mode='gated'):
    result=[[]for _ in FILES];trace=[];denied=0;cost=mem.microsteps
    for target,slots in cases():
        mem.reset()
        if mode!='no_long':mem.operate(0,1,target)
        pos=0
        for k,idx in enumerate(slots):
            tick=(2,14,24,32)[k];wait=(9,5,5,16)[k]
            mem.operate(tick-pos,0,idx,denied=(mode=='no_short'))
            mem.operate(1,k%2,(idx+6)%16+1,denied=True)
            if mode=='reset':mem.reset()
            x=mem.operate(wait-1)
            pos=tick+wait
            y=route(fn,x,True,values,weights)
            if not y:denied+=1;continue
            n,form,desk,boxes,factor,total=y
            trace.append((x,y))
            result[form].append([f'P{n:02}',DESK[desk],str(boxes),str(factor),str(total)])
    return result,dict(refused=denied,admitted=len(trace),steps=mem.microsteps-cost,
                      trace=digest(json.dumps(trace,separators=(',',':')).encode()))
def refusals(mem,fn,items):
    vals=[]
    for g in [16,17,48,49]:
        mem.reset();mem.operate(0,1,4);mem.operate(max(0,g-16),0,5)
        x=mem.operate(min(16,g))
        assert bool(route(fn,x,True,items,PRIOR))==(g<=48)
    mem.reset();mem.operate(0,1,9);mem.operate(0,0,11)
    valid=mem.read();expired=mem.operate(17)
    for state,consent,bank0,items0 in [
       (expired,True,PRIOR,items),((2,0,1,49),True,PRIOR,items),((1,17,1,0),True,PRIOR,items),
       ((1,0,17,0),True,PRIOR,items),((0,0,2,1),True,PRIOR,items),(valid,False,PRIOR,items),
       (valid,1,PRIOR,items),(valid,True,(32,)*4,items),(valid,True,PRIOR,(201,)*16)]:
        assert route(fn,state,consent,items0,bank0)is None;vals.append(1)
    for args in [('Azure',5,60,False),('Azure',5,61,True),('Azure',1,100,True),('Azure',0,0,True),('Stray',1,1,True)]:
        try:patch(PRIOR,*args)
        except ValueError:vals.append(1)
        else:raise AssertionError('feedback')
    return len(vals)
def encodezip(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED)as z:
        for name,data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name,date_time=(2000,1,1,0,0,0)),data,compress_type=zipfile.ZIP_DEFLATED)
    return b.getvalue()
def unpack(raw):
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        assert set(z.namelist())==set(FILES)and len(z.namelist())==len(FILES)
        return {k:z.read(k)for k in FILES}
def normal(b):
    with zipfile.ZipFile(io.BytesIO(b))as z:
        parts={k:z.read(k)for k in z.namelist()}
    key='docProps/core.xml'
    parts[key]=re.sub(rb'[12][0-9]{3}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z',b'2000-01-01T00:00:00Z',parts[key])
    return encodezip(parts)
def blanks():
    a,b=io.BytesIO(),io.BytesIO();Document().save(a);Workbook().save(b)
    return encodezip(dict(zip(FILES,(normal(a.getvalue()),normal(b.getvalue()),b'',b''))))
def render(blank,rows):
    src=unpack(blank)
    doc=Document(io.BytesIO(src[FILES[0]]))
    assert not doc.tables and not doc.paragraphs
    doc.add_heading('Studio cards',0)
    doc.add_paragraph('Inventory  /  Private demonstration')
    tbl=doc.add_table(rows=0,cols=5);tbl.style='Light Shading Accent 1'
    for line in [COLUMNS,*rows[0]]:
        for cell,v in zip(tbl.add_row().cells,line):cell.text=v
    body=io.BytesIO();doc.save(body)
    book=load_workbook(io.BytesIO(src[FILES[1]]));sheet=book.active;sheet.title='Studio cards'
    assert sheet['A1'].value is None
    for i,row in enumerate([COLUMNS,*rows[1]],1):
        sheet.row_dimensions[i].height=22
        for j,v in enumerate(row,1):
            q=sheet.cell(i,j,int(v)if i>1 and j>=3 else v)
            q.alignment=Alignment(horizontal='center',vertical='center')
            q.fill=PatternFill('solid',fgColor='165E66'if i==1 else'F0F6F5'if i%2 else'FFFFFF')
            q.font=Font(name='Liberation Sans',size=11,color='FFFFFF'if i==1 else'16313C',bold=i==1)
    for c in 'ABCDE':sheet.column_dimensions[c].width=14
    sheet.freeze_panes='A2';buf=io.BytesIO();book.save(buf)
    table=io.StringIO();w=csv.writer(table,lineterminator='\n');w.writerows([COLUMNS,*rows[2]])
    cells=''.join('<tr>'+''.join('<td>'+html.escape(v)+'</td>'for v in line)+'</tr>'for line in [COLUMNS,*rows[3]])
    page='<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Studio cards</title><style>body{max-width:750px;margin:5% auto;font:15px/1.5 sans-serif;color:#16313C}table{width:100%;border-collapse:collapse}td{padding:4px 9px}tr:nth-child(even){background:#EEF6F4}tr:first-child{color:white;background:#165E66;font-weight:bold}</style><h1>Studio cards</h1><table>'+cells+'</table></html>'
    return encodezip(dict(zip(FILES,(normal(body.getvalue()),normal(buf.getvalue()),table.getvalue().encode(),page.encode()))))
def init(p,blank):
    con=sqlite3.connect(p)
    with con:
        con.execute("CREATE TABLE box(version INTEGER PRIMARY KEY, parent TEXT, document BLOB, weight BLOB, ident TEXT UNIQUE)")
        con.execute("INSERT INTO box VALUES(0,'',?,?,?)",(blank,bank(PRIOR),digest(blank+bank(PRIOR))))
    con.close()
def commit(p,g,prev,blob,weights,allowed):
    if allowed is not True:raise ValueError('unapproved')
    con=sqlite3.connect(p,timeout=10)
    try:
        con.execute('PRAGMA synchronous=FULL')
        con.execute('BEGIN IMMEDIATE')
        saved=con.execute('SELECT version,ident FROM box ORDER BY version DESC LIMIT 1').fetchone()
        if saved!=(g,prev):raise ValueError('stale')
        key=digest(bytes.fromhex(prev)+struct.pack('<Q',g+1)+blob+bank(weights))
        con.execute('INSERT INTO box VALUES(?,?,?,?,?)',(g+1,prev,blob,bank(weights),key))
        con.commit()
        return key
    finally:con.close()
def read(p):
    con=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)
    try:return con.execute('SELECT version,ident,document,weight FROM box ORDER BY version DESC LIMIT 1').fetchone()
    finally:con.close()
