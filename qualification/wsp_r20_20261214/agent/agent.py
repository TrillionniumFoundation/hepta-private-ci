"""Deterministic, offline, no-export PRICE intervention loop."""
import os
for cap in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[cap]='1'
import argparse
import csv
import io
import json
import sys
from pathlib import Path
from native import Engine, OBJECTS, Rejected, digest, prepare_tape, require

HERE=Path(__file__).resolve().parent
R20=HERE.parent
R19=R20.parent/'wsp_joint_20261214'/'price'
REGISTRY=R20/'price/results/comparison.csv'
REGISTRY_PIN='64ee49495ea7dbe7c14ae0044422c582bc64b330f258d7021eec3669d6fc63c2'
LOCK_PIN='29003d43c28efa6054c26ecb73a261f5a826db24f38eede71ce571b990203e92'
SOURCE='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
PARENT='52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'
BASE='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
CODE={
    R20/'price/route.py':'c269a614de954a2db90d61e36c5bcb99124bf4cc568d7548e2fd3d4eaaaa2c3a',
    R19/'price.py':'059d7b3c5a2b98efd5cf0d659fc133cb9c9566db4799d595dc7c72e89aaaff70',
    R19/'run.py':'9e5e08f3a63c3dd33fadf30cea12ecb109f1d8770b34f986ef08aba8973c48e5',
    R19/'fit.py':'972fc705eac2ccd61eb095e0b606707be75ef2a2c267106f56152bf8ed7fda4c',
    R19/'calibrated.py':'d09f11cf37c841f610219651ca8f5ebc8bfd70ea96ee31838356ebca7ea77c85'
}
for path,pin in CODE.items():
    require(digest(path.read_bytes())==pin,'CODE_PIN')
sys.path.insert(0,str(R20/'price'))
from route import Circuit, np, norm, parse, SCALE, RADIUS, Pairs, log_softmax
from price import DIGESTS
from calibrated import PRIOR_SHA

SUPPORTS={'keep8':[45,110,238,589,623,670,715], 'free7':[45,74,110,589,623,670]}
LOSSES=('direct','pair','energy','ce')
BASELINES=('source','early177','external_quarter','external_eighth')
ARMS=tuple((family if kind=='direct' else family+'_adam_'+kind,family,kind)
           for family in SUPPORTS for kind in LOSSES)
NAMES=[x[0] for x in ARMS]


def canonical(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=True,allow_nan=False,
                      separators=(',',':')).encode()


def strict_json(raw):
    def unique(pairs):
        out=dict(pairs)
        require(len(out)==len(pairs),'DUPLICATE_KEY')
        return out
    require(len(raw)<=1<<20,'DOCUMENT_TOO_LARGE')
    value=json.loads(raw,object_pairs_hook=unique)
    canonical(value)
    return value


def check_document(expected, supplied, code):
    require(canonical(expected)==canonical(supplied),code)


def read_registry():
    data=REGISTRY.read_bytes()
    require(digest(data)==REGISTRY_PIN and digest((R20/'chronology/PRICE_LOCK.md').read_bytes())==LOCK_PIN,
            'REGISTRY_OR_LOCK')
    records=list(csv.DictReader(io.StringIO(data.decode())))
    rows={r['arm']:r for r in records}
    require(len(records)==len(rows)==53 and set(NAMES+list(BASELINES))<=rows.keys(),'REGISTRY_MEMBERS')
    return rows


def measure(a,z,source,mask):
    use=(a.y>=0)&mask
    p=Pairs(a.day[use],a.y[use])
    y=a.y[use]
    known_z=z[use]
    top,base=z.argmax(1),source.argmax(1)
    require(z.shape==source.shape and np.isfinite(z).all(),'INVALID_SCORES')
    return dict(inputs=int(mask.sum()),labels=len(y),pairs=len(p.i),
                pair=float(p.loss(known_z)),
                nll=float(-log_softmax(known_z,axis=1)[np.arange(len(y)),y].mean()),
                flips=int(np.sum(mask & (top!=base))),lost_hits=int(np.sum(use & (base==a.y) & (top!=base))),
                hits=int(np.sum(top[use]==y)))


def source_check(raw):
    require(digest(raw)==SOURCE,'UNREGISTERED_CHECKPOINT')
    obj,spans=parse(raw)
    require(len(raw)==9988 and sum(x.size for x in obj.values())==2379 and
            spans['3.A']==slice(6912,9984) and spans['3.B']==slice(9984,9988),'ADAPTER_LAYOUT')
    return obj,spans


def inspect(c):
    a=c.a
    tensors,spans=source_check(a.raw)
    require(DIGESTS['parent.safetensors']==PARENT and a.Hcur.shape==(348,7,768),'MARKET_BINDING')
    require(np.array_equal(a.days,[20788,20789,20790,20791,20794,20795,20796,20797,20798]),
            'DATE_SPLIT')
    fit=measure(a,a.z0,a.z0,c.fit)
    control=measure(a,a.z0/8,a.z0,c.fit)
    require(fit['labels']==76 and int(c.fit.sum())==79,'FIT_LAYOUT')
    # Deliberately inspect the fitting dates only for the optimization trigger.
    excess=fit['pair']>float(np.log(2)) and control['pair']<fit['pair'] and control['nll']<fit['nll']
    nodes=[dict(tensor=n,shape=list(x.shape),dtype='F32',
                start_byte=spans[n].start,stop_byte=spans[n].stop,mutable=n in ('3.A','3.B'))
           for n,x in tensors.items()]
    return dict(schema='wsp20.inspect.v1',checkpoint_sha256=SOURCE,parent_sha256=PARENT,
        base_identity_sha256=BASE,archive_sha256=DIGESTS,prior_sha256=PRIOR_SHA,
        bytes=len(a.raw),words=2379,tensors=nodes,
        path=['frozen scorer input [7,768]','scorer.1 first four channels + LoRA',
              'GELU [7,768]','scorer.3 shared scalar + LoRA','PRICE [7]'],
        effective_operators=[
            dict(name='scorer.1',shape=list(a.L.shape),rank=int(np.linalg.matrix_rank(a.L)),
                 parent_shift=float(norm(a.L-a.P)),mutable=False),
            dict(name='scorer.3',shape=[1,len(a.l)],rank=int(np.linalg.matrix_rank(a.l[None])),
                 parent_shift=float(norm(a.l-a.p)),mutable=True),
            dict(name='ACT',shape=[2,64],rank=int(np.linalg.matrix_rank(
                 tensors['model.act_head.2.B']@tensors['model.act_head.2.A'])),mutable=False)],
        fixed=['encoder','scorer.1','ACT','bias','all other bytes'],
        forward_scope='historical cached hidden states',
        max_source_logit_error=float(a.err),fit=fit,fit_external_eighth=control,
        diagnosis='TEST_SHARED_READOUT_SCALE' if excess else 'NO_SUPPORTED_DIAGNOSIS')


def propose(c,registry):
    evidence=inspect(c)
    spec=[]
    if evidence['diagnosis']=='TEST_SHARED_READOUT_SCALE':
        for name,family,kind in ARMS:
            support=SUPPORTS[family]
            spec.append(dict(name=name,operation='A3_SUPPORT_AND_B3',solver=kind,
                        role='proposal' if kind=='direct' else 'matched_control',
                        protected_fit_contrast=family=='keep8',columns=support,
                        expected_sha256=registry[name]['hash'],expected_words=len(support)+1))
    return dict(schema='wsp20.price_agent.v1',inspection=evidence,
                evidence_sha256=digest(canonical(evidence)),registry_sha256=REGISTRY_PIN,
                protocol_sha256=LOCK_PIN,objects=OBJECTS,
                operations=spec,no_write_controls=list(BASELINES),
                limits=dict(raw_l2=1,aggregate=float(c.a.r1),research_row=RADIUS,
                            original_row=float(c.a.r3),max_words=8),
                decision='fit and validation top1 preservation, then validation pair loss',
                postcheck='test NLL, pair loss, retention, no-write comparators, new-day attestation',
                exit='inverse_and_retain_or_offline_review_only')


def generate(c,registry):
    # Only class members declared in the trusted registry can become tapes.
    for family,support in SUPPORTS.items():
        protected=family=='keep8'
        s,v=c.proposal(len(support),protected)
        require(s.tolist()==support,'SUPPORT_DRIFT')
        for kind in LOSSES:
            name=family if kind=='direct' else family+'_adam_'+kind
            delta=v if kind=='direct' else c.adam(s,protected,kind)
            gold,info=c.physical(SCALE,s,delta)
            want=registry[name]
            require(info['hash']==want['hash'] and int(want['words'])==info['words']==len(s)+1,
                    'RECIPE_NOT_FROZEN')
            # Generate exact triples without accepting arbitrary addresses or F32s.
            a=c.a
            b=float(np.float32(SCALE))
            dest=bytearray(a.raw)
            for j in s:
                pos=a.spans['3.A'].start+4*int(j)
                dest[pos:pos+4]=np.asarray([(delta[j]+c.p[j])/b],'<f4').tobytes()
            dest[a.spans['3.B']]=np.asarray([b],'<f4').tobytes()
            tape=prepare_tape(a.raw,dest,support,want['hash'])
            yield name,tape,want['hash'],gold


def evaluate_image(c,image,expected,reference):
    a=c.a
    require(digest(image)==expected,'EDIT_PIN')
    weights,spans=parse(image)
    require(spans==a.spans and image[:6912]==a.raw[:6912],'OUTSIDE_READOUT')
    row=weights['3.A'][0]
    scale=weights['3.B'].item()
    change=row-c.A
    norm1=float(np.hypot(norm(change),scale-c.B))
    increment=scale*row-c.p
    radius=float(norm(increment))
    aggregate=float(np.sqrt(norm(a.L-a.P)**2+radius**2+c.act**2))
    require(norm1<=1 and radius<=RADIUS and aggregate<=a.r1,'BUDGET_EXCEEDED')
    # A genuine HIA readback. Compare independent A/B decomposition to direct forward.
    logits=a.Hcur@(a.w-c.p+scale*row)+a.bias
    term_a=c.B*(a.Hcur@change)
    term_b=(scale-c.B)*(a.Hcur@c.A)
    interaction=(scale-c.B)*(a.Hcur@change)
    residual=float(np.abs(logits-a.z0-term_a-term_b-interaction).max())
    require(residual<1e-11 and np.max(abs(logits-reference))<1e-11,'READOUT_MISMATCH')
    # Norms include every row. No private activation or score vectors are emitted.
    data=dict(raw_l2=norm1,row_radius=radius,aggregate=aggregate,
        original_row_budget=bool(radius<=a.r3),readback_sha256=expected,
        changed=int(np.count_nonzero(change)) + int(scale!=c.B),
        centered_contrast_norms={name:float(norm(term-term.mean(1,keepdims=True)))
            for name,term in [('A',term_a),('B',term_b),('interaction',interaction)]},
        max_identity_residual=residual)
    return logits,data,(change,scale)


def nominate(engine, panels):
    src=panels['source']
    eligible=[]
    reasons={}
    costs=[]
    # Reserve the upper half of the integer range for rejected arms. The HIA
    # minimum is checked against an independent Python mask and stable ranking.
    for name in SUPPORTS:
        row=panels[name]
        bad=[]
        for m in ('fit','validation'):
            if row[m]['flips']:
                bad.append(m+'_retention')
            if not (row[m]['pair']<src[m]['pair'] and row[m]['nll']<src[m]['nll']):
                bad.append(m+'_scores')
        reasons[name]=bad
        if not bad:eligible.append(name)
        loss=round(row['validation']['pair']*10**12)
        require(0<=loss<2**49,'SELECTION_RANGE')
        costs.append(loss+(2**49 if bad else 0))
    # Only the two direct proposals are actionable. Adam and no-write arms are comparators.
    leader=list(SUPPORTS)[engine.minimum(costs)] if eligible else None
    if leader:
        require(leader==min(eligible,key=lambda n:round(panels[n]['validation']['pair']*10**12)),
                'RANK_INELIGIBLE')
    return dict(eligible=eligible,choice=leader,selection_costs=dict(zip(SUPPORTS,costs)),
                withheld=reasons)


def disposition(name,history,physical,fresh):
    if not name:
        return dict(action='RETAIN_SOURCE',reasons=['NO_ELIGIBLE_PROPOSAL'])
    check=history[name]['held']
    reasons=[]
    if check['flips'] or check['lost_hits']:
        reasons.append('HELD_RETENTION')
    if any(check[k]>=history['source']['held'][k] for k in ('pair','nll')):
        reasons.append('HELD_SCORE')
    if any(all(history[n]['held'][k]<check[k] for k in ('pair','nll'))
           for n in ('external_quarter','external_eighth')):
        reasons.append('NO_WRITE_DOMINATES')
    if not physical[name]['original_row_budget']:
        reasons.append('ORIGINAL_ROW_BUDGET')
    if fresh.get('status')!='VERIFIED' or fresh.get('proposal')!=name:
        reasons.append('NEW_DAY_UNAVAILABLE')
    elif fresh.get('passes') is not True:
        reasons.append('NEW_DAY_REJECTED')
    return dict(action='RETAIN_SOURCE' if reasons else 'OFFLINE_REVIEW_ONLY',reasons=reasons)


def execute(c,registry,engine,request,ref,fresh_dir=None,inject=None):
    plan=propose(c,registry)
    check_document(plan,request,'PLAN_NOT_RECOMPUTED')
    require(len(plan['operations'])==8,'NO_ELIGIBLE_DIAGNOSIS')
    a=c.a
    source_check(a.raw)
    outputs=dict(source=a.z0,early177=np.broadcast_to(np.log(c.hist),a.z0.shape),
                 external_quarter=.25*a.z0,external_eighth=.125*a.z0)
    physical={}
    factors={}
    events=[]
    witness=digest(canonical(plan))
    def event(phase,facts):
        nonlocal witness
        witness=digest(canonical([witness,phase,facts]))
        events.append(dict(phase=phase,chain=witness))
    event('inspect',plan['evidence_sha256'])
    event('allowlist',NAMES)
    start=(engine.forwards,engine.inverses)
    for name,tape,expected,reference in generate(c,registry):
        def observe(image):
            if inject=='fail_during_review' and name=='free7_adam_ce':
                raise Rejected('INJECTED_REVIEW_FAILURE')
            return evaluate_image(c,image,expected,reference)
        outputs[name],physical[name],factors[name]=engine.preview(a.raw,tape,expected,observe)
        physical[name].update(tape_sha256=digest(tape),inverse_readback=True)
        event('preview_and_inverse',dict(name=name,sha256=expected,tape=digest(tape)))
    restored=engine.inverses-start[1]
    require(restored==engine.forwards-start[0]==8 and list(physical)==NAMES,'INCOMPLETE_PREVIEWS')
    # Freeze the only nominee before any held-period scoring or new day access.
    panels={n:dict(fit=measure(a,z,a.z0,c.fit),validation=measure(a,z,a.z0,c.dev))
            for n,z in outputs.items()}
    pick=nominate(engine,panels)
    event('nominate',pick)
    for n,z in outputs.items():
        held=measure(a,z,a.z0,c.tst)
        freeze=registry[n]
        require(abs(float(freeze['val_pair'])-panels[n]['validation']['pair'])<1e-10 and
                abs(float(freeze['test_pair'])-held['pair'])<1e-10 and
                abs(float(freeze['raw_nll'])-held['nll'])<1e-10 and
                int(freeze['hits'])==held['hits'],'METRIC_DRIFT')
        panels[n]['held']=held
    event('retention',panels)
    from fresh import assess
    fresh=assess(ref,c,factors,pick['choice'],fresh_dir)
    event('new_day',fresh)
    decision=disposition(pick['choice'],panels,physical,fresh)
    event('stop',decision)
    checkpoint=ref/'WSP12/review/source/latest.safetensors'
    require(checkpoint.read_bytes()==a.raw and digest(a.raw)==SOURCE,'SOURCE_CHANGED')
    return dict(schema='wsp20.price_agent_receipt.v1',program_sha256=digest(canonical(plan)),
        source_before=SOURCE,source_after=digest(a.raw),proposals=physical,metrics=panels,
        selection=pick,new_day=fresh,decision=decision,histories=events,
        native_forward_count=restored,native_inverse_count=restored,
        hia_choice_count=int(pick['choice'] is not None),live_writes=0,
        deployment_authorized=False,emitted_parameter_bytes=0)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=('inspect','plan','run','verify'))
    ap.add_argument('archive',type=Path)
    ap.add_argument('--hia',type=Path)
    ap.add_argument('--program',type=Path)
    ap.add_argument('--receipt',type=Path)
    ap.add_argument('--fresh',type=Path)
    args=ap.parse_args()
    registry=read_registry()
    c=Circuit(args.archive)
    if args.command=='inspect':return inspect(c)
    plan=propose(c,registry)
    if args.command=='plan':return plan
    require(args.hia is not None,'NATIVE_OBJECTS_REQUIRED')
    if args.command=='verify':
        require(args.program is not None and args.receipt is not None,'REPLAY_NEEDS_BOTH')
    request=plan if not args.program else strict_json(args.program.read_bytes())
    result=execute(c,registry,Engine(args.hia),request,args.archive,args.fresh)
    if args.command=='verify':
        check_document(result,strict_json(args.receipt.read_bytes()),'RECEIPT_MISMATCH')
        return dict(verified=True,chain=result['histories'][-1]['chain'],decision=result['decision'])
    return result


if __name__=='__main__':
    try:
        print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
    except Exception as exc:
        reason=str(exc) if isinstance(exc,Rejected) else type(exc).__name__
        print(json.dumps(dict(action='REJECT',reason=reason,live_writes=0,deployment_authorized=False)))
        sys.exit(2)
