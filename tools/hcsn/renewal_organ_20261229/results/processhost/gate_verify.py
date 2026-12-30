"""Offline check of public aggregate receipts only. No device access."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def check(x):
    if not x:raise ValueError("receipt agreement")
def sha(b):return hashlib.sha256(b).hexdigest()
def read(k):return json.loads((ROOT/k).read_bytes())
def verify():
    material=(ROOT/'process_gates.bin').read_bytes()
    ref=read('gate_reference.json')
    export=read('gate_export.json')
    pc=read('gate_pc.json')
    mobile=read('gate_mobile.json')
    race=read('gate_race.json')
    build=read('gate_build_public.json')
    check(export['material']['sha256']==ref['binary']==mobile['parameters']==sha(material))
    check(mobile['input']==ref['input']['sha256'] and pc['reference']==ref)
    check(pc['jvm_processes']==15 and pc['valid']==5 and pc['negative']==10)
    check(build['sha256']==mobile['apk'] and build['permissions']==mobile['permissions']==0)
    check(build['signature_verified']and mobile['verified'] and mobile['uninstalled'])
    check(sha((ROOT/'gate_probe.py').read_bytes())==mobile['program'])
    for k,h in build['sources'].items():check(sha((ROOT/k).read_bytes())==h)
    check(len(export['certificate']['checks'])==3)
    for c in export['certificate']['checks']:
        check(c['flips']==[2093,2156,2158]and c['eligible']==48 and c['single_changes']==283)
        check(all(c['decision']==e.split(',')[3]for e in ref['expected']))
    expected_ops="select init init select select select retain undo select retain reopen".split()
    generations=[-1,0,-1,-1,1,-1,1,2,-1,-1,2]
    for i,(q,op,gen)in enumerate(zip(mobile['readback'],expected_ops,generations,strict=True)):
        check(q['generation']==gen and q['operation']==op and q['altered']==(i==3))
        z='REJECTED' if gen<0 else str(gen)+','+ref['expected'][gen%2]
        check(sha(z.encode())==q['receipt_digest'])
    check(race['stale_rejected'] and race['old_copy_restore_accepted'])
    for op,row in race['races'].items():
        check(row['matched']+row['rejected']==3 and row['matched']==(3 if op in ('retain','reopen')else 1))
    return dict(cpu=pc['jvm_processes'],mobile=len(generations),concurrent_test=race['outer_jvms'],
                matched=True,previous_receipt_restore_remains_unsafe=True)
if __name__=='__main__':print(json.dumps(verify(),sort_keys=True))