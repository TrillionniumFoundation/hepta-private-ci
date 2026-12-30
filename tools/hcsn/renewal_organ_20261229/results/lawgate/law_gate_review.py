"""Post-run independent audit. Needs the two registered files and the raw JSON output."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import subprocess
import sys

HOME=Path(__file__).resolve().parent
PINS={'law_gate_pre.py':'dd3eb2e5ee7fa8eabf749a876d798af5160bc40e2e42e6cfd4401c81779f125c',
      'LAW_GATE_PREREG_ZH.md':'394e5d4e61036783aae3acd7e17750a4e50ed55d9573fddf8d381d94d4d4ad76',
      'law_gate_receipt.json':'d716c78756432f3c2cd70fbf63fe285a6a097831b961161796a7be1619be7e51'}
BLOBS={'law_gate_pre.py':'6a4cd082a06d3c206c3ebb436b24382444baaf10',
       'LAW_GATE_PREREG_ZH.md':'1e5ae392e98097fa7efcd8a032ecafc970e6c0ea'}
def check(flag,why):
    if not flag: raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def inside(x,bracket):
    l,h=map(Q,bracket)
    check(l<=Q(x)<=h,'point not enclosed')
def exact_at_100_digits(new,policy):
    def value(p,x,y,c):
        # Independent second-moment form for the risk functional.
        m=p*x+(1-p)*y
        v=p*x*x+(1-p)*y*y-m*m
        answer=(m-((1+v).sqrt()-1)/2-c-D(new)/4096)/2
        check(-1<answer<0,'unexpected clipping')
        return answer
    counts=((160,208),(64,112)) if not new else ((153,176),(57,80))
    x,y=[value(D(row[z=='V'])/256,D(-1),D(0),D(1)/(64 if z=='V' else 128))
            for row,z in zip(counts,policy)]
    return (x,y,value(D(1)/16,x,y,D(1)/256))
def audit():
    data={f:(HOME/f).read_bytes()for f in PINS}
    for f,b in data.items():
        check(sha(b)==PINS[f],f)
        if f in BLOBS:
            git=b'blob '+str(len(b)).encode()+b'\0'+b
            check(hashlib.sha1(git).hexdigest()==BLOBS[f],f+' blob')
    receipt=json.loads(data['law_gate_receipt.json'])
    check(receipt['source_sha256']==PINS['law_gate_pre.py'],'recorded source')
    check(len(receipt['checks'])==379 and receipt['passed'] and
          all(item['pass_test']is True for item in receipt['checks']),'registered checks')
    check(receipt['pins']=={'absent-action':'rows','broken-count':'totals',
          'different-checkpoint':'identity','duplicate-blocks':'membership',
          'new-result':'support','outside-cost':'cost-bound','reverse-on-nested-pair':'nesting',
          'unknown-cost':'cost-contract','unknown-membership':'membership','wrong-history':'row-key'},
          'refusals')
    saved={'law_gate_first.status':b'0\n','law_gate_first.stderr':b''}
    for f,b in saved.items():
        if (HOME/f).exists(): check((HOME/f).read_bytes()==b,f)
    run=subprocess.run([sys.executable,'-I','-B','law_gate_pre.py'],cwd=HOME,capture_output=True)
    check(run.returncode==0 and run.stderr==saved['law_gate_first.stderr']
           and run.stdout==data['law_gate_receipt.json'],'replay mismatch')
    result=dict(registration_commit='2856e0a090aab1a886bae422051478db7e960566',
       registered_git_blobs=BLOBS,sha256=PINS,
       first_run={'command':'python3 -I -B law_gate_pre.py','exit_code':0,
          'stdout_file':'law_gate_receipt.json','stdout_bytes':len(run.stdout),
          'other_artifacts':{f:dict(utf8=b.decode(),sha256=sha(b))for f,b in saved.items()}},
       replay=dict(byte_identical=True,exit_code=run.returncode,stderr_bytes=len(run.stderr)),
       registered_checks=379,refusals=len(receipt['pins']),independent_decimal_precision=100)
    stages=receipt['stages']
    floors=[];count=0
    check(set(stages)=={'complete','rare','pending','none'},'cases')
    with localcontext()as ctx:
        ctx.prec=100
        roots={}
        inside(-D(5).sqrt()/8,receipt['examples']['unchanged'])
        for k in ('EE','EV','VE','VV'):
            old,new=[exact_at_100_digits(i,k)for i in (0,1)]
            gain=new[-1]-old[-1]
            roots[k]=dict(old=old[-1],new=new[-1],difference=gain)
            for case in stages.values():
                for model,vals in [('old',old),('new',new)]:
                    for tag,pt in zip(('rare','common','root'),vals):
                        rec=case['paths'][model][k][tag]
                        inside(pt,rec['known']);inside(pt,rec['bounds'])
                        count+=1
                row=case['comparison'][k]
                inside(gain,row['true_interval'])
                for floor in [row['separate'],row['model']]+[row[f][key]
                        for f in ('coupled','unrestricted') for key in ('weighted','simple')]:
                    # Stronger than comparing to the upper endpoint of the reference interval.
                    slack=Q(row['true_interval'][0])-Q(floor)
                    check(slack>0,'failed strict lower-endpoint audit')
                    floors.append(slack)
        for a in ('old','new'):
            best=max(v[a] for v in roots.values())
            for case in stages.values():
                opt=case['optima'][a]
                for pre in ('known_',''):
                    inside(best,[opt[pre+'lower'],opt[pre+'upper']])
        result.update(independent_roots=roots,paired_lower_bound_comparisons=len(floors),
           minimum_strict_slack=min(floors),independent_node_comparisons=count,passed=True)
    return result
if __name__=='__main__':print(json.dumps(audit(),default=str,sort_keys=True,indent=1))

