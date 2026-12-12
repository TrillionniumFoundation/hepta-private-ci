"""Read-only independent rank encoder; imports no sampler or model program."""
from pathlib import Path
import hashlib
import json
import time

ROOT=Path(__file__).resolve().parent
FIELDS=('schema','deadline','initial_budget','target_tick','duration','drive','reliability',
        'read_price','read_delay','prior_distance','latency_price','repair_price','failure_probability')
EXPECTED={'EXECUTION_PLAN.json':'e17d22402db88cdf2e41a0599cab9b1550995c28513a41a3d0f27123224bfcac',
          'draw/RESULT.json':'530891a4f5aa537a2cd41ae512cc28734c0551a9f662308799ae3458a3505eb2',
          'draw/SCHEDULES.json':'85065838ac5de3b9f122e2a0b7975aab9248030c896079eda6a84758537f5f47',
          'draw/ENTROPY.jsonl':'13d859183d8d53ad7e4efc73a556d9038720b6d28a6f087ab49e92619e1d5c9b'}
count=0
def check(ok):
    global count
    count+=1
    assert ok,count
def encode(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def load(name):return json.loads((ROOT/name).read_bytes())

def main():
    start=time.perf_counter()
    for name,digest in EXPECTED.items():check(sha((ROOT/name).read_bytes())==digest)
    plan=load('EXECUTION_PLAN.json');draw=load('draw/RESULT.json');schedules=load('draw/SCHEDULES.json')
    check(plan['status']=='SEALED_BEFORE_ENTROPY' and draw['status']=='COMPLETE_ONE_DRAW')
    check(draw['model_calls']==draw['optimizer_calls']==0 and draw['entropy_requests']==256)
    check(draw['plan_sha256']==schedules['plan_sha256']==EXPECTED['EXECUTION_PLAN.json'])
    check(not draw['missing512_exclusion_proven'])
    for key,file in [('schedules','draw/SCHEDULES.json'),('entropy','draw/ENTROPY.jsonl')]:
        raw=(ROOT/file).read_bytes();check(draw[key]['sha256']==sha(raw) and draw[key]['bytes']==len(raw))
    known=set(load('inputs/known_history.json'));check(len(known)==17076)
    for name,n in [('inputs/previous_exposed64.json',64),('inputs/previous_exposed256.json',256)]:
        old=load(name)['worlds'];check(len(old)==n)
        for row in old:
            digest=sha(encode({k:row['public'][k] for k in FIELDS}))
            check(digest==row['schedule13_sha256']);known.add(digest)
    check(known==set(plan['excluded_schedule13']) and len(known)==plan['excluded_count']==17396)
    proto=load('inputs/protocol.json');worlds=schedules['worlds'];check(len(worlds)==256)
    records=[json.loads(s) for s in (ROOT/'draw/ENTROPY.jsonl').read_text().splitlines()]
    check(len(records)==512)
    selected=set()
    for i,world in enumerate(worlds):
        entropy,decision=records[2*i:2*i+2]
        domain='iid' if i<128 else 'ood';ordinal=i%128
        check(entropy['kind']=='entropy' and decision['kind']=='decision')
        check(entropy['request']==decision['request']==world['entropy_request']==i)
        check(entropy['domain']==decision['domain']==world['domain']==domain)
        check(decision['ordinal']==world['ordinal']==ordinal and decision['reason']=='accepted')
        cfg=proto['train_domain' if domain=='iid' else 'ood_domain']
        groups=[(k,cfg[n]) for k,n in [('duration','durations'),('drive','drives'),('reliability','reliabilities'),('read_price','prices'),('read_delay','delays')]]
        support=len(proto['prior_distances'])
        for _,choices in groups:
            check(len(set(choices))==len(choices)>0);support*=len(choices)**6
        check(support==(36691771392 if domain=='iid' else 417942208512))
        word=bytes.fromhex(entropy['hex']);check(len(word)==32)
        integer=int.from_bytes(word,'little');check(integer<(1<<256)//support*support)
        public=world['public'];rank=0
        for key,choices in groups:
            check(len(public[key])==6)
            for value in public[key]:
                check(value in choices);rank=rank*len(choices)+choices.index(value)
        choices=proto['prior_distances'];check(public['prior_distance'] in choices)
        rank=rank*len(choices)+choices.index(public['prior_distance'])
        check(rank==integer%support==decision['rank']==world['rank'])
        check(public['schema']=='joint-current-at-due-fixed-deadline-v1')
        check(public['deadline']==public['target_tick']==6 and public['initial_budget']==3)
        check(public['id']==f'hepta-joint-q91-blind256-20261205/v1/{domain}/{ordinal:04d}')
        for key in ('latency_price','repair_price','failure_probability'):check(public[key]==cfg[key])
        check(public['packets']==[f'not_read_{j}.json' for j in range(6)] and public['packet_sha256']==['0'*64]*6)
        check(set(public)==set(FIELDS)|{'id','packets','packet_sha256'})
        digest=sha(encode({k:public[k] for k in FIELDS}))
        check(digest==decision['schedule13_sha256']==world['schedule13_sha256'])
        check(sha(encode(public)+b'\n')==world['public_sha256'])
        check(digest not in selected and digest not in known);selected.add(digest)
    check(len(selected)==256 and selected.isdisjoint(known))
    for name,digest in EXPECTED.items():check(sha((ROOT/name).read_bytes())==digest)
    result={'status':'PASS_INDEPENDENT_DRAW_AUDIT','checks':count,'worlds':256,'known_excluded':17396,
            'entropy_requests':256,'recorded_rejections':0,'byte_hashes':EXPECTED,
            'new_entropy':0,'new_models':0,'new_optimizer_calls':0,
            'os_entropy_origin_or_global_host_history_authenticated':False,
            'wall_seconds':time.perf_counter()-start}
    with (ROOT/'DRAW_AUDIT_RESULT.json').open('xb') as f:f.write(encode(result)+b'\n')
    print(json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
