"""Inject the bounded-memory native Calc backend only in the private origin subprocess."""
from pathlib import Path
import json
import sys
import subprocess
from tempfile import TemporaryDirectory
from booking_mirror_worker import REC_PIN
import booking_recovery_worker as worker

PROGRAM=Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/native/libreoffice-headless/libreoffice/program')
KIT=Path(__file__).resolve().with_name('booking_mirror_kit.py')


class Supervised(worker.Calc):
    def call(self,source,kind,target):
        before=worker.sha(source.read_bytes())
        out=target/'converted.ods'
        worker.must(not out.exists() and source.name in ('new.fods','drafts.ods'),'private export')
        with TemporaryDirectory(prefix='kit-',dir=self.root) as d:
            env=dict(HOME=d,TMPDIR=d,LD_LIBRARY_PATH=str(PROGRAM),PATH='/usr/bin:/bin',
                 SAL_USE_VCLPLUGIN='svp',SAL_DISABLE_OPENCL='1',SAL_DISABLE_CUPS='1',
                 LANG='C.UTF-8',MAX_CONCURRENCY='1',MALLOC_ARENA_MAX='1',OMP_NUM_THREADS='1')
            self.calls+=1
            child=subprocess.run([sys.executable,'-B',str(KIT),str(source),str(out)],
                                 cwd=d,env=env,capture_output=True,timeout=100)
            info=dict(kind=kind,returncode=child.returncode,stdout=child.stdout.decode('utf8','replace')[:300],
                      stderr=child.stderr.decode('utf8','replace')[-500:],regular=out.is_file() and not out.is_symlink())
            with (Path.cwd().parent/'office.jsonl').open('a',encoding='utf8') as audit:
                audit.write(json.dumps(info,separators=(',',':'))+'\n')
            worker.must(child.returncode==0 and info['regular'] and worker.sha(source.read_bytes())==before,
                        'native export failed')
        return out

    def reopen(self,active):
        native=worker.read_ods(self.path)
        with TemporaryDirectory(prefix='open-',dir=self.root) as d:
            parsed=worker.read_ods(self.call(self.path,'reopen-ods',Path(d)))
        worker.must(native==parsed==worker.matrix(active),'cold Kit readback')
        return native


if __name__=='__main__':
    worker.Calc=Supervised
    worker.main(sys.argv[1])
