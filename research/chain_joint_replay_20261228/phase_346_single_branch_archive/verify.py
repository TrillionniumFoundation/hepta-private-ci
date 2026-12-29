"""Check historical output reservations from the saved events. No model imports."""
from pathlib import Path
import runpy,hashlib,json,struct
d=Path(__file__).resolve().parent
def need(x):
    if not x:raise ValueError('receipt mismatch')
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
def digest(obj):return sha(canonical(obj))
core=runpy.run_path(str(d/'owner.py'))
raw=(d/'record.json').read_bytes()
need(sha(raw)=='c6466eff7aafc28ecca6e182d49ddb3fa75f6aed419dfcbfb5e6ff2f4026eb6b')
data=json.loads(raw)
need(data['new_model_calls']==data['new_native_calls']==0 and not data['adoption']and not data['production'])
o=data['ledger'];p=data['phases']
out=core['case']({'name':'exact_hia_archive','passed':True,'details':o})
need(out['outcomes']==dict(succeeded=20,stopped=20))
need(out['events']==dict(create_run=1,register=20,admit=40,complete=40,restore=20))
need(not any(out['remaining'].values()))
for v in out['by_outcome'].values():
    need(v==dict(dense_macs=0,events=20,neural_calls=0,output_bytes=80))
need(p['check_pending']==dict(rejected=1,reserved_events=1,reserved_bytes=4,outputs=0))
need(sum(s.get('rejected',0)for s in p.values())==102)
need(o['run']['maximum_operations']==40)
code='observed-u32le-v1'
index={e['operation_id']:e for e in o['operations']}
expected=json.loads((d/'hia-replay.json').read_bytes())
seen=set()
need(len(p['early']['words'])==len(p['late']['words'])==20)
for i in range(20):
    words=[bytes.fromhex(p[n]['words'][i])for n in ('early','late')]
    a,b=[struct.unpack('<I',v)[0]for v in words]
    j=i%4
    row=expected['rows'][4*i+j]
    need(row[0]==i and row[1]==j and row[3:]==[a,b])
    for stage in (0,1):
        op=index['word.'+str(i)+'.'+str(stage)]
        need(op['process_id']==str(i))
        need(op['ticket']['action']==('late.'+str(j)if stage else 'early'))
        need(op['outcome']==('stopped'if stage else 'succeeded'))
        need(op['ticket']['frontier']['epoch']==stage)
        need(op['ticket']['cost']==dict(dense_macs=0,neural_calls=0,events=1,output_bytes=4))
        for rev,actual in [(stage,op['ticket']['frontier']['state_digest']),(stage+1,op['result_digest'])]:
            need(actual==digest([code,o['run']['objective'],i,rev,[a,b][:rev]]))
        seen.add(op['operation_id'])
need(len(seen)==40)
print("20 paths, 40 reserved events, 160 projected bytes, 20 restores, 1 separate pending reservation")
