"""Calc output in the saved xedit document to seven-key, two-board records."""
import hashlib,json
from pathlib import Path
D=Path(__file__).resolve().parent
def encode(trace):
    assert trace['clean'] and trace['repaired']==16
    calc=trace['action']
    rows=calc['xedit_results']
    assert calc['ok'] and rows==calc['calc_results'] and len(rows)==16
    assert calc['private_display'] and calc['cleanup'] and calc['xedit_matches']==16
    assert hashlib.sha256(('\n'.join(rows)+'\n').encode()).hexdigest()==calc['xedit_digest']
    digits=[]
    for i,z in enumerate(rows):
        v=int(z)
        assert 0<=v<343 and str(v)==z
        a,b,c=v//49,v//7%7,v%7
        digits.extend((a,b,c,(a+3*b+5*c+i)%7))
    return ''.join(map(str,digits))
def decode(digits):
    if len(digits)!=64 or any(c not in '0123456' for c in digits):raise ValueError
    rows=[]
    for i in range(16):
        a,b,c,v=map(int,digits[i*4:i*4+4])
        if v!=(a+3*b+5*c+i)%7:raise ValueError
        rows.append(str(a*49+b*7+c))
    return rows
if __name__=='__main__':
    t=json.loads((D/'CALC.json').read_bytes())
    digits=encode(t)
    assert decode(digits)==t['action']['calc_results']
    bad=0
    for i,c in enumerate(digits):
        for v in '0123456':
            if v!=c:
                try:decode(digits[:i]+v+digits[i+1:])
                except ValueError:bad+=1
    assert bad==384
    print(json.dumps(dict(digits=digits,sha256=hashlib.sha256(digits.encode()).hexdigest(),
                          detected_single_changes=bad,rows=16,panels=32),indent=1,sort_keys=True))
