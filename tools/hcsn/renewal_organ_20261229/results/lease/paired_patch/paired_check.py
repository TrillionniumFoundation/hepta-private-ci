"""Arithmetic-only verification, plus exact regeneration of any recorded patch head."""
from pathlib import Path
from hashlib import sha256
import sys,json
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from paired_gate import BASE,LINES,Cover,canonical,key,sha,learn,changed,merge,edit,decide,matrices,need,Rejected
from paired_native import source

def main():
    r=json.loads((HERE/'paired_report.json').read_text())
    for file,h in r['scripts'].items():
        need(sha256((HERE/file).read_bytes()).hexdigest()==h,'script')
    template=json.loads((HERE.parent/'async_memory'/'async_report.json').read_text())
    cf=[[[float.fromhex(c)for c in row]for row in b]for b in template['dyadic_rows']]
    m=matrices(cf)
    def run(w,rows):
        q=0;x=[.5]*5
        for c in w:
            def forward(row):
                z=0.
                for a,u in reversed(list(zip(row,x))):
                    z=float(F(z)+F(float(a*F(u))))
                return float(F(z)+row[-1])
            x=list(map(forward,m[int(c)]))
            prev=q
            q,i=decide(rows,x,q)
        return x,prev,(q,i)
    w=r['work']
    arms={k:tuple(map(tuple,v))for k,v in w['arms'].items()}
    need(arms['base']==BASE and arms['full_q20']==LINES,'baseline')
    cov=Cover(cf)
    for tag,log in w['edits'].items():
        trigger=log['trigger']
        z,p,y=run(trigger,BASE)
        arm,calc=learn(cov,BASE,z,p,y,int(trigger[-1]),log['ray'])
        need(arm==arms[tag] and all(json.loads(json.dumps(v))==log[k]for k,v in calc.items()),'causal step')
    for tag in ('merge','ac'):cov.require(BASE,arms[tag],True)
    need(not set(changed(BASE,arms['b']))&set(changed(BASE,arms['c'])),'disjoint')
    bad=merge(BASE,arms['merge'],arms['ac'])
    need(bad==arms['bad_union'],'merge')
    try:cov.require(BASE,bad,True)
    except Rejected as exc:need(str(exc)==w['unsafe']['reason'],'rejection')
    else:raise ArithmeticError('false acceptance')
    for tag,v in r['diagnostic']['minimal'].items():
        need(run(v['ticks'],arms[tag])[2]==(v['memory'],v['symbol']),'negative witness')
    for k,row in arms.items():
        sid=key(row)if row!=LINES else sha(['reference-Q20',LINES])
        for mode,meta in r['native'][sid].items():
            need(sha256(source(row,mode).encode()).hexdigest()==meta['source'],'source digest')
    if len(sys.argv)>1:print(source(arms[sys.argv[1]],sys.argv[2]if len(sys.argv)>2 else 'patchstep'),end='')
    else:print('PASS: interval, grid witnesses, counterexample and source identity. Native/crash runs use paired_run.py.')
if __name__=='__main__':main()
