"""Open a separate local Calc profile. All cells use numbers or fixed headers/formulas."""
import os,sys,subprocess,json,tempfile,secrets,struct,time,hashlib
from pathlib import Path
import uno
from com.sun.star.beans import PropertyValue
def prop(k,v):
    p=PropertyValue();p.Name=k;p.Value=v;return p
def check(x,why):
    if not x:raise ValueError(why)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(path):
    check(digest(path)=='3de4fe9d6d4704c2d53952a7e13b9ec95c4114e373a53e46f5b6f87f8902b84f','sealed consumer')
    raw=path.read_bytes();off=0;h=hashlib.sha256()
    data=[]
    for i in range(78186):
        j,code,n=struct.unpack_from('>III',raw,off)
        off+=12
        check(j==i and code<=49 and n<=43234,'schema')
        values=struct.unpack_from('>'+str(n)+'I',raw,off)
        check(all(1<=u<=43234 for u in values) and tuple(sorted(set(values)))==values,'set')
        h.update(struct.pack('>II',i,n));h.update(raw[off:off+n*4]);off+=n*4
        data.append((i,code,n,values[0] if n else 0))
    check(off==len(raw) and h.hexdigest()=='228118e30c3a2491bfb08a7b3d4e8f834732c293f8a5667620dc41229642907a','output')
    return data
def run(path,ods):
    check(ods.is_absolute() and not ods.exists(),'new artifact')
    data=rows(path)
    cols=('Request','Route','Number of answers','First entity ID')
    t=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="hepta_calc_") as tmp:
        folder=Path(tmp)
        label='hepta'+secrets.token_hex(14)
        channel='pipe,name='+label+';urp;StarOffice.ComponentContext'
        proc=subprocess.Popen(['libreoffice','--headless','--nologo','--nodefault','--nofirststartwizard',
            '-env:UserInstallation='+(folder/'profile').as_uri(),'--accept='+channel],
            cwd=tmp,env=dict(os.environ,HOME=tmp,TMPDIR=tmp,XDG_RUNTIME_DIR=tmp),
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        app=None;sheet=None;doc=None
        try:
            local=uno.getComponentContext()
            resolve=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
            for _ in range(240):
                try:
                    env=resolve.resolve('uno:'+channel);break
                except Exception:time.sleep(.1)
            else:raise RuntimeError('private Calc process unavailable')
            app=env.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',env)
            opts=(prop('Hidden',True),prop('MacroExecutionMode',0),prop('UpdateDocMode',0))
            doc=app.loadComponentFromURL('private:factory/scalc','_blank',0,opts)
            sheet=doc.Sheets.getByIndex(0);sheet.setName('HCSN')
            sheet.getCellRangeByName('A1:D1').setDataArray((cols,))
            for i in range(4):sheet.getColumns().getByIndex(i).Width=4750
            for i in range(0,len(data),4096):
                block=data[i:i+4096]
                sheet.getCellRangeByPosition(0,i+1,3,i+len(block)).setDataArray(tuple(block))
            sheet.getCellRangeByName('F1:G1').setDataArray((('Answer count','Rows answered'),))
            sheet.getColumns().getByIndex(5).Width=4000;sheet.getColumns().getByIndex(6).Width=4000
            sheet.getCellRangeByName('F2').Formula='=SUM(C2:C78187)'
            sheet.getCellRangeByName('G2').Formula='=COUNTIF(C2:C78187;">0")'
            doc.calculateAll()
            doc.storeAsURL(ods.as_uri(),(prop('FilterName','calc8'),prop('Overwrite',False)))
            doc.close(True);doc=None
            doc=app.loadComponentFromURL(ods.as_uri(),'_blank',0,opts+(prop('ReadOnly',True),))
            doc.calculateAll()
            sheet=doc.Sheets.getByName('HCSN')
            check(tuple(sheet.getCellRangeByName('A1:D1').getDataArray()[0])==cols,'headers')
            for i in range(0,len(data),4096):
                expected=data[i:i+4096]
                got=sheet.getCellRangeByPosition(0,i+1,3,i+len(expected)).getDataArray()
                check(tuple(got)==tuple(expected),'reopen')
            total,filled=sheet.getCellRangeByName('F2:G2').getDataArray()[0]
            check(total==sum(x[2] for x in data) and filled==78099,'aggregation')
        finally:
            if doc is not None:doc.close(True)
            if app is not None:app.terminate()
            try:proc.wait(15)
            except subprocess.TimeoutExpired:
                proc.terminate();proc.wait(10)
    ods.chmod(0o600)
    return dict(input=digest(path),program=digest(Path(__file__)),ods=digest(ods),bytes=ods.stat().st_size,
                version=subprocess.check_output(['libreoffice','--version']).decode().strip(),opened=len(data),
                compared=4*len(data),computed_answers=int(total),computed_nonempty=int(filled),
                seconds=time.monotonic()-t)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
