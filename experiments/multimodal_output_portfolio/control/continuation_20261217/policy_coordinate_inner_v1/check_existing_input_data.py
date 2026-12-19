import json,hashlib,struct,math
from pathlib import Path
from fractions import Fraction as Q
base=Path('/tmp/hepta_ndu_20261217/hildreth_slot_batch_490_originals/three_root_hildreth_slot_batch_v2')
manifest=json.loads((base/'ARTIFACT_MANIFEST.json').read_bytes())['files']
rows=[]; checks=[]
def yes(label,value):
    checks.append([label,bool(value)])
    if not value: raise ValueError(label)
def get(n):
    b=(base/n).read_bytes(); p=manifest[n]
    yes(n+':identity',len(b)==p['bytes'] and hashlib.sha256(b).hexdigest()==p['sha256'])
    return b
def ratio(p): return Q(int(p[0]),int(p[1]))
for split,prefix in [('train','calculation/joint_gated/round_01/actual'),('eval','calculation/joint_gated/eval_final')]:
    atoms=[]; public={}; group=[]
    for i in range(8):
        name=f'{prefix}/tree_{i:02d}.json'; raw=get(name); t=json.loads(raw)
        yes(name+':shape',(len(t['policy_nodes']),len(t['payloads']),len(t['leaves']))==(9,76,73))
        ks=[]
        for k,n in enumerate(t['policy_nodes']):
            p=struct.unpack('<5f',bytes.fromhex(n['policy_f32_hex']))
            h=struct.unpack('<16f',bytes.fromhex(n['state_f32_hex']))
            yes(name+f':node{k}:finite',all(math.isfinite(x) and x>0 for x in p) and all(math.isfinite(x) and abs(x)<=1 for x in h))
            menu=n['legal_actions']; vals=list(map(Q.from_float,p)); total=sum(vals[j] for j in menu)
            normal=[vals[j]/total if j in menu else Q(0) for j in range(5)]
            quotas=[(16-len(menu))*v for v in normal]; floor=[q.numerator//q.denominator for q in quotas]
            for j in sorted(menu,key=lambda j:(-(quotas[j]-floor[j]),j))[:16-len(menu)-sum(floor)]: floor[j]+=1
            count=[floor[j]+int(j in menu) for j in range(5)]
            yes(name+f':node{k}:counts',count==n['integer_counts'] and [ratio(x) for x in n['normalized_represented_probabilities']]==normal)
            binding=(n['state_f32_hex'],n['remaining_refines'],tuple(menu),n['policy_f32_hex'],tuple(count))
            yes(name+f':node{k}:alias',public.setdefault(n['public_history_sha256'],binding)==binding)
            if len(menu)==5: yes(name+f':node{k}:ratio',max(vals)/min(vals)<Q(47,2))
            ks.append(count)
        counts=[64*ks[0][4]]
        for a in range(4):
            for sigma in range(2):
                c=ks[1+2*a+sigma]; counts.append(2*ks[0][a]*c[4])
                counts.extend(ks[0][a]*c[b] for b in range(4) for _ in range(2))
        yes(name+':all73counts',[x['count'] for x in t['leaves']]==counts and sum(counts)==1024)
        for j,l in enumerate(t['leaves']):
            qs=[ratio(t['payloads'][q]['quality']) for q in l['payload_ids']]
            quality=sum(qs)/8+min(qs)/2; fee=Q(9+5*l['depth']+int(l['depth']<2),64)
            reward=quality-fee if l['structural_complete'] else Q(-1)
            yes(name+f':leaf{j}:arithmetic',quality==ratio(l['quality']) and fee==ratio(l['fee']) and reward==ratio(l['reward']) and round(reward*2**32)==l['reward_q32_raw'])
            if l['count']>0: atoms.append({'count':l['count'],'reward_q32_raw':l['reward_q32_raw'],'continuation_f64_bits':'0000000000000000'})
        group.append(t['video_id'])
        rows.append({'name':name,'identity':manifest[name],'video_id':t['video_id'],'node_count':9,'leaf_count':73,'payload_count':76})
    law=json.dumps({'eta_f64_bits':'3ff0000000000000','atoms':atoms},sort_keys=True,separators=(',',':')).encode('ascii')
    yes(split+':exact-original-law',get(prefix+'/interval_input.json')==law and sum(x['count'] for x in atoms)==8192)
    yes(split+':reference-bound',json.loads(get(prefix+'/interval.json'))['input_sha256']==hashlib.sha256(law).hexdigest())
    rows.append({'cohort':split,'ids':group,'law_sha256':hashlib.sha256(law).hexdigest(),'law_bytes':len(law)})
cp=get('calculation/checkpoints/joint_gated_proposal_01.f32le')
layout=json.loads(get('calculation/checkpoints/joint_gated_proposal_01.layout.json'))
yes('checkpoint:all827123 finite boxed',len(cp)==3308492 and all(math.isfinite(x[0]) and abs(x[0])<=4 for x in struct.iter_unpack('<f',cp)))
pw=[r for r in layout['layout'] if r['name'] in ('policy_w','policy_b')]
yes('checkpoint:115-word policy segment',pw==[{'bytes':440,'name':'policy_w','offset':57088,'shape':[5,22]},{'bytes':20,'name':'policy_b','offset':57528,'shape':[5]}])
v=json.loads(get('calculation/verification.json')); d=json.loads(get('calculation/joint_gated/round_01/decision.json'))
yes('accepted generator same final',v['final_checkpoints']['joint_gated']['sha256']==d['retained_checkpoint_sha256']==hashlib.sha256(cp).hexdigest() and d['committed'])
result={'schema':'hepta.policy-inner.actual-input-pure-data-review.v1','checks_sha256':hashlib.sha256(json.dumps(checks,separators=(',',':')).encode()).hexdigest(),'failed_checks':[x for x in checks if not x[1]],'checks_count':len(checks),'all_passed':all(x[1] for x in checks),'rows':rows,
        'checkpoint_sha256':hashlib.sha256(cp).hexdigest(),'policy_w_nonzero_words':sum(x[0]!=0 for x in struct.iter_unpack('<f',cp[57088:57528])),
        'policy_b_nonzero_words':sum(x[0]!=0 for x in struct.iter_unpack('<f',cp[57528:57548])),
        'actor_executed':False,'new_candidates_executed':False,'interval_core_executed':False,'media_rescored':False,'scope':'existing stored bytes, rational score/count arithmetic and manifest identities only'}
print(json.dumps(result,sort_keys=True,separators=(',',':')))

