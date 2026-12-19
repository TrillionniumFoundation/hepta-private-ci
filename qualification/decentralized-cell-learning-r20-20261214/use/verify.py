"""Read-only independent event interpreter and integer/wire reconstruction.

Does not call Book.consume, Book.statistics, Engine.expected or wire.evaluate.
SQLite archives are restored under this candidate directory and opened immutable.
"""
import argparse
import base64
from collections import Counter
from contextlib import closing
from fractions import Fraction as F
import hashlib
import json
import lzma
from pathlib import Path
import re
import sqlite3
import struct
import tempfile
from account import digest, enc, sha, PURPOSE_NAMESPACE
from replay import DECODER, SCHEMA, MODES, file_sha, read, simulations

HERE=Path(__file__).resolve().parent
Q=1<<24


def integer(n,lo=0):
    if type(n) is not int or n<lo:raise ValueError('strict integer')
    return n


def u(n):return struct.pack('>Q',n)
def i(n):return struct.pack('>q',n)
def vector(v):return u(len(v))+b''.join(i(x) for x in v)


def typed(cell,generation,encoder,x,w,b):
    """Separate implementation of the documented CellHeadV1 preimage."""
    prefix=u(len(cell))+cell+u(generation)+encoder
    h=hashlib.sha256(b'hepta.neuron.cell-head.v1'+prefix+u(len(x))+u(len(w)-2)+i(0)+
        vector([v for row in w for v in row])+vector(b)).digest()
    z=[]
    for row,bias in zip(w,b):
        numerator=bias*Q+sum(a*c for a,c in zip(row,x))
        z.append((1 if numerator>=0 else -1)*(abs(numerator)//Q))
    inp=hashlib.sha256(b'hepta.neuron.shared-encoder.input.q24.v1'+vector(x)).digest()
    feat=hashlib.sha256(b'hepta.neuron.shared-encoder.feature.q24.v1'+vector(x)).digest()
    act=sha(b'hepta.neuron.cell-head.action.v1'+prefix+h+inp+feat+vector(z[:-2])+
            i(z[-2])+i(z[-1])+bytes([z[-1]>0]))
    return h.hex(),act,z


class Model:
    def __init__(self,b):
        self.b=b
        self.w=[[row[j] for row in b['weights_q24'][:-1]] for j in range(5)]+[[0]*512]*2
        self.bias=b['weights_q24'][-1]+[0,0]
        self.enc=bytes.fromhex(digest(SCHEMA))
        d=b['device_profile']
        encoder=bytes.fromhex(digest(dict(features=d['features'],type='binary_q24',version=1)))
        self.device=typed(b'r20-telecom-merged',1,encoder,[0]*21,d['weights_q24'],d['bias_q24'])[0]
    def deployment(self,generation):
        integer(generation,1)
        h=typed(b'r20-use-original-ridge',generation,self.enc,[0]*512,self.w,self.bias)[0]
        return dict(schema='r20-local-complete-deployment-v1',profile='original-ridge-v1',
            generation=generation,language_head=h,encoder=SCHEMA,decoder=DECODER,
            device_head=self.device,device_machine_sha256=self.b['native_machine_sha256'],
            weights_i32le_sha256=self.b['weight_i32le_sha256'],source_pins=self.b['source_pins'],
            terminal_kind='retained-native-simulator-table-not-live-user-outcome')
    def claim(self,reg,snap):
        if enc(snap['deployment'])!=enc(self.deployment(snap['deployment']['generation'])):
            raise ValueError('descriptor mismatch')
        raw=bytes.fromhex(reg['input_hex']);assert len(raw)==64
        x=[Q*((raw[j//8]>>(j%8))&1) for j in range(512)]
        h,act,z=typed(b'r20-use-original-ridge',snap['deployment']['generation'],self.enc,x,self.w,self.bias)
        assert all(abs(v)<=8*Q for v in z) and z[-2:]==[0,0]
        msg=2*max(range(3),key=lambda j:z[j])+max(range(2),key=lambda j:z[3+j])
        pos=[reg['task_index'],MODES.index(reg['mode']),msg]
        t=dict(table_sha256=self.b['source_pins']['intent/evidence/table.json'],entry=pos,
            metrics=self.b['terminal'][pos[0]][pos[1]][pos[2]],device_head=self.device,
            device_machine_sha256=self.b['native_machine_sha256'])
        t['identity']=digest(t)
        return dict(schema='r20-local-use-claim-v1',purpose=reg['purpose'],task_key=reg['task_key'],
            mode=reg['mode'],revision=snap['revision'],head=snap['head'],frontier=snap['frontier'],
            registry_root=snap['registry_root'],input_sha256=sha(raw),language_head=h,
            action_digest=act,logits_q24=z[:5],message=msg,terminal=t)


def expected_registry(panel):
    result={}
    for row in panel['rows']:
        idx=row['task_index']
        task=digest(['tau-telecom-common-task-v1',panel['task_set_sha256'],panel['task_ids'][idx]])
        for mode in MODES:
            d=dict(namespace=PURPOSE_NAMESPACE,task_set_sha256=panel['task_set_sha256'],source_sha256=panel['source_sha256'][row['source']],
                   simulation_id=row['simulation_id'],mode=mode)
            purpose=digest(['r20-local-purpose-v1',PURPOSE_NAMESPACE,row['simulation_id'],mode])
            r=dict(purpose=purpose,descriptor=d,task_key=task,task_index=idx,mode=mode,
                   input_hex=row['input_hex'],utterance_sha256=row['utterance_sha256'])
            assert purpose not in result
            result[purpose]=r
    return result


def stats(reg,consumed,now):
    a={}
    for purpose,r in reg.items():
        v=a.setdefault((r['task_key'],r['mode']),[0,0,0]);v[0]+=1
        claim=consumed.get(purpose)
        if claim and now['active'] and all(claim[k]==now[k] for k in ('head','revision','frontier','registry_root')):
            v[1]+=1;v[2]+=claim['terminal']['metrics'][1]
    out={}
    for mode in sorted(MODES):
        values={k:v for (k,m),v in a.items() if m==mode}
        lo=sum((F(v[2],v[0]) for v in values.values()),F(0))/len(values)
        hi=sum((F(v[2]+v[0]-v[1],v[0]) for v in values.values()),F(0))/len(values)
        out[mode]=dict(task_denominator=len(values),planned_uses=sum(v[0] for v in values.values()),
            eligible_uses=sum(v[1] for v in values.values()),clean=sum(v[2] for v in values.values()),
            mean_clean_bounds=[str(lo),str(hi)],by_task=values)
    return out


def audit(path,registry,model):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        db.row_factory=sqlite3.Row
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not list(db.execute('PRAGMA foreign_key_check'))
        actual={r['purpose']:json.loads(r['body']) for r in db.execute('SELECT * FROM registry')}
        assert enc(actual)==enc(registry)
        root=digest([registry[k] for k in sorted(registry)])
        assert list(map(tuple,db.execute('SELECT * FROM metadata')))==[('registry_root',root)]
        attempts,requests,consumed,deployments={},{},{},{}
        previous='0'*64;counts=Counter();events=0;verified=0
        for row in db.execute('SELECT * FROM event ORDER BY seq'):
            assert row['seq']==events and row['previous']==previous
            assert row['hash']==digest([events,previous,row['body']])
            previous=row['hash'];events+=1
            body=json.loads(row['body']);kind,d=body['kind'],body['data'];counts[kind]+=1
            if kind=='genesis':
                assert events==1 and d['registry_root']==root and d['count']==len(registry)
                assert enc(d['deployment'])==enc(model.deployment(1))
                now=dict(revision=1,head=digest(d['deployment']),frontier=d['frontier'],
                         active=True,deployment=d['deployment'],registry_root=root)
                deployments[1]=now
            elif kind=='move':
                assert d['previous_revision']==now['revision'] and d['revision']==now['revision']+1
                assert type(d['active']) is bool and d['head']==digest(d['deployment'])
                assert enc(d['deployment'])==enc(model.deployment(d['deployment']['generation']))
                now={k:d[k] for k in ('revision','head','frontier','active','deployment')};now['registry_root']=root
                deployments[now['revision']]=now
            elif kind=='start':
                token=d['token'];assert type(token) is str and re.fullmatch('[0-9a-f]{64}',token)
                assert token not in attempts and type(d['external']) is bool
                integer(d['idx']);integer(d['revision'],1)
                if d['cap'] is not None:assert F(d['cap'])>=0
                attempts[token]=dict(token=token,idx=d['idx'],purpose=d['purpose'],revision=d['revision'],
                    cap=d['cap'],cost_lo=None,cost_hi=None,status='external_pending' if d['external'] else 'pending',
                    cpu_ns=None,claim=None)
            elif kind=='verify_begin':
                t=attempts[d['token']]
                assert t['status']=='pending' and t['cost_lo'] is None
                assert re.fullmatch('[0-9a-f]{64}',d['claim_sha256'])
                t['status']='verifying';t['claim']=d['claim_sha256']
            elif kind=='resolve':
                t=attempts[d['token']];c=d['claim'];assert t['status']=='verifying'
                assert t['claim']==digest(c) and t['cost_lo'] is None
                binding={k:now[k] for k in ('revision','head','frontier','registry_root')}
                assert enc(d['observed_binding'])==enc(binding) and d['observed_active'] is now['active']
                r=registry.get(t['purpose']);valid=False
                if r:
                    try:
                        rev=integer(c['revision'],1)
                        valid=enc(model.claim(r,deployments[rev]))==enc(c)
                        verified+=int(valid)
                    except (KeyError,ValueError,TypeError,AssertionError,IndexError):pass
                expected='invalid_claim'
                if valid:
                    if not now['active'] or any(enc(c.get(k))!=enc(v) for k,v in binding.items()):
                        expected='stale_or_withdrawn'
                    elif c['revision']!=t['revision'] or c['purpose']!=t['purpose']:
                        expected='ticket_conflict'
                    else:
                        prior_request=requests.get(t['idx']);old=consumed.get(r['purpose'])
                        if prior_request is not None and prior_request!=(r['purpose'],digest(c)):
                            expected='idx_conflict'
                        elif old is not None and enc(old)!=enc(c):
                            expected='purpose_already_consumed_by_another_claim'
                        else:
                            expected='replay' if old is not None else 'committed'
                            requests[t['idx']]=(r['purpose'],digest(c))
                            if old is None:consumed[r['purpose']]=c
                assert d['outcome']==expected,(d['outcome'],expected)
                t['status']=expected
            elif kind=='finish':
                t=attempts[d['token']]
                assert t['status'] not in ('pending','verifying') and t['cost_lo'] is None
                lo,hi=map(F,d['cost']);assert 0<=lo<=hi
                if t['cap'] is not None:assert hi<=F(t['cap'])
                integer(d['cpu_ns'])
                t.update(cost_lo=str(lo),cost_hi=str(hi),cpu_ns=d['cpu_ns'])
                if t['status']=='external_pending':t['status']='external_done'
            else:raise AssertionError('unknown event '+kind)
        assert {r['token']:dict(r) for r in db.execute('SELECT * FROM attempt')}==attempts
        assert {r['idx']:(r['purpose'],r['claim']) for r in db.execute('SELECT * FROM request')}==requests
        actual={r['purpose']:dict(r) for r in db.execute('SELECT * FROM consumed')}
        assert actual=={k:dict(purpose=k,claim=digest(c),body=enc(c),revision=c['revision']) for k,c in consumed.items()}
        actual={r['revision']:dict(r) for r in db.execute('SELECT * FROM deployment')}
        assert actual=={k:dict(revision=k,head=d['head'],frontier=d['frontier'],active=int(d['active']),body=enc(d['deployment']))
                        for k,d in deployments.items()}
        unbounded=[v['token'] for v in attempts.values() if v['cap'] is None and v['cost_lo'] is None]
        assert unbounded==[digest('unpriced-extraction-training-native-table-admin-research-audit')]
        assert attempts[unbounded[0]]['status']=='external_pending'
        finite=[v for v in attempts.values() if v['token'] not in unbounded]
        lo=sum((F(v['cost_lo']) if v['cost_lo'] is not None else F(0) for v in finite),F(0))
        hi=sum((F(v['cost_hi']) if v['cost_hi'] is not None else F(v['cap']) for v in finite),F(0))
        return dict(events=events,head=previous,consumed=len(consumed),requests=len(requests),
            attempts=len(attempts),verified_claims=verified,event_counts=dict(counts),
            local_cost=[str(lo),str(hi)],unbounded_cost_tickets=unbounded,
            statistics=stats(registry,consumed,now))


def source_inputs(tau,telecom,panel):
    manifest=read(telecom/'manifest.json')
    paths=sorted(k for k in manifest if '/results/' in k)
    split=read(tau/'data/tau2/domains/telecom/split_tasks.json')
    assert split['test']==panel['task_ids']
    want={(r['source'],r['simulation_id']):r for r in panel['rows']}
    seen=set();total=0
    for j,path in enumerate(paths):
        assert file_sha(tau/path)==manifest[path]==panel['source_sha256'][j]
        for rec in simulations(tau/path):
            total+=1
            r=want.get((j,rec['id']))
            if r is None:continue
            assert rec['task_id']==panel['task_ids'][r['task_index']]
            m=rec['messages'];assert m[0]['role']=='assistant' and m[1]['role']=='user' and not m[1].get('tool_calls')
            text=' '.join(m[1]['content'].lower().split())
            indices={int.from_bytes(hashlib.blake2s(s.encode(),digest_size=2).digest(),'little')%512
                for s in ['w'+w for w in re.findall('[a-z]+',text)]+
                         ['g'+text[k:k+4] for k in range(len(text)-3)]}
            packed=bytes(sum((1<<b) for b in range(8) if 8*k+b in indices) for k in range(64))
            assert sha(text)==r['utterance_sha256'] and packed.hex()==r['input_hex']
            assert (j,rec['id']) not in seen;seen.add((j,rec['id']))
    assert len(seen)==640 and total==1824
    for name,key in [('tasks.json','task_set_sha256'),('split_tasks.json','split_sha256')]:
        assert file_sha(tau/'data/tau2/domains/telecom'/name)==panel[key]
    return dict(simulations=total,first_utterances=len(seen),mismatches=0)


def run(a):
    frozen=read(a.output/'FROZEN.json');b=read(a.output/'bundle.json');panel=read(a.output/'panel.json')
    report=read(a.output/'report.json')
    for name,h in frozen['source'].items():assert file_sha(HERE/name)==h,name
    assert file_sha(a.output/'bundle.json')==frozen['bundle_sha256']
    assert file_sha(a.output/'panel.json')==frozen['panel_sha256']
    assert enc(b['source_pins'])==enc(frozen['external'])
    for name,h in frozen['external'].items():
        base,rel=name.split('/',1);path=(a.intent if base=='intent' else a.telecom)/rel
        assert file_sha(path)==h,name
    assert enc(b['weights_q24'])==enc(read(a.intent/'evidence/weights.json'))
    assert enc(b['terminal'])==enc(read(a.intent/'evidence/table.json'))
    assert enc(b['device_profile'])==enc(read(a.telecom/'evidence/merged.json'))
    raw=b''.join(struct.pack('<i',integer(v,-8*Q)) for row in b['weights_q24'] for v in row)
    assert sha(raw)==b['weight_i32le_sha256']==read(a.intent/'evidence/results.json')['fit_sha256']
    assert b['native_machine_sha256']==read(a.intent/'evidence/results.json')['machine']
    assert digest(b['terminal'])==b['terminal_canonical_sha256']
    assert digest(b['device_profile'])==b['device_canonical_sha256']
    inputs=source_inputs(a.tau,a.telecom,panel)
    reg=expected_registry(panel);model=Model(b);receipts={}
    assert len(reg)==1280 and len({r['task_key'] for r in reg.values()})==40
    with tempfile.TemporaryDirectory(prefix='readonly-verify-',dir=HERE) as temp:
        for name in ('main','control'):
            packed=read(a.output/(name+'_db.json'))
            zipped=base64.b64decode(packed['data'],validate=True)
            assert sha(zipped)==packed['compressed_sha256']
            raw=lzma.decompress(zipped)
            assert len(raw)==packed['size'] and sha(raw)==packed['sha256']
            path=Path(temp)/(name+'.sqlite');path.write_bytes(raw)
            receipts[name]=audit(path,reg,model)
            expected=report[name+'_audit']
            assert receipts[name]['head']==expected['head'] and receipts[name]['events']==expected['events']
        main,control=receipts['main'],receipts['control']
        assert main['consumed']==1280 and main['requests']==1344 and main['attempts']==1345
        assert main['local_cost']==report['main_cost_local_fixture']['interval']
        assert enc(main['statistics'])==enc(report['initial_statistics'])==enc(report['after_64_replays'])
        assert control['local_cost']==report['control_local_fixture']['interval']
        assert enc(control['statistics'])==enc(report['control_current_statistics'])
        assert all(v['task_denominator']==40 for q in receipts.values() for v in q['statistics'].values())
        assert report['new_user_samples']==0 and report['new_statistical_accounts']==0
        assert not any(report[k] for k in ('production_consumption','payment','global_unique_use_verified',
            'owner_authenticated','whole_cost_bounded','new_native_hia_executed','new_rust_executed'))
    result=dict(passed=True,source_inputs=inputs,archives_restored=2,independent_claim_reconstruction=True,
        receipts={k:{j:v for j,v in r.items() if j!='statistics'} for k,r in receipts.items()},
        source_sha256=file_sha(Path(__file__)))
    if a.receipt:
        with a.receipt.open('x') as f:f.write(enc(result)+'\n')
    print(enc(result))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path)
    for name in ('tau','intent','telecom'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--receipt',type=Path)
    run(p.parse_args())
