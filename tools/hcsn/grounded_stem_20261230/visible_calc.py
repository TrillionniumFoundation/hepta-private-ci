"""Direct LibreOffice Calc PDF export for two fixed, already accepted model batches."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

HERE=Path(__file__).resolve().parent
BASE=HERE if (HERE/'booking_desk_office.py').is_file() else HERE.parent/'booking_desk_lab'
PROGRAM=Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/native/libreoffice-headless/libreoffice/program')
sys.path.insert(0,str(BASE))
from booking_desk_gate import decode,proposal,canonical,require
from booking_desk_office import matrix,flat,read_ods,NS,tag

FIELDS=['tx','domain','venue','date','time','people','rooms','nights']
WIDTHS=(32,34,67,28,22,29,27,29)
BASELINE={
 'synthetic':('booking_desk_proposals.jsonl','d93ad614f8d52166c87463a8c78214a2288666a2b9114a81b8bf0f011affb5ed',
              [0,1,2,3],'bad981d019a287edafc39f2cd4307900d344809942a89b032293301458ec01ec'),
 'next':('booking_next_memory.jsonl','2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996',
         [15,42,59,70,72,98,99,119,134,136],'fb7e830dbd4341f3bebb3bfe78852ad4e5ebe35318e20496453fc17bef022057')}
for prefix,token in [('style','style'),('fo','xsl-fo-compatible'),('svg','svg-compatible')]:
    NS[prefix]='urn:oasis:names:tc:opendocument:xmlns:'+token+':1.0'
    ET.register_namespace(prefix,NS[prefix])


def visible_rows(case,check_dir=None):
    name,pin,indices,cell_pin=BASELINE[case]
    folder=BASE if case=='synthetic' else Path(check_dir if check_dir is not None else 'check')
    path=folder/name
    require(path.is_file() and not path.is_symlink(),'input')
    content=path.read_bytes()
    require(sha256(content).hexdigest()==pin,'proposal bytes')
    lines=content.splitlines()
    selected={}
    for i in indices:
        err,slot=proposal(decode(lines[i]))
        require(err is None,'unaccepted proposal')
        selected[i]=slot
    rows=matrix(selected)
    require(sha256(canonical(rows).encode()).hexdigest()==cell_pin,'cell transcript')
    return rows


def layout_for(n):
    unit=72/25.4
    x=[12]
    for w in WIDTHS:
        x.append(x[-1]+w)
    y=[12]+[26+12*i for i in range(n)]
    cells=[[[round(v*unit,4) for v in (x[c],y[r],x[c+1],y[r+1])] for c in range(8)] for r in range(n)]
    return dict(unit='pt',origin='top-left',page=0,width=297*unit,height=210*unit,
                fields=list(FIELDS),cells=cells)


def attr(items):
    return {tag(*name.split(':')):s for name,s in items.items()}


def add(root,element,**items):
    return ET.SubElement(root,tag(*element.split(':')),attr(items))


def design(rows,mode='regular'):
    require(mode in ('regular','narrow','invisible','collapsed','swap','clipped'),'style mode')
    root=ET.fromstring(flat(rows))
    # FODS is text only. Page layout, grid and typography are workbook styles, not a generated image.
    decl=ET.Element(tag('office','font-face-decls'))
    root.insert(0,decl)
    for face in ('Noto Sans CJK SC','DejaVu Sans'):
        add(decl,'style:font-face',**{'style:name':face,'svg:font-family':face})
    styles=ET.Element(tag('office','automatic-styles'))
    root.insert(1,styles)
    masters=ET.Element(tag('office','master-styles'))
    root.insert(2,masters)
    page=add(styles,'style:page-layout',**{'style:name':'pl1'})
    add(page,'style:page-layout-properties',**{'fo:page-width':'297mm','fo:page-height':'210mm',
         'style:print-orientation':'landscape','fo:margin-left':'12mm','fo:margin-right':'12mm',
         'fo:margin-top':'12mm','fo:margin-bottom':'12mm'})
    master=add(masters,'style:master-page',**{'style:name':'Master','style:page-layout-name':'pl1'})
    add(master,'style:header',**{'style:display':'false'})
    add(master,'style:footer',**{'style:display':'false'})
    add(styles,'style:style',**{'style:name':'tab','style:family':'table','style:master-page-name':'Master'})
    table=root.find('./office:body/office:spreadsheet/table:table',NS)
    table.set(tag('table','style-name'),'tab')
    for i,w in enumerate(WIDTHS):
        col=add(styles,'style:style',**{'style:name':'c'+str(i),'style:family':'table-column'})
        width=12 if mode=='narrow' and i==2 else w
        add(col,'style:table-column-properties',**{'style:column-width':str(width)+'mm'})
        table.insert(i,ET.Element(tag('table','table-column'),{tag('table','style-name'):'c'+str(i)}))
    for index,height in enumerate((14,12,2)):
        style=add(styles,'style:style',**{'style:name':'r'+str(index),'style:family':'table-row'})
        add(style,'style:table-row-properties',**{'style:row-height':str(height)+'mm','style:use-optimal-row-height':'false'})
    def make_style(name,bg,fg,points):
        st=add(styles,'style:style',**{'style:name':name,'style:family':'table-cell'})
        add(st,'style:table-cell-properties',**{'fo:background-color':bg,'fo:border':'0.24mm solid #80949D',
            'fo:padding':'0.8mm','style:vertical-align':'middle','fo:wrap-option':'no-wrap'})
        add(st,'style:paragraph-properties',**{'fo:text-align':'center'})
        add(st,'style:text-properties',**{'fo:font-size':str(points)+'pt','style:font-size-asian':str(points)+'pt',
            'style:font-name':'DejaVu Sans','style:font-name-asian':'Noto Sans CJK SC',
            'fo:font-weight':('bold' if name=='head' else 'normal'),'fo:color':fg})
    make_style('head','#173B50','#FFFFFF',9)
    make_style('light','#FFFFFF','#102535',10)
    make_style('shade','#EFF5F8','#102535',10)
    make_style('invisible','#FFFFFF','#FFFFFF',10)
    allrows=table.findall('table:table-row',NS)
    for r,row in enumerate(allrows):
        h=0 if r==0 else (2 if mode=='clipped' and r==1 else 1)
        row.set(tag('table','style-name'),'r'+str(h))
        if mode=='collapsed' and r==1:
            row.set(tag('table','visibility'),'collapse')
        for col,cell in enumerate(row.findall('table:table-cell',NS)):
            style='head' if not r else ('light' if r%2 else 'shade')
            if mode=='invisible' and r==1 and col==2:
                style='invisible'
            cell.set(tag('table','style-name'),style)
    if mode=='swap':
        i,j=allrows[1],allrows[2]
        where=list(table).index(i)
        table.remove(j)
        table.insert(where,j)
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)


def convert(folder,source,target):
    with TemporaryDirectory(prefix='kit-',dir=folder) as d:
        env=dict(HOME=d,TMPDIR=d,LD_LIBRARY_PATH=str(PROGRAM),PATH='/usr/bin:/bin',
                 SAL_USE_VCLPLUGIN='svp',SAL_DISABLE_OPENCL='1',SAL_DISABLE_CUPS='1',
                 LANG='C.UTF-8',MAX_CONCURRENCY='1',MALLOC_ARENA_MAX='1',OMP_NUM_THREADS='1')
        before=source.read_bytes()
        child=subprocess.run([sys.executable,'-B',str(HERE/'visible_calc_native.py'),str(source),str(target)],
                             cwd=d,env=env,capture_output=True,timeout=100)
        require(child.returncode==0 and target.is_file() and not target.is_symlink()
                and source.read_bytes()==before,'native conversion failed '+repr(child.stderr[-300:]))
        return int(child.stdout.strip())


@contextmanager
def experiment(case,check_dir=None,mode='regular'):
    rows=visible_rows(case,check_dir)
    with TemporaryDirectory(prefix='visible-calc-') as tmp:
        root=Path(tmp)
        src=root/'new.fods'
        ods=root/'drafts.ods'
        pdf=root/'drafts.pdf'
        src.write_bytes(design(rows,mode))
        m1=convert(root,src,ods)
        from_ods=read_ods(ods)
        m2=convert(root,ods,pdf)
        require(pdf.read_bytes().startswith(b'%PDF-'),'PDF output')
        yield pdf,layout_for(len(rows)),from_ods,rows,(m1,m2)


@contextmanager
def export_case(case,check_dir=None):
    with experiment(case,check_dir) as (pdf,layout,readback,rows,usage):
        require(readback==rows,'wrong workbook')
        yield pdf,layout
