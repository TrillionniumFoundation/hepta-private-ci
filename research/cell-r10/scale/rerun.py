"""Run on disposable data, leaving both source and original timings untouched."""
from pathlib import Path
import sys,tempfile,subprocess,shutil
HERE=Path(__file__).resolve().parent
def main(data,dest):
    assert __debug__
    dest.mkdir(parents=True,exist_ok=False)
    def run(script,*args):
        subprocess.run([sys.executable,'-B',str(HERE/script),*map(str,args)],check=True,cwd=dest)
    with tempfile.TemporaryDirectory()as tmp:
        base=Path(tmp)
        run('pack.py',base,data)
        for file in ('build.json','wiki.truth','ins.truth'):
            shutil.copyfile(base/file,dest/file)
        run('measure.py',base,dest)
        run('handoff.py',base,dest)
        run('forecast.py',dest)
        run('outside.py',base,dest)
        run('online.py',base,dest)
        run('roles.py',base,dest)
        run('score_roles.py',dest,'--write')
        run('analyze.py',dest,'--write')
        run('score_online.py',dest,'--write')
        run('verify.py',dest)
if __name__=='__main__':
    main(*[Path(x).resolve()for x in sys.argv[1:]])
