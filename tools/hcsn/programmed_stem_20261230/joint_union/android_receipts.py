"""Offline consistency checks for two app-only probes. No device connection."""
from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def read(k):return json.loads((D/k).read_bytes())
def check(x):
    if not x:raise ValueError('receipt')
def run():
    data=read('ANDROID.json')
    for packet in [data['first']]+data['retry']:
        j=packet['window']
        q=packet['result']
        rec=read('R%d.json'%j)
        build=read('B%d.json'%j)
        check(not build['permissions'] and build['signature_verified'] and 'package' not in build)
        check(q['hardware']=='Droidloom' and q['api']==37 and q['abi']=='x86_64')
        check(q['uninstalled'] and q['test_only'] and q['signed_digest_verified'] and not q['permissions'])
        parts=rec['proof'].split('_')
        check(build['sources']['epc.dat']==parts[0])
        check(rec['aliases']==2 and rec['primitive']==393216 and rec['suite']['count']==66048)
        check(rec['suite']['answers']==parts[3])
        d=rec['digits']
        check(len(d)==64 and sha(d.encode())==q['input_digest'] and len(rec['answers'])==16)
        for i,a in enumerate(rec['answers']):
            x,y,z,h=map(int,d[4*i:4*i+4])
            check(a==x*49+y*7+z and h==(x+3*y+5*z+i)%7)
        if packet is data['first']:
            check(j==0 and not q['success'] and q['error']=='instrument undo')
            check(set(q['phases'])=={'ingest','interrupt'})
        else:
            check(q['success'] and set(q['phases'])=={'ingest','interrupt','undo','read'})
        for k,f in q['phases'].items():
            frames,touches=dict(ingest=(383,192),interrupt=(64,32),undo=(96,64),read=(32,0))[k]
            check(f['frames']==f['pixel_frames']==frames and f['touches']==touches)
            check(f['proof_match'] and f['private_presentation']==1 and not f['view_frames'] and not f['fallback_reason'])
            states=bytes()
            for i in range(32):
                code=11+10*int(d[2*i])+int(d[2*i+1])
                states+=bytes((i,code,1) if k in ['ingest','interrupt'] else (i,0,2))
            check(f['state']==sha(states))
            if k=='ingest':check(f['saves']==f['recall']==f['blocked']==f['retried']==32)
            if k=='interrupt':check(f['rolled']==32)
            if k=='undo':check(f['stale']==f['undo']==32)
    check([r['window'] for r in data['retry']]==[0,1])
    print('verified two runs and one earlier partial failure')
if __name__=='__main__':run()
