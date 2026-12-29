from pathlib import Path
import hashlib,sys,subprocess,json
D=Path(__file__).resolve().parent
def verify():
    f=D/'SHA256SUMS'
    if f.is_file():
        entries={s.split('  ',1)[1]:s.split('  ',1)[0]for s in f.read_text().splitlines()}
        for name,h in entries.items():
            if Path(name).name!=name or hashlib.sha256((D/name).read_bytes()).hexdigest()!=h:raise ValueError(name)
    sources=[str(Path(s).resolve())for s in sys.argv[1:]]
    for mode in ['-IB','-IBO']:
        for p in ['readback.py','test_readback.py']:
            r=subprocess.run([sys.executable,mode,p,*sources],cwd=D,capture_output=True,timeout=35)
            if r.returncode:raise RuntimeError(r.stderr.decode()[-900:])
            if p=='readback.py'and r.stdout!=(D/'result.json').read_bytes():raise ValueError('report')
            if p=='test_readback.py'and (b'Ran 3 tests in 'not in r.stderr or not r.stderr.endswith(b'\nOK\n')):raise ValueError('tests')
            print(mode,p,'OK')
    x=json.loads((D/'result.json').read_bytes())
    print(json.dumps(dict(callbacks=x['total'],assignments=x['simultaneous_assignments'],clockless=144,production=False,reran_native=False),sort_keys=True))
if __name__=='__main__':verify()
