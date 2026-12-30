"""Only a fresh Calc instance on an empty synthetic workbook. No network listeners or current user docs."""
import json,sys,subprocess,secrets,time,tempfile,os,shutil,math
from pathlib import Path
from contextlib import contextmanager
from contract import HERE,HEADERS,values,oracle,fixture,need,sha256
import uno
from com.sun.star.beans import PropertyValue


def props(**kwargs):
    return tuple(PropertyValue(k,0,v,0) for k,v in kwargs.items())


@contextmanager
def calc(root):
    private='heptacalc'+secrets.token_hex(12)
    env={'HOME':str(root),'TMPDIR':str(root),'XDG_CONFIG_HOME':str(root/'config'),
         'XDG_CACHE_HOME':str(root/'cache'),'XDG_DATA_HOME':str(root/'local'),
         'LANG':'C.UTF-8','PATH':'/usr/local/bin:/usr/bin:/bin','SAL_USE_VCLPLUGIN':'svp'}
    args=[shutil.which('soffice'),'-env:UserInstallation='+(root/'profile').as_uri(),
          '--headless','--nologo','--nodefault','--nofirststartwizard','--norestore',
          '--accept=pipe,name='+private+';urp;StarOffice.ComponentContext']
    proc=subprocess.Popen(args,env=env,stdin=subprocess.DEVNULL,cwd=root,
                          stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    desk=None
    try:
        local=uno.getComponentContext()
        resolve=local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',local)
        limit=time.monotonic()+35
        while time.monotonic()<limit:
            if proc.poll() is not None: raise RuntimeError('Calc process stopped before connection')
            try:
                ctx=resolve.resolve('uno:pipe,name='+private+';urp;StarOffice.ComponentContext')
                break
            except Exception:
                time.sleep(.25)
        else: raise TimeoutError('local office readiness')
        desk=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
        need(not desk.getComponents().hasElements())
        yield desk
    finally:
        if desk is not None:
            desk.terminate()
        try: proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=8)


@contextmanager
def document(desk,path=None):
    target='private:factory/scalc' if path is None else path.as_uri()
    doc=desk.loadComponentFromURL(target,'_blank',0,props(Hidden=True,MacroExecutionMode=uno.getConstantByName(
        'com.sun.star.document.MacroExecMode.NEVER_EXECUTE'),UpdateDocMode=uno.getConstantByName(
        'com.sun.star.document.UpdateDocMode.NO_UPDATE')))
    need(doc is not None and doc.supportsService('com.sun.star.sheet.SpreadsheetDocument'))
    try:
        yield doc,doc.getSheets().getByIndex(0)
    finally:
        doc.setModified(False)
        doc.close(True)


def formula(op,col):
    need(type(op)==type(col)==int and 0<=op<6 and 0<=col<4)
    k='ABCD'[col]
    if op==0: return '='+k+'2'
    return '='+('','MAX','MIN','COUNT','SUM','AVERAGE')[op]+'('+k+'2:'+k+'13)'


def readback(doc,sheet,plan,rows):
    doc.calculateAll()
    need(tuple(map(tuple,sheet.getCellRangeByName('A2:D13').getDataArray()))==rows)
    pairs=[]
    actual=[]
    for k,(op,col) in enumerate(plan):
        cell=sheet.getCellByPosition(5,k+1)
        need(cell.getType().value=='FORMULA' and cell.getError()==0)
        need(cell.getFormula()==formula(op,col))
        a,b=oracle(op,col,rows)
        need(math.isclose(cell.getValue(),a/b,rel_tol=0,abs_tol=1e-10))
        actual.append(float(cell.getValue()).hex())
        pairs.append([a,b])
    return pairs,actual


def store(doc,f):
    need(not f.exists())
    doc.storeAsURL(f.as_uri(),props(FilterName='calc8',Overwrite=False))
    need(f.is_file() and f.stat().st_size>0)


def execute():
    wire,plan,calls=fixture()
    need(sha256(wire).hexdigest()=='a60e9196ade76a1a146733178f232f244ccc694dc8c42f13dced7b0d3f2f8fa8')
    data=values()
    changed=tuple(tuple(120 if i==0 and j==1 else x for j,x in enumerate(row)) for i,row in enumerate(data))
    with tempfile.TemporaryDirectory(dir=HERE) as root:
        folder=Path(root)
        first,second,last=[folder/n for n in ['base.ods','change.ods','restored.ods']]
        with calc(folder) as desk:
            with document(desk) as (doc,sheet):
                sheet.getCellRangeByName('A1:D1').setDataArray((tuple(HEADERS),))
                sheet.getCellRangeByName('A2:D13').setDataArray(data)
                for k,(op,col) in enumerate(plan):
                    sheet.getCellByPosition(5,k+1).setFormula(formula(op,col))
                base=readback(doc,sheet,plan,data)
                store(doc,first)
            with document(desk,first) as (doc,sheet):
                need(readback(doc,sheet,plan,data)==base)
                sheet.getCellByPosition(1,1).setValue(120.)
                updated=readback(doc,sheet,plan,changed)
                store(doc,second)
            with document(desk,second) as (doc,sheet):
                need(readback(doc,sheet,plan,changed)==updated)
                sheet.getCellByPosition(1,1).setValue(float(data[0][1]))
                need(readback(doc,sheet,plan,data)==base)
                store(doc,last)
            with document(desk,last) as (doc,sheet):
                need(readback(doc,sheet,plan,data)==base)
            need(not desk.getComponents().hasElements())
        modified=[i for i,(a,b) in enumerate(zip(base[1],updated[1])) if a!=b]
        need(modified and all(plan[i][1]==1 for i in modified))
        sizes=[p.stat().st_size for p in (first,second,last)]
    return dict(fixture='synthetic',model_sha256=wire[8:40].hex(),frame_sha256=sha256(wire).hexdigest(),
                hia_calls=calls,inputs=96,independent_operator_column_pairs=len(set(plan)),
                formula_reads=6*len(plan),saves=3,reopens=3,formulas_changed_by_value=len(modified),
                unaffected=len(plan)-len(modified),results=base[0],restored=True,ods_sizes=sizes,
                isolated=True,removed=not folder.exists(),authority='DENY_ALL',user_documents=0)


if __name__=='__main__':
    print(json.dumps(execute(),sort_keys=True,indent=1))
