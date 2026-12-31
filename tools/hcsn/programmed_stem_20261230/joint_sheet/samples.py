"""Rebuild usable copies with tested caches and no editor metadata. Never overwrite user files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tempfile
import json,sys
import zipfile
import shutil

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from work import (Reader,STOCK,files,sha,grid,identity,verify,read_pixels,
                  expected,private,check_samples,capture)
from review import need
from ods import MIME,MANIFEST,cell,formulas


def replace_one(body,original,new):
    need(original in body)
    return body.replace(original,new,1)


def clean(book,plans,revision):
    with zipfile.ZipFile(book) as z:
        body=z.read('content.xml').decode()
    body=replace_one(body,cell(plans[0].row[-1],'edit'),cell(revision,'edit'))
    body=replace_one(body,'Paper sheets per design','Stock adjusted in F5')
    req=0
    planned=0
    for i,p in enumerate(plans,5):
        k,l,m=formulas(i)
        short=max(0,p.total-(revision if i==5 else p.row[-1]))
        for f,initial,updated in [(k,0,p.total),(l,0,short),(m,'PENDING','ADD' if short else 'READY')]:
            body=replace_one(body,cell(initial,'live',formula=f),cell(updated,'live',formula=f))
        req+=short
        planned+=p.total
    for f,v,key in [('SUM([.J5:.J10])',planned,'sum'),('SUM([.K5:.K10])',planned,'sum'),
                    ('IF(MAX([.L5:.L10])=9999;9999;SUM([.L5:.L10]))',req,'green')]:
        body=replace_one(body,cell(0,key,formula=f),cell(v,key,formula=f))
    with zipfile.ZipFile(book,'w') as z:
        for n,data in [('mimetype',MIME),('META-INF/manifest.xml',MANIFEST),('content.xml',body)]:
            z.writestr(zipfile.ZipInfo(n),data.encode(),compress_type=zipfile.ZIP_STORED if n=='mimetype' else zipfile.ZIP_DEFLATED)


def demo(room,page,reopen=False):
    reports=json.loads((HERE/'REPORT.json').read_text())
    data=files(room,Reader(page))
    results=[]
    for i,((raw,book,plans),log) in enumerate(zip(data,reports,strict=True)):
        _,f=grid(book.read_bytes())
        clean(book,plans,STOCK[i])
        result=verify(book.read_bytes(),raw,STOCK[i],f)
        need(identity(f)==log['formula_digest'] and identity(result)==log['values_digest'])
        results.append(dict(name=book.name,bytes=book.stat().st_size,sha256=sha(book.read_bytes())))
    if reopen:
        with private(room,[entry[1] for entry in data]) as windows:
            for i,w in enumerate(windows):
                w.focus('calc')
                w.ui.key('Escape','Escape')
                w.refresh()
                state=check_samples(w,expected(read_pixels(data[i][0]),STOCK[i]))
                need(state==reports[i]['after'])
                results[i]['reopened']=state
                results[i]['same_view']=capture(w)==reports[i]['changed_view']
    return results


if __name__=='__main__':
    scratch=HERE/'.scratch'
    scratch.mkdir(mode=0o700,exist_ok=True)
    if len(sys.argv)==3 and sys.argv[2]=='--reopen':
        with TemporaryDirectory(dir=scratch) as tmp:
            print(json.dumps(demo(Path(tmp),Path(sys.argv[1]),True),indent=1,sort_keys=True))
    elif len(sys.argv)==2:
        dest=Path(tempfile.mkdtemp(dir=scratch,prefix='samples-'))
        try:
            demo(dest,Path(sys.argv[1]))
        except BaseException:
            shutil.rmtree(dest)
            raise
        print(dest.relative_to(HERE))
    else:
        raise SystemExit('samples.py PAGE [--reopen]')
