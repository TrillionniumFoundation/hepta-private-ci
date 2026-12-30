"""Export only bounded integers. Formula text is local and never taken from a request."""
import csv,io,os,shutil,subprocess,tempfile,zipfile
from pathlib import Path
from hashlib import sha256

MIME="application/vnd.oasis.opendocument.spreadsheet"
MANIFEST=f'''<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
<manifest:file-entry manifest:full-path="/" manifest:media-type="{MIME}"/>
<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>'''
BEGIN='''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content office:version="1.2" xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"><office:body><office:spreadsheet><table:table table:name="Review">'''
END='</table:table></office:spreadsheet></office:body></office:document-content>'


def ensure(ok):
    if not ok:raise ValueError("invalid worksheet")


def book(path,rows):
    parts=[BEGIN]
    for i,row in enumerate(rows,1):
        ensure(len(row)==8 and all(type(x) is int and 0<=x<=99999 for x in row))
        parts.append("<table:table-row>")
        for x in row:
            parts.append(f'<table:table-cell office:value-type="float" office:value="{x}"/>')
        for formula in (f"[.G{i}]-[.F{i}]",f"[.H{i}]-[.I{i}]"):
            parts.append(f'<table:table-cell table:formula="of:={formula}" office:value-type="float"/>')
        parts.append("</table:table-row>")
    parts.append(END)
    with zipfile.ZipFile(path,'x') as f:
        for name,data in (('mimetype',MIME),('META-INF/manifest.xml',MANIFEST),('content.xml',''.join(parts))):
            f.writestr(zipfile.ZipInfo(name),data.encode())


def review(rows):
    # Mandatory private user/network namespaces + fresh private profile, no inherited GUI/session.
    rows=list(rows)
    ensure(1<=len(rows)<=5000)
    with tempfile.TemporaryDirectory() as p:
        d=Path(p)
        (d/'out').mkdir()
        env=dict(HOME=p,TMPDIR=p,XDG_CONFIG_HOME=p,XDG_CACHE_HOME=p,XDG_DATA_HOME=p,
                 XDG_RUNTIME_DIR=p,LANG='C.UTF-8',PATH='/usr/bin:/bin',SAL_USE_VCLPLUGIN='svp')
        book(d/'lab.ods',rows)
        cmd=['unshare','-Urn',shutil.which('soffice'),'-env:UserInstallation='+(d/'profile').as_uri(),
             '--headless','--norestore','--nodefault','--nologo','--nofirststartwizard',
             '--convert-to','csv','--outdir','out','lab.ods']
        r=subprocess.run(cmd,cwd=d,env=env,capture_output=True,timeout=180)
        ensure(r.returncode==0)
        data=(d/'out/lab.csv').read_bytes()
        ensure(len(data)<=len(rows)*90)
        reply=[tuple(map(int,z)) for z in csv.reader(io.StringIO(data.decode("ascii"))) if z]
        ensure(len(reply)==len(rows) and all(len(x)==10 for x in reply))
        ensure(all(x[-2:]==(x[6]-x[5],x[7]-x[6]+x[5]) for x in reply))
        return reply,dict(count=len(reply),ods=sha256((d/'lab.ods').read_bytes()).hexdigest(),
                          csv=sha256(data).hexdigest(),nonzero_residuals=sum(bool(x[-1]) for x in reply),
                          recalculated=len(reply)*2)
