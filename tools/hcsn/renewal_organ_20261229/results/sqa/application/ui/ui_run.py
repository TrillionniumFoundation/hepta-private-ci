"""Run isolated, generated Calc files. No workbooks or predictions are exported."""
import os,sys,json,subprocess,tempfile,shutil,time,hashlib
from pathlib import Path
import openpyxl
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from ui_cases import draw,build,text,check_package,need
def office_root():
    pos=(Path(shutil.which('soffice')).parent/'../../native/libreoffice-headless/libreoffice/program').resolve()
    need((pos/'libsofficeapp.so').is_file(),'kit library')
    return pos
def replay(rows,demo_folder=None):
    with tempfile.TemporaryDirectory(prefix='calc-window-sqa-')as t:
        p=Path(t).resolve()
        controls=[];bases=[]
        for i,(group,stratum,j,k,tab,question,choices,seed)in enumerate(rows):
            folder=p/str(i)
            folder.mkdir(mode=0o700)
            bases.append(build(folder/'input.xlsx',tab,seed))
            controls.append([len(tab)-1,len(tab[0]),question,choices])
        env=dict(PATH='/usr/bin:/bin',HOME=t,TMPDIR=t,SAL_USE_VCLPLUGIN='svp',LANG='C.UTF-8',
           XDG_CONFIG_HOME=t,XDG_CACHE_HOME=t,XDG_DATA_HOME=t,XDG_RUNTIME_DIR=t,QT_QPA_PLATFORM='offscreen')
        args=['/usr/bin/python3','-I','-B',str(ROOT/'ui_worker.py'),str(office_root())]
        if demo_folder is not None:
            need(rows==synthetic(),'only synthetic captures')
            args.append('demo')
        r=subprocess.run(args,
             input=json.dumps(controls).encode(),env=env,cwd=p,capture_output=True,timeout=360)
        if r.returncode:
            if demo_folder is not None:print(r.stderr.decode(errors='replace')[-1000:])
            raise ValueError('isolated application')
        evidence=json.loads(r.stdout)
        need(len(evidence)==len(rows),'inventory')
        for i,(row,base)in enumerate(zip(rows,bases)):
            tab=row[4]
            for f,choices in zip(['phase0','phase1','restored'],[*row[6],row[6][0]]):
                saved=p/str(i)/(f+'.xlsx')
                check_package(saved)
                book=openpyxl.load_workbook(saved,data_only=False,read_only=True,keep_links=False)
                try:
                    need(book.sheetnames==['Picks'],'sheet inventory')
                    cells=list(book.active.iter_rows(values_only=True))
                    found=set()
                    for r,record in enumerate(tab):
                        for c,v in enumerate(record):
                            z=cells[r+base][c*2+2]
                            need((z if z is not None else '')==text(v),'original changed')
                            flag=cells[r+base][c*2+1]
                            if not r:need(flag=='+','header')
                            else:
                                need(type(flag)in [int,float]and flag in [0,1],'invalid marker')
                                if flag:found.add((r-1,c))
                    need(found==set(map(tuple,choices)),'wrong selection')
                finally:book.close()
        if demo_folder is not None:
            demo_folder=Path(demo_folder)
            demo_folder.mkdir(mode=0o700,exist_ok=False)
            for name in ['empty','choice0','choice1']:
                shutil.copyfile(p/'0'/(name+'.png'),demo_folder/(name+'.png'))
        return evidence
def synthetic():
    t=[['Identifier','Value','Slot'],['alpha','001','=1+2'],['beta','+2','@x'],['same','same',''],['x','7','8']]
    return [('artificial','synthetic',0,0,t,'Click the relevant cells.',[[[0,0],[2,0],[2,1]],[[1,2],[3,0],[2,0]]],17)]

def audit(rows,receipts):
    from collections import Counter,defaultdict
    seen=defaultdict(Counter)
    for (s,g,j,k,tab,question,(prior,after),seed),obs in zip(rows,receipts):
        edits=len(set(map(tuple,prior))^set(map(tuple,after)))
        need(obs['pixel_rollback']and obs['mutations']==len(prior)+edits and obs['undo_events']==edits,'mutation tally')
        for label in ['all',s+'/'+g,g]:
            a=seen[label]
            a.update(obs)
            a.update(tasks=1,files=3,initial_selected=len(prior),replacement_selected=len(after),
                     changed=int(prior!=after),blank_initial=int(not prior),blank_replacement=int(not after))
    return {label:dict(t)for label,t in seen.items()}
def run(src,a,b):
    from ui_cases import INPUT,A,B
    started=time.monotonic()
    rows=draw(src,a,b)
    receipts=replay(rows)
    metrics=audit(rows,receipts)
    version=subprocess.run(['/usr/bin/python3','-I','-B','-c',
        'from PyQt5.QtCore import PYQT_VERSION_STR,QT_VERSION_STR; print(PYQT_VERSION_STR,QT_VERSION_STR)'],
        stdout=subprocess.PIPE,text=True,check=True).stdout.strip()
    return dict(scope='SQA TRAIN only',input_sha256=INPUT,g6_sha256=A,typed_sha256=B,
       platform='private Qt offscreen and LibreOfficeKit Calc',
       library=hashlib.sha256((office_root()/'libsofficeapp.so').read_bytes()).hexdigest(),
       pyqt_and_qt=version,prior_knowledge='coordinate targets and dimensions, no observed screen positions',
       query_source='precomputed text arms',screenshot_scope='own Qt window only',
       label_access=False,stored_real_images=0,
       metrics=metrics,seconds=round(time.monotonic()-started,3))
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1]=='demo':
        r=replay(synthetic(),sys.argv[2])
        print(json.dumps(audit(synthetic(),r)['all'],sort_keys=True))
    else:print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
