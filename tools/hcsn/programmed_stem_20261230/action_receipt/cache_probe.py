"""Optional reproduction of the failed XLSX formula path. Synthetic numbers only."""
from pathlib import Path
import csv,json,os,shutil,subprocess,tempfile,xlsxwriter

def inspect():
    with tempfile.TemporaryDirectory() as p:
        d=Path(p)
        (d/"out").mkdir()
        env=dict(HOME=p,TMPDIR=p,XDG_CONFIG_HOME=p,XDG_CACHE_HOME=p,XDG_DATA_HOME=p,
                 XDG_RUNTIME_DIR=p,LANG='C.UTF-8',PATH='/usr/bin:/bin',SAL_USE_VCLPLUGIN='svp')
        with xlsxwriter.Workbook(d/'lab.xlsx',{'in_memory':True}) as book:
            s=book.add_worksheet("Read")
            s.write_row(0,0,['start','end','sum'])
            s.write(1,0,49)
            s.write(1,1,120)
            s.write_formula(1,2,'=B2-A2',None,-321)
            s.write_formula(1,3,'=B2-A2')
        cmd=['unshare','-Urn',shutil.which('soffice'),'-env:UserInstallation='+(d/'profile').as_uri(),
             '--headless','--norestore','--nodefault','--nologo','--nofirststartwizard']
        subprocess.run(cmd+['--convert-to','csv','--outdir','out','lab.xlsx'],
                       cwd=d,env=env,capture_output=True,timeout=180,check=True)
        with (d/'out/lab.csv').open() as f:
            a,b,c,e=map(int,list(csv.reader(f))[1])
        return dict(operands=[a,b],expected=b-a,with_cache=c,with_default_cache=e,
                    xlsxwriter=xlsxwriter.__version__)

if __name__=="__main__":print(json.dumps(inspect(),sort_keys=True,indent=2))
