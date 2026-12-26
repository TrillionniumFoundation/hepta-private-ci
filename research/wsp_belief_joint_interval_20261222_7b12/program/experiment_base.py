"""Frozen sampling, full original Actor, and truth-free controller interfaces."""
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import time
import numpy as np
from belief_intervals import guard, first_legal

EPSILON = F(1, 10**10)
BOX = F(1,16)
MUTABLE = np.r_[np.arange(144,192),195]
PROTECTED = np.r_[np.arange(144),np.arange(192,195)]
INPUT_PINS = {
    'e6.json.gz':'e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4',
    'B49_BODY196.f64le':'471acc6fb29e3d36f0093cf8c4bdd5bb20f3a8ee271730df63918283448f9f33',
    'gradient49.f64le':'c654ce8de4064c5cac86cd3b36e5d96db00dfcc115a35dd1717db701775fb2a6',
    'history6032.sha256.bin':'13e28124af53a131e0235fe385d08e8230e3eb6dd0a742cb1552986037694b09'}
ARMS = ('parent','old49','old_gradient49','lp49','adam49','brier_only',
        'stopping_only','joint_no_sign','joint','joint_gradient','unknown_joint','analytic_joint')


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    raw = value if isinstance(value,bytes) else (canonical(value)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return identity(raw)


def inputs(root):
    raw = {k:(root/k).read_bytes() for k in INPUT_PINS}
    for key,data in raw.items():
        assert hashlib.sha256(data).hexdigest() == INPUT_PINS[key], key
    model = json.loads(gzip.decompress(raw['e6.json.gz']))
    assert model['family']=='renewal' and model['head_dimensions']==[85,48,4]
    parent = np.r_[np.asarray(model['network']['w2']).ravel(),model['network']['b2']].astype('<f8')
    bodies = {'parent':parent,'old49':np.frombuffer(raw['B49_BODY196.f64le'],dtype='<f8').copy(),
              'old_gradient49':np.frombuffer(raw['gradient49.f64le'],dtype='<f8').copy()}
    for body in bodies.values():
        assert body.shape==(196,) and np.array_equal(body[PROTECTED].view('<u8'),parent[PROTECTED].view('<u8'))
    history = {raw['history6032.sha256.bin'][i:i+32] for i in range(0,193024,32)}
    assert len(history)==6032
    return model,bodies,history


def actor(I, model, body):
    artifact = copy.deepcopy(model)
    artifact['network']['w2'] = body[:192].reshape(4,48).tolist()
    artifact['network']['b2'] = body[192:].tolist()
    result = I.Actor(json.loads(canonical(artifact)))
    recovered = np.r_[result.network['w2'].ravel(),result.network['b2']]
    assert np.array_equal(recovered.view('<u8'),body.view('<u8'))
    return result


def sample(I, phase, blocks, known, folder):
    """Save entropy then all publics before any corresponding Actor forward."""
    tape = os.urandom(16*4096*2*blocks)
    save(folder/'entropy.bin',tape)
    accepted, ledger, frozen_exclusion = [], [], frozenset(known)
    for block in range(blocks):
        for domain_index,split in enumerate(('iid','ood')):
            domain = I.ctx.protocol['train_domain' if split=='iid' else 'ood_domain']
            definition = {'namespace':f'belief-joint-20261222/{phase}/b{block}',
                          'prior_distances':I.ctx.protocol['prior_distances']}
            count = 0
            for slot in range(4096):
                offset = 16*((2*block+domain_index)*4096+slot)
                rng = np.random.Generator(np.random.PCG64(int.from_bytes(tape[offset:offset+16],'big')))
                public = I.draw(definition,I.ctx,domain,rng,split,slot)
                signature = I.signature(public)
                digest = hashlib.sha256(signature.encode()).digest()
                used = digest in frozen_exclusion
                ledger.append({'block':block,'split':split,'slot':slot,'signature_sha256':digest.hex(),'accepted':not used})
                if used:
                    continue
                accepted.append({'world_id':public['id'],'world_index':len(accepted),'block':block,
                                 'split':split,'slot':slot,'signature_sha256':digest.hex(),'public':public})
                count += 1
                if count==16:
                    break
            assert count==16, 'fixed proposal cap exhausted; no replacement entropy'
    assert len(accepted)==blocks*32
    save(folder/'worlds.json',accepted)
    save(folder/'sampling.json',{'proposals':ledger,'history_count':len(known),
        'entropy':identity(tape),'all_publics_saved_before_forward':True,
        'fresh_entropy_calls':1,'peer_duplicates_retained':len(accepted)-len({r['signature_sha256'] for r in accepted}),
        'frozen_exclusion_within_phase':True,'independent_128bit_seed_per_proposal':True,
        'blocks_are_predeclared_reporting_groups_not_shared_RNG_streams':True})
    return accepted,set(known)|{bytes.fromhex(r['signature_sha256']) for r in accepted}


def physical_states(I, public):
    state_map = I.planning['enumerate_states'](I.ctx,public,True,5461)
    states = sorted(state_map.values(),key=lambda s:s['tick'])
    indices = {canonical(s):i for i,s in enumerate(states)}
    assert indices[canonical(I.ctx.initial(public))]==0
    masks = [I.ctx.legal(public,s) for s in states]
    return states,indices,masks


def structural_support(I,public,states,indices,actions):
    """Parent-selected physical successors, no posterior or probability access."""
    support = {0}
    for i,state in enumerate(states):
        if i not in support or actions[i] in (0,4,5):
            continue
        due = I.ctx.due_request(public,state,int(actions[i]))
        outcomes = [None] if due is None else [dict(failure=True,observation_tick=due)]+[
            dict(observation=y,observation_tick=due) for y in (0,1)]
        for completion in outcomes:
            support.add(indices[canonical(I.ctx.successor(public,state,int(actions[i]),completion))])
    return sorted(support)


def full_predictions(actors,public,states,masks,cost):
    result = {}
    for name,policy in actors.items():
        cpu,wall = time.process_time(),time.perf_counter()
        rows = [policy.predict(public,s) for s in states]
        cost['full_original_Actor_forwards'][name] = cost['full_original_Actor_forwards'].get(name,0)+len(rows)
        cost['forward_cpu_seconds'][name] = cost['forward_cpu_seconds'].get(name,0)+time.process_time()-cpu
        cost['forward_wall_seconds'][name] = cost['forward_wall_seconds'].get(name,0)+time.perf_counter()-wall
        result[name] = {'q':np.asarray([r['q'] for r in rows]),'belief':np.asarray([r['belief'] for r in rows]),
            'bank':np.asarray([r['bank'] for r in rows]),'mass':np.asarray([r['mass'] for r in rows]),
            'actions':np.asarray([first_legal(r['q'],m) for r,m in zip(rows,masks)],dtype=np.uint8)}
    parent = result['parent']
    for r in result.values():
        for key in ('mass','bank'):
            assert np.array_equal(r[key].view('<u8'),parent[key].view('<u8'))
        assert np.array_equal(r['q'][:,:4].copy().view('<u8'),parent['q'][:,:4].copy().view('<u8'))
    return result


def q_bounds(bank):
    q = F(float(bank[7]))
    low,high = max(F(0),q-EPSILON),min(F(1),q+EPSILON)
    lo,hi = float(low),float(high)
    if F(lo)>low:
        lo = math.nextafter(lo,-math.inf)
    if F(hi)<high:
        hi = math.nextafter(hi,math.inf)
    return lo,hi


def add_guards(predictions,masks,cost,collect_rows=False):
    parent = predictions['parent']
    specification = [('brier_only','old49','brier_only'),('stopping_only','old49','stopping_only'),
        ('joint_no_sign','old49','joint_no_sign'),('joint','old49','joint'),
        ('joint_gradient','old_gradient49','joint'),('unknown_joint','old49','joint'),('analytic_joint',None,'joint')]
    teacher = []
    for name,request,mode in specification:
        probabilities,actions = [],[]
        cpu,wall = time.process_time(),time.perf_counter()
        fallback = 0
        for i,mask in enumerate(masks):
            p0 = float(parent['belief'][i])
            proposed = float(parent['bank'][i,7] if request is None else predictions[request]['belief'][i])
            lo,hi = (F(0),F(1)) if name=='unknown_joint' else q_bounds(parent['bank'][i])
            row = guard(p0,proposed,parent['q'][i,:4].tolist(),mask,lo,hi,mode)
            probabilities.append(row['probability']); actions.append(row['action']); fallback+=row['fallback']
            if name=='joint' and collect_rows:
                row.update(parent=p0,requested=proposed,q_lower=lo,q_upper=hi)
                teacher.append(row)
        predictions[name] = {'belief':np.asarray(probabilities),'actions':np.asarray(actions,dtype=np.uint8)}
        cost['guards'][name] = dict(calls=cost['guards'].get(name,{}).get('calls',0)+len(masks),
            fallbacks=cost['guards'].get(name,{}).get('fallbacks',0)+fallback,
            cpu_seconds=cost['guards'].get(name,{}).get('cpu_seconds',0)+time.process_time()-cpu,
            wall_seconds=cost['guards'].get(name,{}).get('wall_seconds',0)+time.perf_counter()-wall)
    assert np.array_equal(predictions['unknown_joint']['belief'],parent['belief'])
    return teacher


def empty_cost():
    return dict(full_original_Actor_forwards={},forward_cpu_seconds={},forward_wall_seconds={},guards={},
                physical_price_status='Unpriced',guard_parent_reference_cost_included=True)
