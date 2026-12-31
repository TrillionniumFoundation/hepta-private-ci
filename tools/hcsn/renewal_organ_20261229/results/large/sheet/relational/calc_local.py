"""Private, read-only use of distribution LibreOffice components. No package manager writes."""
import os,subprocess,tempfile,shutil
from pathlib import Path
def overlay(pack,tgt):
    base=Path('/usr/lib/libreoffice')
    if not (base/'program/soffice.bin').is_file():raise ValueError('base')
    tgt.mkdir(mode=0o700)
    for source in [base]+[pack/'expanded'/name/'usr/lib/libreoffice'for name in ('libreoffice-base-core','libreoffice-uiconfig-calc','libreoffice-calc')]:
        if not source.is_dir():raise ValueError('package')
        for p in source.rglob('*'):
            rel=p.relative_to(source)
            dest=tgt/rel
            if not dest.parent.resolve().is_relative_to(tgt.resolve()):raise ValueError('overlay')
            if p.is_dir()and not p.is_symlink():
                dest.mkdir(exist_ok=True)
            elif str(rel)in ('program/soffice.bin','program/soffice','program/oosplash'):
                shutil.copyfile(p,dest)
                dest.chmod(0o700)
            elif str(rel)in ('program/fundamentalrc','program/bootstraprc','program/unorc','program/lounorc'):
                original=p.read_text()
                dest.open('x').write(original.replace('file:///usr/lib/libreoffice',tgt.as_uri()))
            elif dest.is_symlink():
                if dest.read_bytes()!=p.read_bytes():raise ValueError('different')
            else:dest.symlink_to(p)
    return tgt
def envargs(pack,lo,profile):
    plug=pack/'expanded/libwps-0.4-4/usr/lib/x86_64-linux-gnu'
    app=[str(lo/'program/soffice'),'--headless','--norestore','--nodefault','--nologo','--nofirststartwizard',
         '-env:UserInstallation='+(profile/'profile').as_uri(),'-env:BRAND_BASE_DIR='+lo.as_uri()]
    env={'PATH':'/usr/bin:/bin','HOME':str(profile),'XDG_RUNTIME_DIR':str(profile),'TMPDIR':str(profile),
        'SAL_USE_VCLPLUGIN':'svp','LANG':'C.UTF-8','LD_LIBRARY_PATH':str(lo/'program')+':'+str(plug)}
    return env,app
def smoke(pack,lo):
    import openpyxl as xl
    with tempfile.TemporaryDirectory(dir=pack,prefix='probe')as td:
        d=Path(td);(d/'out').mkdir()
        w=xl.Workbook();s=w.active;s['A1']=2;s['B1']=3;s['C1']='=A1+B1'
        w.save(d/'test.xlsx');w.close()
        env,cmd=envargs(pack,lo,d)
        args=['--convert-to','xlsx','--outdir',str(d/'out'),str(d/'test.xlsx')]
        q=subprocess.run(cmd+args,cwd=d,env=env,text=True,capture_output=True,timeout=35)
        print(q.returncode,q.stdout.replace(td,'DIR')[:250],q.stderr.replace(td,'DIR')[:250])
        if not (d/'out/test.xlsx').is_file():raise RuntimeError('no sheet')
        w=xl.load_workbook(d/'out/test.xlsx',data_only=True)
        v=w.active['C1'].value;w.close()
        if v!=5:raise ValueError('wrong sum')
        print('recalculated',v)
