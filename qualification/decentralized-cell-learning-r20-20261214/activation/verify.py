"""Restore original local databases and independently reconcile owner and cost receipts."""
import argparse
import base64
from contextlib import closing
from fractions import Fraction as F
import json
import lzma
from pathlib import Path
import secrets
import sqlite3
import tempfile

from bridge import PRICE,PINS,enc,sha,digest,load,imported,save


def restore(source,target):
    a=json.loads(source.read_bytes())
    assert a['schema']=='r20-local-sqlite-archive-v1' and a['codec']=='xz+base64'
    c=base64.b64decode(a['data'],validate=True)
    assert sha(c)==a['compressed_sha256']
    raw=lzma.decompress(c,memlimit=64*1024*1024)
    assert len(raw)==a['size'] and len(raw)<=2**20 and sha(raw)==a['sha256']
    target.write_bytes(raw)
    return sha(raw)


def verify(args):
    def forbidden(*a,**k):raise AssertionError('fresh challenge forbidden in replay')
    secrets.randbelow=forbidden
    ledger,owner,audit,w,v2=load(args)
    before={p.name:sha(p.read_bytes())for p in args.result.iterdir()if p.is_file()}
    frozen=json.loads((args.result/'FROZEN.json').read_bytes())
    assert frozen['pins']==PINS
    for name,expected in frozen['local'].items():
        assert sha((Path(__file__).resolve().parent/name).read_bytes())==expected
    for name,expected in frozen['dependencies'].items():
        assert sha((args.telecom/name).read_bytes())==expected
    for name,expected in frozen['historical'].items():
        assert sha((args.r17/'witness/results'/name).read_bytes())==expected
    assert sha((args.r19/'cost/cost_model.py').read_bytes())==frozen['r19_cost_sha256']
    support=json.loads((args.result/'supports.json').read_bytes())
    blocks=[base64.b64decode(b,validate=True)for b in support['blocks']]
    assert [sha(b)for b in blocks]==support['sha256']==frozen['support_sha256']
    reference=json.loads((args.telecom/'evidence/consensus.json').read_bytes())
    for i,b in enumerate(blocks):assert sha(b)==reference['panels'][str(1<<i)]['sha256']
    report=json.loads((args.result/'report.json').read_bytes())
    exported=json.loads((args.result/'cost_export.json').read_bytes())
    full=owner.materialize(owner.join(blocks),21,14)
    smaller=owner.materialize(owner.join(blocks[1:]),21,14)
    head=sha(full.astype('<i8').tobytes())
    assert head==sha(smaller.astype('<i8').tobytes())==reference['panels']['15']['head']==reference['panels']['14']['head']
    def scope(epoch,remove=False):
        return sha(enc([[i,epoch if i==0 else 1,'-' if i==0 and remove else sha(b)]for i,b in enumerate(blocks)]))
    for name,ep,removed in (('initial_proposal',1,False),('withdrawn_proposal',2,True),('restored_proposal',3,False)):
        assert report[name]==[scope(ep,removed),head]
    with tempfile.TemporaryDirectory(prefix='restore-',dir=Path(__file__).resolve().parent)as td:
        root=Path(td)
        originals={name:restore(args.result/(name+'_db.json'),root/(name+'.sqlite'))for name in ('cost','owner')}
        rebuilt=audit.verify(root/'cost.sqlite',w,v2)
        assert rebuilt==report['audit'] and rebuilt['head']==exported['head']
        semantic=dict(
            episodes={k:dict(body={j:q[j]for j in ('key','member','context','terms')},closed=q['closed'])
                      for k,q in exported['episodes'].items()},
            attempts={},
            tickets={k:dict(body={j:q[j]for j in ('token','episode','attempt','cap','phase')},
                            cost=q['cost'],launched=q['launched'])for k,q in exported['executions'].items()})
        assert digest(semantic)==rebuilt['semantic_sha256']
        with closing(sqlite3.connect((root/'owner.sqlite').as_uri()+'?mode=ro',uri=True))as c:
            assert c.execute('PRAGMA integrity_check').fetchone()==('ok',)
            final=[list(row)for row in c.execute('SELECT id,parent,payload FROM consume ORDER BY id')]
            assert final==report['owner_rows']
            raw_scope=c.execute('SELECT i,epoch,bits FROM scope ORDER BY i').fetchall()
            assert raw_scope==[(i,3 if i==0 else 1,b)for i,b in enumerate(blocks)]
    expected={800:scope(1),810:scope(1),881:scope(2,True),883:scope(3),900:scope(1),901:scope(1)}
    assert final==[[i,expected[i],head]for i in sorted(expected)]
    assert sum(r['result']['committed']for r in report['racers'])==1
    assert all(r['exit']==0 and not r['stderr']for r in report['racers'])
    assert [(r['mode'],r['exit'])for r in report['interruptions']]==[
        ('before-call',79),('before-commit',77),('after-commit',78)]
    receipts={q['label']:q for q in report['local_call_receipts']}
    at_crash=receipts['reconcile-crashes']['value']
    assert {r[0]for r in at_crash}=={810,900,901}
    assert receipts['new-request-same-proposal']['value'] is True
    assert receipts['old-scope-refused']['value'] is False and receipts['withdrawn-scope-refused']['value'] is False
    labels=list(receipts)+[r['label']for r in report['racers']]+[r['label']for r in report['interruptions']]
    assert len(labels)==len(set(labels))==28
    tickets=exported['executions'];upstream=report['upstream_unmeasured_token']
    assert set(tickets)=={digest(['operation',x])for x in labels}|{upstream}
    assert tickets[upstream]['cap'] is None and tickets[upstream]['cost'] is None
    unfinished={r['label']for r in report['interruptions']}
    for label in labels:
        ticket=tickets[digest(['operation',label])]
        assert ticket['attempt'] is None and ticket['phase']=='external-predecision' and not ticket['launched']
        assert ticket['cap']==str(PRICE)
        assert ticket['cost']==(None if label in unfinished else [str(PRICE)]*2)
    ep=exported['episodes'][digest('local-activation-episode')]
    assert ep['context']==digest(['predeclared-local-owner-cost-scope',frozen])
    assert ep['closed'] is None and report['full_workflow_refusal']=='unbounded unfinished execution'
    assert exported['attempts']=={} and exported['numerical_risk']=={'allocated':'0','error_bound':'0'}
    lo,hi=F(len(labels)-len(unfinished))*PRICE,F(len(labels))*PRICE
    view=report['local_sub_boundary']
    assert view['pricing_is_arithmetic_fixture'] is True and view['user_outcomes_unknown'] is True
    assert view['executions']==28 and view['unfinished']==3 and view['cost_interval']==list(map(str,(lo,hi)))
    row=v2.Measurement(digest('local-sub-boundary-only'),v2.Interval(0,1),v2.Interval(0,1),
                       v2.Interval(0,F(1,4)),v2.Interval(lo,hi))
    assert view['measurement']==row.wire() and view['gain_bounds']==list(map(str,row.bounds(F(1,4),1)))
    assert view['gain_bounds']==['-257/250','49/40']
    assert report['r19_local_cost_check']=={'parent':'0','candidate':str(hi),'saving':str(-hi)}
    tr=json.loads((args.r17/'witness/results/trusted_state.json').read_bytes())
    claim=json.loads((args.r17/'witness/results/honest_claim.json').read_bytes())
    ch=json.loads((args.r17/'witness/results/challenges.json').read_bytes())
    sealed,metadata=w.prepare(tr,claim)
    assert w.check_sealed(sealed,ch['commitment_sha256'],ch['vectors'])['passed']
    old=report['historical_incompatibility']
    assert old['witness_q_sha256']==claim['binding']['q_i64le_sha256']!=head
    assert old['witness_shape']==tr['binding']['shape']==[62,27] and old['owner_raw_shape']==[22,14]
    assert old['bridge_authorization'] is False and old['fresh_challenges']==0
    profile=json.loads((args.telecom/'evidence/merged.json').read_bytes())
    policy=json.loads((args.telecom/'evidence/policy.json').read_bytes())
    assert profile['features']==policy['features'] and profile['action_order']==policy['actions']
    assert len(profile['features'])==21 and len(policy['actions'])==14
    assert [profile['features'][i]for i in (12,14,19,20)]==['line_roaming','abroad','active','locked']
    # Independently lower the raw 22x14 matrix into the published guarded
    # Q24 profile. Do not accept an unrelated historical merged profile.
    raw=full.tolist();roaming=policy['actions'].index('enable_roaming')
    assert [(i,row[roaming])for i,row in enumerate(raw)if row[roaming]]==[(12,-2),(21,1)]
    raw[14][roaming]=2;raw[21][roaming]-=2
    expected_weights=[[raw[i][j]*(1<<23)for i in range(21)]for j in range(14)]
    expected_bias=[raw[21][j]*(1<<23)for j in range(14)]
    uncertainty=[0]*21;uncertainty[19]=-(1<<24);uncertainty[20]=1<<24
    expected_weights.extend([[0]*21,uncertainty]);expected_bias.extend([0,1<<24])
    assert profile['weights_q24']==expected_weights and profile['bias_q24']==expected_bias
    assert profile['input_width']==21 and profile['action_width']==14 and profile['abstain_threshold_q24']==0
    wire=imported('activation_readonly_wire',args.telecom/'wire.py')
    labels=list(profile['features']);changed=labels.copy();changed[0],changed[1]=changed[1],changed[0]
    identity=[]
    for names in (labels,changed):
        encoder=bytes.fromhex(digest(dict(features=names,type='binary_q24',version=1)))
        identity.append(wire.evaluate('r20-telecom-merged',1,encoder,[0]*21,
                                      profile['weights_q24'],profile['bias_q24'])['head_digest'])
    assert identity==report['typed_identity_counterexample']['typed_head_digests'] and identity[0]!=identity[1]
    assert report['typed_identity_counterexample']['owner_payload']==head
    assert report['typed_identity_counterexample']['same_raw_owner_payload'] is True
    assert report['typed_identity_counterexample']['owner_receipt_binds_encoder'] is False
    for key in ('full_cost_authenticity_verified','global_unique_use_verified','production_consumer_executed',
                'owner_authenticated','useful_work_authorized','adoption_authorized','settlement_authorized'):
        assert report[key] is False
    assert {p.name:sha(p.read_bytes())for p in args.result.iterdir()if p.is_file()}==before
    return dict(schema='r20-owner-cost-archive-verification-v1',passed=True,archive_bytes_unchanged=True,
        originals=originals,audit=rebuilt,owner_rows=len(final),operation_tickets=28,full_workflow_closed=False,
        historical_replay_fresh_challenges=0,local_cost_interval=list(map(str,(lo,hi))),
        raw_head_to_guarded_q24_profile_verified=True,
        verifier_sha256=sha(Path(__file__).read_bytes()),adoption_authorized=False,settlement_authorized=False)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('telecom','ledger','r17','r19','chain','result'):
        p.add_argument('--'+name,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument('--receipt',type=lambda s:Path(s).resolve())
    args=p.parse_args();result=verify(args)
    if args.receipt:save(args.receipt,result)
    print(json.dumps(result,sort_keys=True))
