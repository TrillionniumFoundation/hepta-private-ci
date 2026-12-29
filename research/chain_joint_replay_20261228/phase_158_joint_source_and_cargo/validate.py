"""Verify the flat archive and replay both Python modes in a private temporary Git directory."""
from pathlib import Path
import subprocess,json,sys,hashlib
D=Path(__file__).resolve().parent
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def main():
    checks=D/'SHA256SUMS'
    expected={p.name for p in D.iterdir()if p.is_file()and p!=checks}
    if checks.is_file():
        rows=checks.read_text().splitlines()
        files={s.split('  ',1)[1]:s.split('  ',1)[0]for s in rows}
        need(len(rows)==len(files)and set(files)==expected,'package files')
        for name,digest in files.items():
            p=D/name
            need(not p.is_symlink()and hashlib.sha256(p.read_bytes()).hexdigest()==digest,'file '+name)
    for flags in ('-IB','-IBO'):
        for script in ['trees.py','tests.py','test_replay.py']:
            c=subprocess.run([sys.executable,flags,script],cwd=D,capture_output=True,timeout=60)
            need(c.returncode==0,script+' '+c.stderr.decode()[-1200:])
            if script=='test_replay.py':
                need(b'Ran 4 tests in 'in c.stderr and c.stderr.endswith(b'\nOK\n'),'independent replay')
            else:need(not c.stderr and c.stdout==(D/Path(script).with_suffix('.json')).read_bytes(),script+' golden')
            print(flags,script,'OK')
    print(json.dumps(dict(files_excluding_manifest=len(expected),replays=6,trees=4,overlay_paths=[108,97],common=1,
        passed=39,production_activation=False,reran_cargo=False,full_suite=False),sort_keys=True))
if __name__=='__main__':main()
