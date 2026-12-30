"""Isolated Calc text cells, native save and cold reopen. No templates or macros."""
import ctypes as c
import os
from pathlib import Path
import shutil
import socket
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from booking_desk_gate import SLOTS,require,digest

NS={x:'urn:oasis:names:tc:opendocument:xmlns:'+x+':1.0' for x in ('office','table','text')}
for k,v in NS.items():
    ET.register_namespace(k,v)


def tag(prefix,name):
    return '{'+NS[prefix]+'}'+name


def offline():
    class Cmp(c.Structure):
        _fields_=[('arg',c.c_uint),('op',c.c_int),('a',c.c_uint64),('b',c.c_uint64)]
    sec=c.CDLL('libseccomp.so.2')
    sec.seccomp_init.restype=c.c_void_p
    ctx=c.c_void_p(sec.seccomp_init(c.c_uint32(0x7fff0000)))
    number=sec.seccomp_syscall_resolve_name(b'socket')
    rule=Cmp(0,1,socket.AF_UNIX,0)
    require(ctx and number>=0 and sec.seccomp_rule_add_array(ctx,0x50001,number,1,c.byref(rule))==0
            and sec.seccomp_load(ctx)==0,'offline guard')
    sec.seccomp_release(ctx)


def matrix(active):
    cols=['本地草稿 / Draft','服务 / Service','场地 / Venue','月日 / MM-DD','时间 / Time',
          '人数 / People','房间 / Rooms','晚数 / Nights']
    return [cols]+[[f'D{k:03d}']+['-' if d[key] is None else str(d[key]) for key in SLOTS]
                   for k,d in sorted(active.items())]


def flat(rows):
    root=ET.Element(tag('office','document'),{
        tag('office','version'):'1.3',
        tag('office','mimetype'):'application/vnd.oasis.opendocument.spreadsheet'})
    sheet=ET.SubElement(ET.SubElement(root,tag('office','body')),tag('office','spreadsheet'))
    table=ET.SubElement(sheet,tag('table','table'),{tag('table','name'):'Drafts'})
    for row in rows:
        line=ET.SubElement(table,tag('table','table-row'))
        for value in row:
            cell=ET.SubElement(line,tag('table','table-cell'),{tag('office','value-type'):'string'})
            text=ET.SubElement(cell,tag('text','p'))
            parts=value.split(' ')
            text.text=parts[0]
            for word in parts[1:]:
                ET.SubElement(text,tag('text','s')).tail=word
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)


def paragraph(p):
    s=p.text or ''
    for x in p:
        if x.tag==tag('text','s'):
            n=int(x.get(tag('text','c'),'1'))
            require(0<n<=128,'space count')
            s+=' '*n
        else:
            require(x.tag==tag('text','span'),'foreign text node')
            s+=paragraph(x)
        s+=x.tail or ''
    return s


def read_xml(raw):
    require(len(raw)<8388608 and b'<!DOCTYPE' not in raw,'document size or DTD')
    root=ET.fromstring(raw)
    tables=root.findall('./office:body/office:spreadsheet/table:table',NS)
    require(len(tables)==1 and tables[0].get(tag('table','name'))=='Drafts','sheet')
    result=[]
    for row in tables[0].findall('table:table-row',NS):
        items=[]
        for cell in row.findall('table:table-cell',NS):
            require(tag('table','formula') not in cell.attrib,'formula')
            parts=cell.findall('text:p',NS)
            if parts:
                require(len(parts)==1 and cell.get(tag('office','value-type'))=='string','cell type')
                n=int(cell.get(tag('table','number-columns-repeated'),'1'))
                require(1<=n<=8,'width')
                items.extend([paragraph(parts[0])]*n)
        if items:
            require(len(items)==8 and row.get(tag('table','number-rows-repeated'),'1')=='1','row')
            result.append(items)
    return result


def read_ods(site):
    with ZipFile(site) as z:
        require(z.read('mimetype')==b'application/vnd.oasis.opendocument.spreadsheet','ODS mime')
        require(z.getinfo('content.xml').file_size<=8388608,'ODS content size')
        return read_xml(z.read('content.xml'))


class Calc:
    def __init__(self,folder):
        self.root=folder
        self.path=folder/'drafts.ods'
        path='/usr/bin:/bin:/opt/codex/runtimes/codex-primary-runtime/dependencies/bin/override'
        self.exe=shutil.which('soffice',path=path) or shutil.which('libreoffice',path=path)
        require(self.exe is not None,'LibreOffice missing')
        self.calls=0

    def call(self,source,kind,target):
        with TemporaryDirectory(prefix='profile-',dir=self.root) as p:
            profile=Path(p)
            env=dict(HOME=p,TMPDIR=p,XDG_CONFIG_HOME=p,XDG_CACHE_HOME=p,XDG_DATA_HOME=p,XDG_RUNTIME_DIR=p,
                     LANG='C.UTF-8',PATH='/usr/bin:/bin',SAL_USE_VCLPLUGIN='svp',OMP_NUM_THREADS='1')
            command=[self.exe,'-env:UserInstallation='+(profile/'isolated').as_uri(),
                     '--headless','--nologo','--nodefault','--norestore','--nofirststartwizard']
            command+=['--convert-to',kind,'--outdir',str(target),str(source)]
            self.calls+=1
            r=subprocess.run(command,env=env,cwd=p,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
            out=target/(source.stem+'.'+kind.split(':')[0])
            require(r.returncode==0 and out.is_file() and not out.is_symlink(),
                    'offline conversion failed '+repr(r.stderr[-200:]))
            return out

    def reopen(self,active):
        before=digest(self.path.read_bytes())
        native=read_ods(self.path)
        with TemporaryDirectory(prefix='open-',dir=self.root) as d:
            fd=self.call(self.path,'fods:OpenDocument Spreadsheet Flat XML',Path(d))
            parsed=read_xml(fd.read_bytes())
        require(native==parsed==matrix(active),'independent spreadsheet readback')
        require(before==digest(self.path.read_bytes()),'reopen changed workbook')
        return native

    def save(self,active):
        rows=matrix(active)
        with TemporaryDirectory(prefix='save-',dir=self.root) as d:
            path=Path(d)/'new.fods'
            path.write_bytes(flat(rows))
            result=self.call(path,'ods:calc8',Path(d))
            require(read_ods(result)==rows,'pre-publish ODS mismatch')
            os.replace(result,self.path)
        return self.reopen(active)
