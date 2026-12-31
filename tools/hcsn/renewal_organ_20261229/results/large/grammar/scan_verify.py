"""Replay sealed predictions + official scores without keeping new records."""
from pathlib import Path
import os,shutil,hashlib,sys,subprocess,tempfile,time,json
ROOT=Path(__file__).resolve().parent
SOURCES=('scan_fetch.py','scan_blobs.json','scan_hia_gen.py','scan_hia.py','scan_machine.py','scan_project.py',
         'scan_predict.py','SCAN_PLAN_ZH.md','scan_executor.hepta','compiler.json','scan_eval.py',
         'scan_port.py','scan_port_test.py')


def main(deps):
    os.umask(0o077)
    runs=[]
    with tempfile.TemporaryDirectory(prefix='scan-replay-',dir=ROOT)as d:
        f=Path(d)
        (f/'corpus').symlink_to(ROOT/'corpus',target_is_directory=True)
        for n in SOURCES:
            shutil.copyfile(ROOT/n,f/n)
        for script,dest,opt in (('scan_predict.py','scan_predictions.json',[str(deps)]),
                                ('scan_eval.py','scan_score.json',[]),('scan_port_test.py','scan_port_result.json',[str(deps)])):
            start=time.perf_counter()
            run=subprocess.run([sys.executable,'-I','-B',script,*opt],cwd=f,timeout=300,capture_output=True)
            if run.returncode:
                raise RuntimeError(script+' exited '+str(run.returncode))
            actual=(f/dest).read_bytes()
            if actual!=(ROOT/dest).read_bytes():raise ValueError('replay divergence '+dest)
            record=dict(artifact=dest,sha256=hashlib.sha256(actual).hexdigest(),wall_seconds=round(time.perf_counter()-start,4))
            print(record,flush=True)
            runs.append(record)
    return runs


if __name__=='__main__':main(Path(sys.argv[1]).resolve())
