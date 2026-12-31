"""Replay the exact inequalities and reproduce both assembly programs without a compiler."""
import sys,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from async_bound import need,certify
from async_native import source

def check(root):
    sample=json.loads((root/'async_report.json').read_text())
    for file in ['async_run.py','async_native.py','async_limit.py','async_bound.py']:
        need(hashlib.sha256((root/file).read_bytes()).hexdigest()==sample['scripts'][file],'source fingerprint')
    rows=[[[float.fromhex(x)for x in row]for row in cs]for cs in sample['dyadic_rows']]
    proof=certify(rows)
    need(json.loads(json.dumps(proof))==sample['proof'],'certificate mismatch')
    programs={}
    for key,n in [('v9',6),('v9_extended',14)]:
        text=source(proof['inverse'],n)
        need(hashlib.sha256(text.encode()).hexdigest()==sample[key]['source'],'v9 assembly mismatch')
        programs[n]=text
    return programs
if __name__=='__main__':
    out=check(HERE)
    if len(sys.argv)==2:print(out[int(sys.argv[1])],end='')
    else:print('PASS: integer cover, inverse bounds, generated HIA-v9 sources (no native execution)')
