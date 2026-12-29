"""Verify original returned bytes, rounding certificates and trajectory equality."""
import json,hashlib,sys
from pathlib import Path
from fractions import Fraction
r=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def need(x,msg):
    if not x:raise ValueError(msg)
def checked(obj):
    Q=10**80
    need(obj['scale']==Q and obj['training_rows']==0 and obj['production'] is False,'scope')
    need(obj['method']=='outward-integer-sums-1' and obj['profile']=='synthetic-two-context-64-v1','profile')
    counts=dict(cost=488,context=8,num=480,den=480,gradient=480,cdf=62464)
    need(set(counts)==set(obj['stats']),'stats')
    for k,count in counts.items():
        row=obj['stats'][k]
        need(row['count']==count,'counters')
        a=row['min_twice_slack']
        b=row['max_width']
        need(type(a)is int and type(b)is int and 0<a<=Q and 0<=b<10**39,'rounding bounds')
        need(a*10**7>4*Q,'slack')
    d=obj['traces']
    wire=json.dumps(d,sort_keys=True,separators=(',',':')).encode()
    need(sha(wire)==obj['traces_sha256']=='72e7494cdab05d923a446f2e708390e85fb4159fee27ddaeab879f89099442c3','trace')
    ties=0
    for v in d:
        t=v['states']
        for i,g in enumerate(v['gradient_ticks']):
            ties+=g%2
            need(t[i+1]==round(Fraction(2*t[i]-g,2)),'transition')
    need(ties==239,'ties')
def verify():
    body=(r/'cert183.py').read_bytes()
    digest=sha(body)
    need(digest=='4d54df57e5a445af6371e01ab81a6e1c59b1b854e2d220b1b61feff5b4bfaf3b','source')
    legacy=(r/'baseline.json').read_bytes()
    need(sha(legacy)=='cb62fbd1dafbd99bfb0a85e4847b76bdfe3c52db4b53b5a2dcf2f3a98c14609d','180 artifact')
    ev=json.loads((r/'evidence.json').read_bytes())
    need(all(e['exit']==0 and e['state']=='succeeded'for e in ev.values()),'exits')
    dispatch=ev['s183cert']['output']
    need('kaggle plan False NO_READY_ACCOUNT' in dispatch and 'colab execute True None REMOTE_TERMINAL' in dispatch,'providers')
    ref=None
    for h,tag in [('colab','s183receipt'),('rog','s183r'),('desktop','s183d')]:
        e=ev[tag]['output']
        b=(r/(h+'.json')).read_bytes()
        pair=str(len(b))+' '+sha(b)
        need(digest in e and pair in e,'receipt')
        if h=='colab':need('COLLECTED succeeded' in e and 'frozen collected183.json '+pair in e,'collection')
        a=json.loads(b)
        checked(a)
        need(a['traces']==json.loads(legacy)['traces'],'byte-for-byte decoded values')
        version=a.pop('python')
        if ref is None:ref=a
        need(ref==a,'portable')
    limit=Fraction(8*2048*60*65,2*2**64)
    need(limit<Fraction(174,10**14),'coupling')
    return {'training_rows':0,'production':False,'traces':8,'states':488,'gradient_steps':480,'updates_at_ties':239,
            'stats':ref['stats'],'cdf_decisions_in_draw_steps':61440,'sample_slots':983040,
            'conditional_union_bound':[limit.numerator,limit.denominator],'traces_sha256':ref['traces_sha256']}
if __name__=='__main__':
    output=json.dumps(verify(),sort_keys=True,indent=2)+'\n'
    if sys.argv[1:]==['--check']:need(output==(r/'result.json').read_text(),'summary')
    elif not sys.argv[1:]:sys.stdout.write(output)
    else:raise SystemExit('use --check')
