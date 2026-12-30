"""Open a separate local Calc profile. Model outputs are validated ASCII text. Formulas are constant."""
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
    import re
    check(digest(path)=='e5c12bcf6d5854434817b2bd14ac1135bb4d882529eabf9b6f1091b95c31991d','predictions')
    table=[]
    for i,line in enumerate(path.read_text('ascii').splitlines()):
        data=line.split('\t')
        check(len(data)==6 and all(re.fullmatch(r'[a-zA-Z ,]*',v)for v in data),'literal vocabulary')
        table.append((i,*data,int(data[0]!=data[2]),int(data[0]!=data[5])))
    check(len(table)==20000,'rows')
    return table
def run(path,ods):
    check(ods.is_absolute() and not ods.exists(),'new artifact')
    data=rows(path)
    cols=('Index','Seed','Visit','Selected','Greedy','Rejected','Rolled back','Changed','Miss after rollback')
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
            sheet.getCellRangeByName('K1:L1').setDataArray((('Changed','Residual'),))
            sheet.getColumns().getByIndex(10).Width=4000;sheet.getColumns().getByIndex(11).Width=4000
            sheet.getCellRangeByName('K2').Formula='=SUM(H2:H20001)'
            sheet.getCellRangeByName('L2').Formula='=SUM(I2:I20001)'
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
            check(total==sum(x[7] for x in data)==446 and filled==sum(x[8] for x in data)==0,'aggregation')
        finally:
            if doc is not None:doc.close(True)
            if app is not None:app.terminate()
            try:proc.wait(15)
            except subprocess.TimeoutExpired:
                proc.terminate();proc.wait(10)
    ods.chmod(0o600)
    return dict(input=digest(path),program=digest(Path(__file__)),ods=digest(ods),bytes=ods.stat().st_size,
                version=subprocess.check_output(['libreoffice','--version']).decode().strip(),opened=len(data),
                compared=9*len(data),changed=int(total),rollback_mismatches=int(filled),
                seconds=time.monotonic()-t)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
