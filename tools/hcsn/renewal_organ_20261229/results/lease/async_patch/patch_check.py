"""Check the standalone arithmetic and logic without the native compiler."""
from fractions import Fraction as F
import sys,json,struct
from pathlib import Path
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from patch_hia import source,bits,BANDS
from async_bound import need,certify
from patch_api import pack,unpack

def check():
    receipt=json.loads((HERE/'patch_report.json').read_text())
    for filename,expected in receipt['files'].items():
        need(sha256((HERE/filename).read_bytes()).hexdigest()==expected,'source mismatch')
    for mode,x in receipt['native'].items():
        need(sha256(source(mode)[1].encode()).hexdigest()==x['source'],'assembly')
    raw=json.loads((HERE.parent/'async_memory'/'async_report.json').read_text())
    cf=[[[float.fromhex(u)for u in row]for row in cs]for cs in raw['dyadic_rows']]
    proof=certify(cf)
    need(proof['classifier']==receipt['classifier'] and proof['margin']==receipt['margin'],'event partition')
    def f(i,x):
        d,r=cf[i][2][:2]
        return float(F(float(F(x)*F(d)))+F(r))
    a,b=.47,.9
    L,H=map(float.fromhex,[receipt['barriers']['lo_fixed'],receipt['barriers']['hi_fixed']])
    need(all(a<=f(i,a)<=f(i,b)<=b for i in range(3)),'outer interval')
    need(f(2,L)==L<H==f(2,H) and bits(H)==BANDS[0],'two basins')
    need(f(1,b)<=L and f(2,f(0,a))>=f(0,a) and f(0,f(0,a))>=H,'last-pulse cut')
    for i in [0,1]:need(bits(f(i,L))<BANDS[i+1]==bits(f(i,H)),'post-pulse split')
    for state in range(4):
        for bit in [0,1]:
            y=2*(state%2)+bit
            need(y//2+2*(state//2)==state,'undo')
    for n in range(8):
        x=[i%4 for i in range(n)]
        need(unpack(pack(x),n)==x,'checkpoint')
    print('PASS: event proof, exact round-to-nearest fences, native source hashes, packed payloads.')
    print('Fresh full-state collisions require patch_run.py.')
if __name__=='__main__':check()
