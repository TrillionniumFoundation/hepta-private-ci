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
    check(digest(path)=='2d095d031370227bc8246c3e5302b40e6af7b7a6d2b0be7f024a6a1b120134d1','prediction digest')
    raw=path.read_bytes()
    check(len(raw)==8*7494 and max(raw)<=9,'shape')
    return [tuple([i]+list(raw[8*i:8*i+8])) for i in range(7494)]
def run(path,ods):
    check(ods.is_absolute() and not ods.exists(),'new artifact')
    data=rows(path)
    cols=('Ink row','Position','Stroke','Phase','Phase without feedback','Joint','Joint without feedback','Slanted stroke','Slanted joint')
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
            sheet.getCellRangeByName('A1:I1').setDataArray((cols,))
            for i in range(9):sheet.getColumns().getByIndex(i).Width=4750
            for i in range(0,len(data),4096):
                block=data[i:i+4096]
                sheet.getCellRangeByPosition(0,i+1,8,i+len(block)).setDataArray(tuple(block))
            sheet.getCellRangeByName('K1:L1').setDataArray((('Sum of digits','Count of digits'),))
            sheet.getColumns().getByIndex(10).Width=4000;sheet.getColumns().getByIndex(11).Width=4000
            sheet.getCellRangeByName('K2').Formula='=SUM(I2:I7495)'
            sheet.getCellRangeByName('L2').Formula='=COUNT(I2:I7495)'
            doc.calculateAll()
            doc.storeAsURL(ods.as_uri(),(prop('FilterName','calc8'),prop('Overwrite',False)))
            doc.close(True);doc=None
            doc=app.loadComponentFromURL(ods.as_uri(),'_blank',0,opts+(prop('ReadOnly',True),))
            doc.calculateAll()
            sheet=doc.Sheets.getByName('HCSN')
            check(tuple(sheet.getCellRangeByName('A1:I1').getDataArray()[0])==cols,'headers')
            for i in range(0,len(data),4096):
                expected=data[i:i+4096]
                got=sheet.getCellRangeByPosition(0,i+1,8,i+len(expected)).getDataArray()
                check(tuple(got)==tuple(expected),'reopen')
            total,filled=sheet.getCellRangeByName('K2:L2').getDataArray()[0]
            check(total==sum(x[8] for x in data)==29659 and filled==7494,'aggregation')
        finally:
            if doc is not None:doc.close(True)
            if app is not None:app.terminate()
            try:proc.wait(15)
            except subprocess.TimeoutExpired:
                proc.terminate();proc.wait(10)
    ods.chmod(0o600)
    return dict(input=digest(path),program=digest(Path(__file__)),ods=digest(ods),bytes=ods.stat().st_size,
                version=subprocess.check_output(['libreoffice','--version']).decode().strip(),opened=len(data),
                compared=9*len(data),sum_digits=int(total),numeric_digits=int(filled),
                seconds=time.monotonic()-t)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
