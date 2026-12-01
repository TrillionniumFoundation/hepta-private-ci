"""Frozen offline producer and exact independent verifier for general_delta.rs."""
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import time
import types
import zipfile

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parent
IO = Path('/tmp/hepta-wsp-3fa/general_delta_v1_io')
Q_ARCHIVE = ROOT/'Hepta_Q147_Advantage_Repair_and_Robust_Replay_20261201.zip'
U_ARCHIVE = ROOT/'Hepta_One_Unit_Weight_Compilation_Diagnosis_20261201.zip'
ORACLE = ROOT/'neuron_audit_repo/qualification/wsp_robust_actual_replay_20261201/validate.py'
ARMS = json.loads((HERE/'PROTOCOL.json').read_bytes())['arms']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save_new(name, data):
    with (HERE/name).open('x') as f:
        json.dump(data, f, indent=2)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def q(graph, state, action, values):
    if action in (0, 4, 5):
        return F(graph['terminal'][state][action])
    return sum((F(p)*(values[j]-F(fee)) for p,j,fee in graph['edges'][state][action-1]), F(0))


def optimal(graph, old):
    values = [F(0)]*len(old)
    actions = np.zeros(len(old), dtype=np.uint8)
    order = sorted(range(len(old)), key=lambda i:(graph['states'][i]['tick'],i), reverse=True)
    for i in order:
        choices = {a:q(graph,i,a,values) for a in range(6) if graph['masks'][i][a]}
        best = max(choices.values())
        action = int(old[i]) if choices[int(old[i])] == best else min(a for a,v in choices.items() if v==best)
        actions[i], values[i] = action,best
    return actions


def pinned_archives():
    protocol=json.loads((HERE/'PROTOCOL.json').read_bytes())
    q_raw,u_raw=Q_ARCHIVE.read_bytes(),U_ARCHIVE.read_bytes()
    assert digest(q_raw)==protocol['source_archives']['q147']
    assert digest(u_raw)==protocol['source_archives']['one_unit']
    return q_raw,u_raw


def worlds(archive_bytes):
    with zipfile.ZipFile(io.BytesIO(archive_bytes[0])) as qz, zipfile.ZipFile(io.BytesIO(archive_bytes[1])) as uz:
        for ordinal in range(128):
            prefix = f'repair/confirmation/world_{ordinal:03d}/'
            gr = qz.read(prefix+'graph.private.json.gz')
            ar = qz.read(prefix+'arrays.private.npz')
            graph = json.loads(gzip.decompress(gr))
            original = np.load(io.BytesIO(ar), allow_pickle=False)
            record = json.loads(uz.read(f'one_unit_v2/observations/world_{ordinal:03d}.json'))
            assert digest(gr)==record['graph_sha256'] and digest(ar)==record['old_arrays_sha256']
            ur = uz.read(f'one_unit_v2/observations/world_{ordinal:03d}.npz')
            unit = np.load(io.BytesIO(ur), allow_pickle=False)
            old = original['KEEP_scores']
            assert np.array_equal(old.view(np.uint64), unit['KEEP_scores'].view(np.uint64))
            mask = np.asarray(graph['masks'], dtype=bool)
            old_actions = np.where(mask,old,-np.inf).argmax(1)
            sign = old.copy()
            for i,t in enumerate(graph['terminal']):
                if (t[4]>t[5] and old[i,4]<old[i,5]) or (t[5]>t[4] and old[i,5]<old[i,4]):
                    sign[i,4],sign[i,5] = old[i,5],old[i,4]
            opt = optimal(graph,old_actions)
            opt_scores = np.zeros_like(old)
            opt_scores[np.arange(len(old)),opt] = 1.
            scores = [old, original['EDIT_scores'], original['GD128_FULL_scores'],
                      original['GD128_EIGHTH_scores'], unit['PRUNE_Q_scores'],
                      unit['COMPILE_B_scores'], sign, opt_scores]
            assert len(scores)==len(ARMS)
            for score in scores:
                assert score.shape==(len(old),6) and np.isfinite(score).all()
            refs = {'graph_sha256':digest(gr),'old_arrays_sha256':digest(ar),'one_unit_arrays_sha256':digest(ur)}
            yield ordinal,graph,scores,refs


def prepare():
    started = time.process_time()
    archive_bytes=pinned_archives()
    IO.mkdir(exist_ok=False)
    records = []
    path = IO/'INPUT.private.bin'
    with path.open('xb') as f:
        f.write(b'HGDPv001'+struct.pack('<II',128,len(ARMS)))
        for ordinal,graph,scores,refs in worlds(archive_bytes):
            n=len(graph['states'])
            f.write(struct.pack('<II',n,graph['initial']))
            for i,state in enumerate(graph['states']):
                mask=sum(1<<a for a in range(6) if graph['masks'][i][a])
                f.write(struct.pack('<II',state['tick'],mask))
                f.write(np.asarray(scores[0][i],dtype='<f8').tobytes())
                f.write(np.asarray(graph['terminal'][i],dtype='<f8').tobytes())
                for row in graph['edges'][i]:
                    f.write(struct.pack('<I',len(row)))
                    for p,j,fee in row:
                        f.write(struct.pack('<dId',p,j,fee))
            for score in scores:
                f.write(np.asarray(score,dtype='<f8').tobytes())
            records.append({'world':ordinal,'states':n,'root':graph['initial'],**refs})
        f.flush();os.fsync(f.fileno())
    seal={'schema':'hepta.general-policy-delta.preparation.v1','worlds':records,
          'source_sha256':{n:digest((HERE/n).read_bytes()) for n in ['general_delta.rs','replay.py','controls.py','PROTOCOL.json','PROOF.md']},
          'input_bytes':path.stat().st_size,'input_sha256':digest(path.read_bytes()),
          'preparation_cpu_seconds':time.process_time()-started,
          'oracle_control_new_exact_optimal_DPs':128,'new_model_forwards':0,'new_training_steps':0,
          'new_holdout_worlds':0,'production_adoption':False}
    save_new('PRE_EXECUTION_SEAL.private.json',seal)
    print(json.dumps({k:v for k,v in seal.items() if k not in ['worlds','source_sha256']}))


def verify():
    started=time.process_time()
    seal=json.loads((HERE/'PRE_EXECUTION_SEAL.private.json').read_bytes())
    for n,h in seal['source_sha256'].items(): assert digest((HERE/n).read_bytes())==h
    assert digest((IO/'INPUT.private.bin').read_bytes())==seal['input_sha256']
    oracle_bytes=ORACLE.read_bytes()
    assert digest(oracle_bytes)=='c03df07b0595f043c31b3bf8309d3ccc15ca7733663ab7306188d7702e552449'
    oracle=types.ModuleType('exact_policy_oracle');oracle.__file__=str(ORACLE)
    exec(compile(oracle_bytes,str(ORACLE),'exec'),oracle.__dict__)
    raw=(IO/'OUTPUT.private.bin').read_bytes()
    assert raw[:8]==b'HGDOv001' and struct.unpack_from('<II',raw,8)==(128,len(ARMS))
    at=16;records=[];interval_checks=0;negative_advantage_nonnegative_delta=0
    dtype=np.dtype([('action','u1'),('bands','<f8',(4,2))])
    archive_bytes=pinned_archives()
    for ordinal,graph,scores,refs in worlds(archive_bytes):
        assert refs=={k:seal['worlds'][ordinal][k] for k in refs}
        n,root=struct.unpack_from('<II',raw,at);at+=8
        assert n==len(graph['states']) and root==graph['initial']
        old_band=np.frombuffer(raw,dtype='<f8',count=2*n,offset=at).reshape(n,2);at+=16*n
        mask=np.asarray(graph['masks'],dtype=bool)
        all_actions=[np.where(mask,s,-np.inf).argmax(1).astype(np.uint8) for s in scores]
        base=oracle.exact_values(graph,all_actions[0])
        for i,v in enumerate(base):
            assert F(old_band[i,0])<=v<=F(old_band[i,1]);interval_checks+=1
        row={'world':ordinal,'domain':'IID' if ordinal<64 else 'OOD','states':n,'arms':{}}
        for arm,actions in zip(ARMS,all_actions):
            observed=np.frombuffer(raw,dtype=dtype,count=n,offset=at);at+=65*n
            assert np.array_equal(actions,observed['action'])
            values=base if arm=='KEEP' else oracle.exact_values(graph,actions)
            deltas=[v-b for v,b in zip(values,base)]
            bands=observed['bands']
            local_negative=0;local_negative_native_certified=0;strict_tightened=0
            for i,(value,delta) in enumerate(zip(values,deltas)):
                for b,want in zip(bands[i],[value,delta,delta,delta]):
                    assert F(b[0])<=want<=F(b[1]);interval_checks+=1
                assert bands[i,3,0]>=max(bands[i,1,0],bands[i,2,0])
                assert bands[i,3,1]<=min(bands[i,1,1],bands[i,2,1])
                strict_tightened+=bool(bands[i,3,0]>bands[i,1,0] or bands[i,3,1]<bands[i,1,1])
                advantage=q(graph,i,int(actions[i]),base)-base[i]
                if advantage<0 and delta>=0:
                    local_negative+=1
                    local_negative_native_certified+=bool(bands[i,3,0]>=0)
            accepted=bool(np.all(bands[:,3,0]>=0))
            exact_noninferior=all(d>=0 for d in deltas)
            assert not accepted or exact_noninferior
            d=deltas[root]
            row['arms'][arm]={'root_gain_exact':[str(d.numerator),str(d.denominator)],
                 'root_gain_display':float(d),'root_native_interval':bands[root,3].tolist(),
                 'all_state_exact_noninferior':exact_noninferior,'all_state_native_certified':accepted,
                 'negative_states':sum(d<0 for d in deltas),'unresolved_states':int(np.sum((bands[:,3,0]<0)&(bands[:,3,1]>=0))),
                 'negative_advantage_but_nonnegative_delta_states':local_negative,
                 'negative_advantage_but_native_certified_states':local_negative_native_certified,
                 'coupling_strictly_tightens_independent_states':strict_tightened,
                 'changed_actions':int(np.sum(actions!=all_actions[0]))}
            negative_advantage_nonnegative_delta+=local_negative
        records.append(row)
    assert at==len(raw)
    summary=[]
    for domain in ['IID','OOD']:
        group=[r for r in records if r['domain']==domain]
        for arm in ARMS:
            rows=[r['arms'][arm] for r in group]
            gs=[F(*map(int,x['root_gain_exact'])) for x in rows]
            summary.append({'domain':domain,'arm':arm,'mean_root_gain':float(sum(gs,F(0))/64),
                'win_tie_loss':[sum(g>0 for g in gs),sum(g==0 for g in gs),sum(g<0 for g in gs)],
                'all_state_exact_noninferior_worlds':sum(x['all_state_exact_noninferior'] for x in rows),
                'all_state_native_certified_worlds':sum(x['all_state_native_certified'] for x in rows),
                'negative_states':sum(x['negative_states'] for x in rows),
                'unresolved_states':sum(x['unresolved_states'] for x in rows),
                'negative_A_nonnegative_delta_states':sum(x['negative_advantage_but_nonnegative_delta_states'] for x in rows),
                'negative_A_native_certified_states':sum(x['negative_advantage_but_native_certified_states'] for x in rows)})
    result={'schema':'hepta.general-policy-delta.exact-validation.v1','status':'PASS_ALL_INTERVAL_ENCLOSURES_ZERO_TOLERANCE',
        'states':sum(r['states'] for r in records),'worlds':128,'arms':ARMS,'interval_enclosure_checks':interval_checks,
        'new_exact_policy_DPs':128*len(ARMS),'optimal_control_DPs_recomputed_for_readback':128,
        'native_false_acceptances':0,'negative_advantage_nonnegative_delta_occurrences':negative_advantage_nonnegative_delta,
        'output_sha256':digest(raw),'output_bytes':len(raw),'verification_cpu_seconds':time.process_time()-started,
        'new_model_forwards':0,'new_training_steps':0,'new_holdout_worlds':0,'production_adoption':False,
        'posterior_or_transition_uncertainty_covered':False,'weights_and_environment_bound_inside_native':False,
        'summary':summary,'world_records':records}
    save_new('RESULT.private.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='world_records'}))


if __name__=='__main__':
    {'prepare':prepare,'verify':verify}[sys.argv[1]]()
