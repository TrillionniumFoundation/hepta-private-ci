"""Headless private Calc. Only internally generated references are executable."""
import os,json,re,subprocess,sys,time,zipfile
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET
from hashlib import sha256
import xlsxwriter,openpyxl
from xlsxwriter.utility import xl_rowcol_to_cell as cell
def need(x,n):
    if not x:raise ValueError(n)
def display(t):
    # Calc's formula cache may discard a line break on a second conversion.
    # Literalize controls and ambiguous space runs. All other text stays literal.
    t=t.replace('\\','\\\\').replace('\n','\\n').replace('\r','\\r').replace('\t','\\t')
    return re.sub(r' +$|^ +|  +',lambda m:'\\s'*len(m[0]),t)
def recover(s):
    x=re.sub(r'\\([\\nrts])',lambda m:{'\\':'\\','n':'\n','r':'\r','t':'\t','s':' '}[m[1]],s)
    need(display(x)==s,'noncanonical text')
    return x
def write(sheet,i,j,s):
    # Explicit text. Do not let Excel/Calc guess formulas, links, or numbers.
    need(type(s)is str and sheet.write_string(i,j,display(s))==0,'string')
def render(src,tables,live):
    refs={};escaped=0
    def put(sheet,i,j,s):
        nonlocal escaped
        write(sheet,i,j,s);escaped+=display(s)!=s
    with xlsxwriter.Workbook(src,{'strings_to_numbers':False,'strings_to_formulas':False,'strings_to_urls':False,'tmpdir':str(src.parent)})as book:
        chosen=book.add_worksheet('Selected')
        grid=book.add_worksheet('Grid')
        banner=book.add_format({'bold':True,'bg_color':'#185067','font_color':'#FFFFFF'})
        gentle=book.add_format({'text_wrap':True,'valign':'vcenter'})
        titles=['Session','Revision','Origin turn','Action','Question','Row','Column','Selected header','Copied text']
        chosen.write_row(0,0,titles,banner)
        chosen.set_column('A:D',14)
        chosen.set_column('E:E',55,gentle)
        chosen.set_column('F:G',10)
        chosen.set_column('H:I',32,gentle)
        chosen.freeze_panes(1,4)
        grid.set_column(0,9,25)
        offsets=[];seen={};catalog=[]
        for table in tables:
            key=tuple(tuple(row)for row in table)
            if key not in seen:
                seen[key]=len(catalog)
                for row in table:
                    for k,v in enumerate(row):put(grid,len(catalog),k,v)
                    catalog.append(row)
            offsets.append(seen[key])
        n=1
        for id,ver,origin,op,prompt,x in live:
            coords=json.loads(x)
            for pos in coords or [None]:
                for j,v in enumerate([str(id),str(ver),str(origin),op,prompt]):put(chosen,n,j,v)
                if pos is not None:
                    row,col=pos
                    need(0<=row<len(tables[id])-1 and 0<=col<len(tables[id][0]),'address')
                    put(chosen,n,5,str(row));put(chosen,n,6,str(col))
                    for j,r in [(7,0),(8,row+1)]:
                        a=cell(offsets[id]+r,col)
                        refs[cell(n,j)]=a
                        f='=IF(LEN(Grid!'+a+')=0,"",Grid!'+a+')'
                        need(chosen.write_formula(n,j,f,None,'')==0,'reference')
                chosen.set_row(n,38)
                n+=1
        chosen.autofilter(0,0,n-1,8)
    return refs,escaped,catalog,n-1
def local(name):
    return name.rsplit('}',1)[-1]
def xlsx_guard(path,refs,uncached):
    # This workbook has no formulas outside the two selected-value columns.
    actual={}
    with zipfile.ZipFile(path)as z:
        names=z.namelist()
        need(len(names)==len(set(names)) and not any(s.startswith(('xl/externalLinks/','xl/embeddings/','xl/activeX/'))or s.lower().endswith(('.bin','.vba'))for s in names),'active parts')
        for s in names:
            if s.endswith('.rels'):
                r=ET.fromstring(z.read(s))
                need(all(a.attrib.get('TargetMode')!='External'for a in r),'link')
            if s.startswith('xl/worksheets/sheet')and s.endswith('.xml'):
                with z.open(s)as fd:
                    for ev,x in ET.iterparse(fd,events=('end',)):
                        tag=local(x.tag)
                        if tag=='c':
                            fs=[a.text for a in x if local(a.tag)=='f']
                            if fs:
                                need(s=='xl/worksheets/sheet1.xml'and len(fs)==1,'source formula')
                                if uncached:need(all(not a.text for a in x if local(a.tag)=='v'),'preloaded')
                                k=x.attrib['r']
                                need(k not in actual,'duplicate formula')
                                actual[k]=fs[0]
                            x.clear()
                        elif tag in ('row','sheetData'):x.clear()
                        else:need(tag not in ('hyperlink','oleObject','control'),'active link')
    need(actual=={k:'IF(LEN(Grid!'+a+')=0,"",Grid!'+a+')' for k,a in refs.items()},'formula manifest')
def ods_guard(path,refs):
    expected=Counter('of:=IF(LEN([$Grid.'+a+'])=0;"";[$Grid.'+a+'])'for a in refs.values())
    found=Counter()
    with zipfile.ZipFile(path)as z:
        need(not any(a.startswith(('Basic/','Scripts/','Object '))for a in z.namelist()),'ods active')
        with z.open('content.xml')as fd:
            for ev,n in ET.iterparse(fd,events=('end',)):
                for key,v in n.attrib.items():
                    need(local(key)!='href','ods link')
                    if local(key)=='formula':found[v]+=1
                need(local(n.tag)not in ('script','event-listener','object','object-ole'),'ods script')
                n.clear()
    need(found==expected,'ods formula manifest')
def calc(input_path,folder,fmt):
    folder.mkdir(mode=0o700)
    env=dict(os.environ,HOME=str(folder),XDG_CONFIG_HOME=str(folder),XDG_CACHE_HOME=str(folder),
        XDG_DATA_HOME=str(folder),SAL_USE_VCLPLUGIN='svp',TMPDIR=str(folder))
    env.pop('DISPLAY',None);env.pop('WAYLAND_DISPLAY',None)
    cmd=['soffice','-env:UserInstallation='+(folder/'profile').as_uri(),'--headless','--nologo','--norestore',
         '--nodefault','--nofirststartwizard','--convert-to',fmt,'--outdir',str(folder),str(input_path)]
    p=subprocess.run(cmd,cwd=folder,env=env,capture_output=True,timeout=180)
    dest=folder/(input_path.stem+'.'+fmt)
    need(p.returncode==0 and dest.is_file(),'conversion '+fmt)
    return dest
def readback(path,n,catalog):
    def text(v):
        need(v is None or type(v)is str,'type drift')
        return '' if v is None else recover(v)
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        need(book.sheetnames==['Selected','Grid'],'sheets')
        done=0
        for i,r in enumerate(book['Grid'].iter_rows(values_only=True)):
            need(i<len(catalog),'catalog length')
            row=catalog[i]
            got=list(map(text,r))
            need(got[:len(row)]==row and not any(got[len(row):]),'catalog drift')
            done+=1
        need(done==len(catalog),'missing source')
        out=[list(map(text,row))for row in book['Selected'].iter_rows(min_row=2,max_col=9,values_only=True)]
        need(len(out)==n,'selected rows')
        return out
    finally:book.close()
def consume(folder,tables,live):
    started=time.monotonic()
    folder.mkdir(mode=0o700)
    src=folder/'round.xlsx'
    refs,esc,catalog,n=render(src,tables,live)
    xlsx_guard(src,refs,True)
    native=calc(src,folder/'calc','ods')
    ods_guard(native,refs)
    before=sha256(native.read_bytes()).digest()
    converted=calc(native,folder/'reread','xlsx')
    need(sha256(native.read_bytes()).digest()==before,'native mutated')
    xlsx_guard(converted,refs,False)
    rows=readback(converted,n,catalog)
    return rows,dict(selected_rows=n,formulas=len(refs),profiles=2,escaped=esc,
            catalog_rows=len(catalog),ods_unchanged=True,no_external_links=True,
            seconds=round(time.monotonic()-started,3))
