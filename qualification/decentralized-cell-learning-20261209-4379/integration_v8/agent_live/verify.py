"""Verify the locked Python environment and fully rerun both offline exercises."""
from pathlib import Path
from importlib.metadata import version
from statistics import median
from math import ceil
import hashlib,json,subprocess,sys
D=Path(__file__).resolve().parent

def check(ok,why):
    if not ok:raise ValueError(why)

def main():
    pins=(D/'requirements.txt').read_bytes()
    check(hashlib.sha256(pins).hexdigest()=='1bb5395b18f92b50159856c5548256f0c15a982ff782f1da3e19a2f1a3a4155c','requirements digest')
    for row in pins.decode().splitlines():
        name,v=row.split()[0].split('==')
        check(version(name)==v,'dependency '+name)
    for file in ('run.py','interleave.py'):
        flag=['-S'] if sys.flags.no_site else []
        subprocess.run([sys.executable,'-B',*flag,file],cwd=D,check=True)
    t=json.loads((D/'TIMING.json').read_bytes())['runs']
    vals=[x/1e6 for case in t for x in case['refresh_ns']]
    check(len(t)==5 and len(vals)==100 and min(vals)>0,'measured runs')
    print('milliseconds from recorded sample',dict(end_to_end_median=median(x['end_to_end_ns']/1e6 for x in t),
          refresh_median=median(vals),refresh_p95=sorted(vals)[ceil(.95*len(vals))-1]))
if __name__=='__main__':main()
