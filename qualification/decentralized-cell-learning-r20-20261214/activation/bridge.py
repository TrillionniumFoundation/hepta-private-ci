"""Local cost/owner cross-process integration; never an adoption authorization."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import lzma
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
PRICE=F(1,1000)
PINS={'owner.py':'3222783f9fcbbb8d796f257a51098136e8c8e35630ae24b3bcd3e0a98402d244',
      'consensus.py':'f329ba3590d4c70c7d4a135fd04d6358ff8e17bb27a61f2d4d58de0014ca3a3f',
      'ledger.py':'3aee5ac3b361c7c95f57189695f3bd0a7150497676998bb6a62a54988c17bb10',
      'audit.py':'4f1a89cb877fb6c1de7b418c6dff275d3ca82cdc59efd5d82f5504d30e9c066f'}


def enc(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def digest(x):return sha(enc(x))
def save(path,x):
    with path.open('xb')as f:f.write(enc(x)+b'\n')


def imported(label,path):
    spec=importlib.util.spec_from_file_location(label,path)
    m=importlib.util.module_from_spec(spec);sys.modules[label]=m;spec.loader.exec_module(m)
    return m


def load(args):
    sys.dont_write_bytecode=True
    for name,expected in PINS.items():
        path=(args.ledger if name in ('ledger.py','audit.py') else args.telecom)/name
        assert sha(path.read_bytes())==expected,name
    sys.path[:0]=[str(args.ledger),str(args.telecom)]
    import ledger,owner,audit
    witness,v2=ledger.modules(args.r17/'witness/witness.py',args.chain)
    return ledger,owner,audit,witness,v2


def archive(path,out):
    raw=path.read_bytes();compressed=lzma.compress(raw,preset=6)
    save(out,dict(schema='r20-local-sqlite-archive-v1',codec='xz+base64',size=len(raw),
                  sha256=sha(raw),compressed_sha256=sha(compressed),data=base64.b64encode(compressed).decode()))


def rows(path):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))as c:
        return [list(row) for row in c.execute('SELECT id,parent,payload FROM consume ORDER BY id')]


def worker(args):
    ledger,owner,_,w,v2=load(args)
    db=ledger.Ledger(args.output/'cost.sqlite',w,v2)
    token=digest(['operation',args.label]);ep=digest('local-activation-episode')
    db.start(token,ep,cap=PRICE,phase='external-predecision')
    if args.mode=='before-call':os._exit(79)
    proposal=tuple(json.loads((args.output/'proposal.json').read_bytes()))
    begin=time.process_time_ns()
    ok=owner.consume(args.output/'owner.sqlite',args.idx,proposal,crash=args.mode=='before-commit')
    if args.mode=='after-commit':os._exit(78)
    elapsed=time.process_time_ns()-begin
    db.finish(token,PRICE,PRICE);db.close()
    print(json.dumps(dict(label=args.label,request=args.idx,committed=ok,cpu_ns=elapsed),sort_keys=True))


def run(args):
    assert not args.output.exists();args.output.mkdir()
    ledger,owner,audit,w,v2=load(args)
    record=json.loads((args.telecom/'evidence/consensus.json').read_bytes())
    blocks=[(args.holdings/f'holder{i}.bin').read_bytes() for i in range(4)]
    for i,b in enumerate(blocks):
        assert len(b)==3161 and sha(b)==record['panels'][str(1<<i)]['sha256']
    cost_path=args.r19/'cost/cost_model.py'
    assert sha(cost_path.read_bytes())=='8cbb9d7ac7d00c204f0ce8435ca0a0ee2e5e4094ed1b28e73696d0c212fa586d'
    cost=imported('activation_r19',cost_path)
    wire=imported('activation_wire',args.telecom/'wire.py')
    frozen=dict(local={p.name:sha(p.read_bytes()) for p in HERE.iterdir()
                      if p.is_file() and(p.suffix=='.py' or p.name=='PROTOCOL.md')},pins=PINS,
                dependencies={str(p.relative_to(args.telecom)):sha(p.read_bytes()) for p in
                   [args.telecom/'wire.py',args.telecom/'evidence/consensus.json',args.telecom/'evidence/merged.json',
                    args.telecom/'evidence/policy.json',args.telecom/'manifest.json']},
                historical={p.name:sha(p.read_bytes()) for p in (args.r17/'witness/results').iterdir() if p.is_file()},
                r19_cost_sha256=sha(cost_path.read_bytes()),support_sha256=[sha(b) for b in blocks])
    save(args.output/'FROZEN.json',frozen)
    save(args.output/'supports.json',dict(codec='base64',blocks=[base64.b64encode(b).decode()for b in blocks],
                                        sha256=[sha(b)for b in blocks],scope='actual-205-row-training-shards'))
    db=ledger.Ledger.create(args.output/'cost.sqlite',w,v2)
    ep,context=digest('local-activation-episode'),digest(['predeclared-local-owner-cost-scope',frozen])
    terms=v2.MixtureTerms(digest('unmeasured-parent'),digest(['actual-support-proposal',frozen['support_sha256']]),
                         digest('no-new-user-sampling'),digest('local-operation-price-with-unpriced-upstream'),
                         cost_cap=F(1,4),minimum_clusters=1,maximum_clusters=1)
    db.open_episode(ep,digest('synthetic-local-activation-member'),context,terms)
    upstream=digest('upstream-cost-unmeasured')
    db.start(upstream,ep,cap=None,phase='external-predecision')
    receipts=[]
    def work(label,function):
        token=digest(['operation',label]);db.start(token,ep,cap=PRICE,phase='external-predecision')
        start=time.process_time_ns();value=function();elapsed=time.process_time_ns()-start
        db.finish(token,PRICE,PRICE)
        receipts.append(dict(label=label,value=value,cpu_ns=elapsed))
        return value
    ownerdb=args.output/'owner.sqlite'
    work('setup',lambda:owner.setup(ownerdb))
    for i,b in enumerate(blocks):assert work('fill-'+str(i),lambda i=i,b=b:owner.replace(ownerdb,i,0,b))
    proposal=work('propose-initial',lambda:owner.propose(ownerdb))
    assert proposal[1]==record['panels']['15']['head']
    save(args.output/'proposal.json',proposal)

    # A valid old numeric result remains a different typed object.
    def historical():
        root=args.r17/'witness/results'
        trusted=json.loads((root/'trusted_state.json').read_bytes())
        claim=json.loads((root/'honest_claim.json').read_bytes())
        retained=json.loads((root/'challenges.json').read_bytes())
        sealed,meta=w.prepare(trusted,claim)
        checked=w.check_sealed(sealed,retained['commitment_sha256'],retained['vectors'])
        assert checked['passed'] and meta['commitment_sha256']==retained['commitment_sha256']
        assert trusted['binding']['shape']==[62,27]
        assert claim['binding']['q_i64le_sha256']!=proposal[1]
        return dict(historical_numeric_passed=True,fresh_challenges=0,
                    witness_shape=[62,27],owner_raw_shape=[22,14],witness_denominator=2**24,
                    witness_q_sha256=claim['binding']['q_i64le_sha256'],owner_payload=proposal[1],
                    witness_owner_authenticated=trusted['owner_state']['authenticity_verified'],
                    bridge_authorization=False,reason='different-object-and-unverified-owner')
    incompatibility=work('retained-r17-replay',historical)
    def schema_example():
        profile=json.loads((args.telecom/'evidence/merged.json').read_bytes())
        labels=list(profile['features']);changed=labels.copy();changed[0],changed[1]=changed[1],changed[0]
        heads=[]
        for names in (labels,changed):
            encoder=hashlib.sha256(enc(dict(features=names,type='binary_q24',version=1))).digest()
            result=wire.evaluate('r20-telecom-merged',1,encoder,[0]*21,profile['weights_q24'],profile['bias_q24'])
            heads.append(result['head_digest'])
        assert heads[0]!=heads[1]
        return dict(owner_payload=proposal[1],same_raw_owner_payload=True,typed_head_digests=heads,
                    semantic_change='swap-two-feature-names',owner_receipt_binds_encoder=False)
    schemas=work('typed-schema-comparison',schema_example)

    def child(mode,label,idx):
        command=[sys.executable,'-B',str(HERE/'bridge.py'),'worker']
        for name in ('telecom','ledger','r17','r19','chain','holdings','output'):
            command+=['--'+name,str(getattr(args,name))]
        command+=['--mode',mode,'--label',label,'--idx',str(idx)]
        p=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        return dict(mode=mode,label=label,request=idx,exit=p.returncode,
                    result=json.loads(p.stdout) if p.stdout else None,stderr=p.stderr.decode())
    with ThreadPoolExecutor(4)as pool:
        racers=list(pool.map(lambda i:child('normal','race-'+str(i),900),range(4)))
    assert all(r['exit']==0 and not r['stderr']for r in racers)
    assert sum(r['result']['committed']for r in racers)==1
    assert work('new-request-same-proposal',lambda:owner.consume(ownerdb,901,proposal))
    interruptions=[child(mode,'crash-'+mode,idx) for mode,idx in
                   [('before-call',820),('before-commit',800),('after-commit',810)]]
    assert [r['exit']for r in interruptions]==[79,77,78]
    assert all(r['result']is None and not r['stderr']for r in interruptions)
    after=work('reconcile-crashes',lambda:rows(ownerdb))
    ids={r[0]for r in after};assert 820 not in ids and 800 not in ids and 810 in ids
    assert work('retry-rolled-back',lambda:owner.consume(ownerdb,800,proposal))
    assert not work('retry-committed',lambda:owner.consume(ownerdb,810,proposal))
    assert work('withdraw-holder-zero',lambda:owner.replace(ownerdb,0,1,None))
    changed=work('propose-withdrawn',lambda:owner.propose(ownerdb))
    assert changed[1]==proposal[1]==record['panels']['14']['head'] and changed[0]!=proposal[0]
    assert not work('old-scope-refused',lambda:owner.consume(ownerdb,880,proposal))
    assert work('current-scope-consumed',lambda:owner.consume(ownerdb,881,changed))
    assert work('restore-holder-zero',lambda:owner.replace(ownerdb,0,2,blocks[0]))
    restored=work('propose-restored',lambda:owner.propose(ownerdb))
    assert restored[1]==proposal[1] and restored[0] not in (proposal[0],changed[0])
    assert not work('withdrawn-scope-refused',lambda:owner.consume(ownerdb,882,changed))
    assert work('restored-scope-consumed',lambda:owner.consume(ownerdb,883,restored))
    terminal=work('final-reconcile',lambda:rows(ownerdb))
    assert len(terminal)==6
    assert next(q for q in terminal if q[0]==900)[1:]==next(q for q in terminal if q[0]==901)[1:]
    try:
        db.close_episode(ep,None,(0,1),(0,1),(0,F(1,4)),(0,0),context)
    except ValueError as error:
        assert 'unbounded unfinished execution' in str(error)
        refusal=str(error)
    else:raise AssertionError('full workflow has no upstream price enclosure')
    exported=db.export();state,_=db.read()
    local=[t for token,t in state.tickets.items()if token!=upstream]
    pending=[t for t in local if t['cost'] is None]
    assert len(pending)==3 and all(t['cap']==str(PRICE)for t in pending)
    lo=sum((F(t['cost'][0])for t in local if t['cost']),F(0))
    hi=sum((F(t['cost'][1]) if t['cost'] else F(t['cap'])for t in local),F(0))
    interval=v2.Measurement(digest('local-sub-boundary-only'),v2.Interval(0,1),v2.Interval(0,1),
                            v2.Interval(0,F(1,4)),v2.Interval(lo,hi))
    bounds=interval.bounds(F(1,4),1)
    assert bounds[0]<0<bounds[1]
    # Local administrative calls have no invoked application fallback.
    branch=[cost.Episode(True,F(0),hi,F(0),F(0),F(0))]
    a,b=cost.direct_costs(branch)
    assert a==0 and b==hi and cost.expanded_savings(branch)==-hi
    independent=audit.verify((args.output/'cost.sqlite').resolve(),w,v2)
    assert independent['head']==exported['head'] and independent['attempts']==0 and independent['closed']==0
    db.close()
    report=dict(schema='r20-local-owner-cost-integration-v1',passed=True,supports_verified=True,
        initial_proposal=proposal,withdrawn_proposal=changed,restored_proposal=restored,
        historical_incompatibility=incompatibility,typed_identity_counterexample=schemas,
        racers=racers,interruptions=interruptions,owner_rows=terminal,local_call_receipts=receipts,
        full_workflow_refusal=refusal,upstream_unmeasured_token=upstream,
        local_sub_boundary=dict(executions=len(local),unfinished=3,cost_interval=list(map(str,(lo,hi))),
            measurement=interval.wire(),gain_bounds=list(map(str,bounds)),pricing_is_arithmetic_fixture=True,
            user_outcomes_unknown=True,excluded_scope='unpriced-upstream-materialization-and-training'),
        r19_local_cost_check=dict(parent=str(a),candidate=str(b),saving=str(-hi)),audit=independent,
        new_independent_numerical_attempts=0,new_statistical_trials=0,new_user_samples=0,
        full_cost_authenticity_verified=False,global_unique_use_verified=False,production_consumer_executed=False,
        owner_authenticated=False,useful_work_authorized=False,adoption_authorized=False,settlement_authorized=False)
    save(args.output/'report.json',report);save(args.output/'cost_export.json',exported)
    archive(ownerdb,args.output/'owner_db.json');archive(args.output/'cost.sqlite',args.output/'cost_db.json')
    print(json.dumps(dict(passed=True,owner_rows=len(terminal),racer_wins=1,audit=independent,
                         local_cost_interval=list(map(str,(lo,hi))),full_workflow_closed=False,
                         payload_authorized=False),sort_keys=True))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('operation',choices=('run','worker'))
    for name in ('telecom','ledger','r17','r19','chain','holdings','output'):
        p.add_argument('--'+name,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument('--mode');p.add_argument('--label');p.add_argument('--idx',type=int)
    args=p.parse_args();(run if args.operation=='run'else worker)(args)
