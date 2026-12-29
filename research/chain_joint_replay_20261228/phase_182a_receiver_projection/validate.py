"""Check the offline package with ordinary and optimized Python."""
from pathlib import Path
import subprocess,sys,json,tempfile,hashlib
D=Path(__file__).resolve().parent
def require(cond,why):
    if not cond:raise ValueError(why)
def main():
    for mode in ['-IB','-IBO']:
        with tempfile.TemporaryDirectory()as new:
            temp=Path(new)/'records'
            test=subprocess.run([sys.executable,mode,'tests.py'],cwd=D,capture_output=True)
            require(test.returncode==0 and b'Ran 9 tests' in test.stderr,test.stderr.decode())
            proc=subprocess.run([sys.executable,mode,'verify.py','--check','--extract',str(temp)],cwd=D,capture_output=True)
            require(proc.returncode==0 and proc.stdout==(D/'verified.json').read_bytes(),proc.stderr.decode())
            require(hashlib.sha256((temp/'grid.log').read_bytes()).hexdigest()=='779c044459cdcae90151d88a8e27a8bfd78deadfafe85df687167ecb3b431742','native bytes')
            outcome=json.loads(proc.stdout)
            print(mode,'OK',len(list(temp.iterdir())),'recovered files')
    print(json.dumps(dict(cases=9,native_stores=outcome['native']['native_stores'],conditional_orders=outcome['finite']['ordered_words'],
          live_build_rerun=False,production_activation=False,unknown=outcome['unknowns'],open=outcome['open']),sort_keys=True))
if __name__=='__main__':main()
